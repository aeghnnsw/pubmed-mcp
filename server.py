"""
PubMed MCP Server
Provides article search and download functionality through Model Context Protocol.
"""

from typing import List
from mcp.server.fastmcp import FastMCP
from src.config import load_pubmed_env
from src.client import PubMedClient
from src.limits import clamp_max_results, limit_pmids
from src.ncbi_json import citation_format_warning

settings = load_pubmed_env()

mcp = FastMCP("PubMed")

pubmed_client = PubMedClient(
    api_key=settings.api_key,
    email=settings.email,
)


@mcp.tool()
def search_articles(
    query: str, 
    max_results: int = 20, 
    sort: str = "relevance"
) -> dict:
    """
    Search PubMed for articles matching the query. Returns PMIDs only — call
    get_article_summaries next for titles, DOIs, and PMCID. Field tags work
    (e.g. CRISPR[Title], Smith J[Author], 2023[PDAT], Nature[Journal]).
    
    Args:
        query: Search query string (e.g., "COVID-19 vaccines", "CRISPR[Title]")
        max_results: Maximum number of PMIDs to return (default: 20, max: 200)
        sort: Sort order - "relevance", "pub_date" (newest first), or "first_author"
    
    Returns:
        Dictionary containing:
        - pmids: List of PubMed IDs
        - total_count: Total matching articles (not just this page)
        - query_used: The search query that was executed
        - query_translation: How NCBI interpreted the query
        - results_returned: Number of PMIDs in this response
        - sort_order: Sort order used
        - truncated: True if max_results was clamped to 200
        - dropped_count: How many requested results were dropped by the cap
    """
    try:
        if not query.strip():
            return {"error": "Query cannot be empty"}
        
        max_results_clamp = clamp_max_results(max_results)
        max_results = max_results_clamp["max_results"]
        
        if sort not in ["relevance", "pub_date", "first_author"]:
            sort = "relevance"
        
        results = pubmed_client.search_articles(
            query=query,
            max_results=max_results,
            sort=sort
        )
        
        payload = {
            "pmids": results["pmids"],
            "total_count": results["total_count"],
            "query_used": query,
            "query_translation": results.get("query_translation") or "",
            "results_returned": len(results["pmids"]),
            "sort_order": sort,
            "max_results": max_results,
            "max_results_requested": max_results_clamp["max_results_requested"],
            "truncated": max_results_clamp["truncated"],
            "dropped_count": max_results_clamp["dropped_count"],
        }
        if results.get("raw"):
            payload["raw"] = results["raw"]
            payload["return_mode"] = results.get("return_mode", "text")
        return payload
        
    except Exception as e:
        return {"error": f"Search failed: {str(e)}"}


@mcp.tool()
def download_article(
    pmid: str, 
    format_type: str = "abstract", 
    return_mode: str = "xml"
) -> dict:
    """
    Download a PubMed citation by PubMed ID (abstract / MEDLINE). This is not
    PMC full text. Prefer get_article_summaries for title/authors/DOI; use this
    when you need the abstract. Prefer return_mode=text; xml is large.
    
    Args:
        pmid: PubMed ID (e.g., "33073741")
        format_type: Content format - "abstract", "medline", or "full" (default: "abstract").
            "full" is still citation XML, not PDF/HTML.
        return_mode: Return format - "xml" or "text" (default: "xml"). "json" falls back to XML.
    
    Returns:
        Dictionary containing:
        - pmid: The PubMed ID
        - content: Article content in the format NCBI actually served
        - format_type: Format type used
        - return_mode: Format served ("xml" or "text")
        - requested_return_mode: Format the caller asked for
        - content_length: Length of content
        - warning: Present when format_type is "full" (not PMC full text)
    """
    try:
        if not pmid.strip():
            return {"error": "PMID cannot be empty"}
        
        pmid_clean = ''.join(filter(str.isdigit, pmid))
        if not pmid_clean:
            return {"error": "PMID must contain numeric characters"}
        
        if format_type not in ["abstract", "medline", "full"]:
            format_type = "abstract"
        
        if return_mode not in ["xml", "text", "json"]:
            return_mode = "xml"
        
        fetched = pubmed_client.fetch_article(
            pmid=pmid_clean,
            rettype=format_type,
            retmode=return_mode
        )
        
        result = {
            "pmid": pmid_clean,
            "content": fetched["content"],
            "format_type": format_type,
            "return_mode": fetched["return_mode"],
            "requested_return_mode": fetched["requested_return_mode"],
            "content_length": len(fetched["content"]),
        }
        warning = citation_format_warning(format_type)
        if warning:
            result["warning"] = warning
        return result
        
    except Exception as e:
        return {"error": f"Download failed: {str(e)}"}


