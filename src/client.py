"""
PubMed API client for E-utilities integration.
Provides methods for searching and fetching articles from PubMed database.
"""

import json
import requests
import time
from typing import Dict, List, Optional, Union

from src.ncbi_json import (
    map_esearch_sort,
    parse_esearch,
    parse_esummary,
    resolve_efetch_retmode,
)


class PubMedClient:
    """Client for interacting with PubMed E-utilities API."""
    
    BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    TOOL_NAME = "pubmed-mcp"
    
    def __init__(self, api_key: Optional[str] = None, email: Optional[str] = None):
        """
        Initialize PubMed client.
        
        Args:
            api_key: NCBI API key for increased rate limits
            email: Email address for API requests (recommended)
        """
        self.api_key = api_key.strip() if api_key else None
        self.email = email.strip() if email else None
        self.last_request_time = 0
        # NCBI: 3 req/s without a key, 10 req/s with a key
        self.rate_limit_delay = 0.1 if self.api_key else (1 / 3)
    
    def _make_request(self, endpoint: str, params: Dict[str, str]) -> requests.Response:
        """
        Make a rate-limited request to PubMed API.
        
        Args:
            endpoint: API endpoint (e.g., 'esearch.fcgi', 'efetch.fcgi')
            params: Query parameters
            
        Returns:
            Response object
        """
        params['tool'] = self.TOOL_NAME
        if self.api_key:
            params['api_key'] = self.api_key
        if self.email:
            params['email'] = self.email
        
        # Rate limiting
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - time_since_last)
        
        url = f"{self.BASE_URL}/{endpoint}"
        response = requests.get(url, params=params)
        self.last_request_time = time.time()
        
        response.raise_for_status()
        return response
    
    def search_articles(
        self, 
        query: str, 
        max_results: int = 20, 
        sort: str = "relevance"
    ) -> Dict[str, Union[List[str], int]]:
        """
        Search PubMed for articles matching the query.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            sort: Sort order ('relevance', 'pub_date', 'first_author')
            
        Returns:
            Dictionary with 'pmids' list and 'total_count'
        """
        params = {
            'db': 'pubmed',
            'term': query,
            'retmax': str(max_results),
            'retmode': 'json',
            'sort': map_esearch_sort(sort),
        }
        
        response = self._make_request('esearch.fcgi', params)
        try:
            return parse_esearch(response.json())
        except (ValueError, json.JSONDecodeError, AttributeError, TypeError):
            return {
                'pmids': [],
                'total_count': 0,
                'query_translation': '',
                'raw': response.text,
                'return_mode': 'text',
            }
    
    def fetch_article(
        self, 
        pmid: str, 
        rettype: str = "abstract", 
        retmode: str = "xml"
    ) -> Dict[str, str]:
        """
        Fetch article details by PMID.
        
        Args:
            pmid: PubMed ID
            rettype: Return type ('abstract', 'medline', 'full')
            retmode: Requested return format ('xml', 'text', 'json')
            
        Returns:
            content plus the retmode NCBI actually served
        """
        requested = retmode
        actual = resolve_efetch_retmode(requested)
        params = {
            'db': 'pubmed',
            'id': pmid,
            'rettype': rettype,
            'retmode': actual
        }
        
        response = self._make_request('efetch.fcgi', params)
        return {
            'content': response.text,
            'return_mode': actual,
            'requested_return_mode': requested,
        }
    
    def fetch_articles_batch(
        self, 
        pmids: List[str], 
        rettype: str = "abstract", 
        retmode: str = "xml"
    ) -> Dict[str, str]:
        """
        Fetch multiple articles by PMIDs in a single request.
        
        Args:
            pmids: List of PubMed IDs
            rettype: Return type ('abstract', 'medline', 'full')
            retmode: Requested return format ('xml', 'text', 'json')
            
        Returns:
            Combined article data plus the retmode NCBI actually served
        """
        if not pmids:
            return {
                'content': '',
                'return_mode': resolve_efetch_retmode(retmode),
                'requested_return_mode': retmode,
            }
        
        requested = retmode
        actual = resolve_efetch_retmode(requested)
        params = {
            'db': 'pubmed',
            'id': ','.join(pmids),
            'rettype': rettype,
            'retmode': actual
        }
        
        response = self._make_request('efetch.fcgi', params)
        return {
            'content': response.text,
            'return_mode': actual,
            'requested_return_mode': requested,
        }
    
    def get_article_summary(self, pmids: List[str]) -> Dict:
        """
        Get document summaries for articles (ESummary JSON version=2.0).
        
        Args:
            pmids: List of PubMed IDs
            
        Returns:
            Parsed articles and per-PMID errors. If NCBI does not return JSON,
            includes the raw body under 'raw'.
        """
        if not pmids:
            return {"articles": [], "errors": []}
            
        params = {
            'db': 'pubmed',
            'id': ','.join(pmids),
            'retmode': 'json',
            'version': '2.0',
        }
        
        response = self._make_request('esummary.fcgi', params)
        try:
            parsed = parse_esummary(response.json())
            parsed['return_mode'] = 'json'
            return parsed
        except (ValueError, json.JSONDecodeError, AttributeError, TypeError):
            return {
                'articles': [],
                'errors': [],
                'raw': response.text,
                'return_mode': 'xml',
            }
