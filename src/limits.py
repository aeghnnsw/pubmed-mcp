"""Input caps so NCBI calls stay bounded and callers can see truncation."""

from typing import List, TypedDict

MAX_RESULTS_LIMIT = 200
BATCH_LIMIT = 50


class MaxResultsClamp(TypedDict):
    max_results: int
    max_results_requested: int
    truncated: bool
    dropped_count: int


class PmidBatch(TypedDict):
    pmids: List[str]
    truncated: bool
    dropped_count: int
    requested_count: int


def clamp_max_results(requested: int, limit: int = MAX_RESULTS_LIMIT) -> MaxResultsClamp:
    used = min(max(int(requested), 1), limit)
    dropped = max(int(requested) - used, 0)
    return {
        "max_results": used,
        "max_results_requested": int(requested),
        "truncated": used != int(requested),
        "dropped_count": dropped,
    }


def limit_pmids(pmids: List[str], limit: int = BATCH_LIMIT) -> PmidBatch:
    kept = pmids[:limit]
    dropped = len(pmids) - len(kept)
    return {
        "pmids": kept,
        "truncated": dropped > 0,
        "dropped_count": dropped,
        "requested_count": len(pmids),
    }