@mcp.tool()
def download_articles_batch(
    pmids: List[str], 
    format_type: str = "abstract", 
    return_mode: str = "xml"
) -> dict:
    """
    Download multiple PubMed citations in a single request. Returns one combined
    blob, not per-article JSON. Cap is 50 PMIDs; extras are dropped. Same limits
    as download_article: not PMC full text; prefer return_mode=text.
    
    Args:
        pmids: List of PubMed IDs (e.g., ["33073741", "33073726"])
        format_type: Content format - "abstract", "medline", or "full" (default: "abstract").
            "full" is still citation XML, not PDF/HTML.
        return_mode: Return format - "xml" or "text" (default: "xml"). "json" falls back to XML.
    
    Returns:
        Dictionary containing:
        - pmids: List of PMIDs actually fetched
        - content: Combined article content
        - format_type: Format type used
        - return_mode: Format served ("xml" or "text")
        - requested_return_mode: Format the caller asked for
        - article_count: Number of articles fetched
        - content_length: Length of content
        - truncated: True if more than 50 PMIDs were requested
        - dropped_count: How many PMIDs were dropped by the cap
        - requested_count: Number of valid PMIDs before the cap
        - warning: Present when format_type is "full" (not PMC full text)
    """
    try:
        if not pmids or len(pmids) == 0:
            return {"error": "PMIDs list cannot be empty"}
        
        pmids_clean = []
        for pmid in pmids:
            pmid_clean = ''.join(filter(str.isdigit, str(pmid)))
            if pmid_clean:
                pmids_clean.append(pmid_clean)
        
        if not pmids_clean:
            return {"error": "No valid PMIDs provided"}
        
        pmid_batch = limit_pmids(pmids_clean)
        pmids_clean = pmid_batch["pmids"]
        
        if format_type not in ["abstract", "medline", "full"]:
            format_type = "abstract"
        
        if return_mode not in ["xml", "text", "json"]:
            return_mode = "xml"
        
        fetched = pubmed_client.fetch_articles_batch(
            pmids=pmids_clean,
            rettype=format_type,
            retmode=return_mode
        )
        
        result = {
            "pmids": pmids_clean,
            "content": fetched["content"],
            "format_type": format_type,
            "return_mode": fetched["return_mode"],
            "requested_return_mode": fetched["requested_return_mode"],
            "article_count": len(pmids_clean),
            "content_length": len(fetched["content"]),
            "truncated": pmid_batch["truncated"],
            "dropped_count": pmid_batch["dropped_count"],
            "requested_count": pmid_batch["requested_count"],
        }
        warning = citation_format_warning(format_type)
        if warning:
            result["warning"] = warning
        return result
        
    except Exception as e:
        return {"error": f"Batch download failed: {str(e)}"}


@mcp.tool()
def get_article_summaries(pmids: List[str]) -> dict:
    """
    Get structured article metadata (title, authors, journal, date, DOI, PMCID).
    Call this after search_articles. Does not include abstracts — use
    download_article for those. Cap is 50 PMIDs per call.
    
    Args:
        pmids: List of PubMed IDs (e.g., ["33073741", "33073726"])
    
    Returns:
        Dictionary containing:
        - pmids: List of requested PMIDs after cleaning
        - articles: Allowlisted metadata from ESummary JSON 2.0 (includes retracted, has_abstract)
        - errors: Per-PMID NCBI errors (invalid IDs are not in articles)
        - article_count: Number of parsed articles
        - return_mode: "json" when NCBI JSON parsed
        - truncated: True if more than 50 PMIDs were requested
        - dropped_count: How many PMIDs were dropped by the cap
        - requested_count: Number of valid PMIDs before the cap
    """
    try:
        if not pmids or len(pmids) == 0:
            return {"error": "PMIDs list cannot be empty"}
        
        pmids_clean = []
        for pmid in pmids:
            pmid_clean = ''.join(filter(str.isdigit, str(pmid)))
            if pmid_clean:
                pmids_clean.append(pmid_clean)
        
        if not pmids_clean:
            return {"error": "No valid PMIDs provided"}
        
        pmid_batch = limit_pmids(pmids_clean)
        pmids_clean = pmid_batch["pmids"]
        
        summaries = pubmed_client.get_article_summary(pmids_clean)
        
        result = {
            "pmids": pmids_clean,
            "articles": summaries.get("articles", []),
            "errors": summaries.get("errors", []),
            "article_count": len(summaries.get("articles", [])),
            "return_mode": summaries.get("return_mode", "json"),
            "truncated": pmid_batch["truncated"],
            "dropped_count": pmid_batch["dropped_count"],
            "requested_count": pmid_batch["requested_count"],
        }
        if summaries.get("raw"):
            result["raw"] = summaries["raw"]
        return result
        
    except Exception as e:
        return {"error": f"Summary retrieval failed: {str(e)}"}


if __name__ == "__main__":
    mcp.run()
