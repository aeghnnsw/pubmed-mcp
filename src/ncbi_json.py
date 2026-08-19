"""Parse NCBI E-utilities JSON. Ignore unknown fields; never use idtype=pmcid."""

from typing import Any, Dict, List, Optional


def resolve_efetch_retmode(requested: str) -> str:
    """PubMed EFetch retmode=json is not JSON; use XML instead."""
    if requested == "json":
        return "xml"
    return requested


def map_esearch_sort(sort: str) -> str:
    """Map our sort names to NCBI ESearch sort values."""
    if sort == "pub_date":
        return "pub+date"
    return sort


def citation_format_warning(format_type: str) -> Optional[str]:
    if format_type == "full":
        return (
            "format_type=full is PubMed citation XML, not PMC full text. "
            "Use get_article_summaries for metadata or return_mode=text for a readable abstract."
        )
    return None


def parse_esearch(payload: Dict[str, Any]) -> Dict[str, Any]:
    result = payload.get("esearchresult") or {}
    pmids = [str(pmid) for pmid in (result.get("idlist") or [])]
    try:
        total_count = int(result.get("count") or 0)
    except (TypeError, ValueError):
        total_count = 0
    return {
        "pmids": pmids,
        "total_count": total_count,
        "query_translation": result.get("querytranslation") or "",
    }


def _article_id(record: Dict[str, Any], idtype: str) -> Optional[str]:
    for item in record.get("articleids") or []:
        if item.get("idtype") == idtype:
            value = item.get("value")
            if value:
                return str(value)
    return None


def _authors(record: Dict[str, Any]) -> List[str]:
    names = []
    for author in record.get("authors") or []:
        name = (author.get("name") or "").strip()
        if name:
            names.append(name)
    return names


def parse_esummary_record(record: Dict[str, Any]) -> Dict[str, Any]:
    pubtype = [str(item) for item in (record.get("pubtype") or [])]
    attributes = [str(item) for item in (record.get("attributes") or [])]
    return {
        "pmid": str(record.get("uid") or ""),
        "title": record.get("title") or "",
        "authors": _authors(record),
        "journal": record.get("fulljournalname") or record.get("source") or "",
        "pubdate": record.get("pubdate") or "",
        "doi": _article_id(record, "doi"),
        "pmcid": _article_id(record, "pmc"),
        "pubtype": pubtype,
        "doctype": record.get("doctype") or "",
        "recordstatus": record.get("recordstatus") or "",
        "has_abstract": "Has Abstract" in attributes,
        "retracted": "Retracted Publication" in pubtype,
    }


def parse_esummary(payload: Dict[str, Any]) -> Dict[str, Any]:
    result = payload.get("result") or {}
    uids = [str(uid) for uid in (result.get("uids") or [])]
    articles = []
    errors = []
    for uid in uids:
        record = result.get(uid) or {}
        if record.get("error"):
            errors.append({"pmid": uid, "error": str(record["error"])})
            continue
        articles.append(parse_esummary_record(record))
    return {"articles": articles, "errors": errors}
