from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from app.clients.elasticsearch_client import ElasticsearchClient, get_es_client
from app.core.config import Settings, get_settings
from app.models.schemas import IndexQueryRequest, NormalizedRecord
from app.services.normalization_service import normalize_hit

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Source → index routing
# ---------------------------------------------------------------------------

SOURCE_INDEX_MAP: Dict[str, str] = {
    "x_posts": "x-posts",
    "google_maps_reviews": "google-maps-reviews",
    "facebook_posts": "facebook-posts",
}


def resolve_index(source: str, prefix: str) -> str:
    """Map a source name to a fully-qualified Elasticsearch index name."""
    slug = SOURCE_INDEX_MAP.get(source)
    if slug is None:
        slug = "generic"
        logger.debug("Unknown source '%s', routing to generic index", source)
    return f"{prefix}-{slug}-local"


# ---------------------------------------------------------------------------
# DSL builder
# ---------------------------------------------------------------------------

def build_query_dsl(request: IndexQueryRequest, size: int) -> Dict[str, Any]:
    """Translate an IndexQueryRequest into Elasticsearch query DSL."""
    # Full-text match across common text fields
    must_clauses: List[Dict[str, Any]] = [
        {
            "multi_match": {
                "query": request.keyword,
                "fields": ["title", "text", "author", "url"],
                "type": "best_fields",
                "fuzziness": "AUTO",
            }
        }
    ]

    # Optional filter terms
    filter_clauses: List[Dict[str, Any]] = []
    if request.filters:
        for field, value in request.filters.items():
            if isinstance(value, list):
                filter_clauses.append({"terms": {field: value}})
            else:
                filter_clauses.append({"term": {field: value}})

    dsl: Dict[str, Any] = {
        "query": {
            "bool": {
                "must": must_clauses,
                "filter": filter_clauses,
            }
        },
        "size": size,
    }

    # Field selection (_source filtering)
    if request.fields:
        dsl["_source"] = request.fields

    # Sort
    if request.sort_by:
        dsl["sort"] = [{request.sort_by: {"order": request.sort_order or "desc"}}]
    else:
        dsl["sort"] = [{"_score": {"order": "desc"}}]

    # Pagination offset
    if request.pagination and request.pagination.page > 1:
        dsl["from"] = (request.pagination.page - 1) * size

    return dsl


# ---------------------------------------------------------------------------
# Query service
# ---------------------------------------------------------------------------

class QueryService:
    def __init__(
        self,
        es_client: Optional[ElasticsearchClient] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self._es = es_client or get_es_client()
        self._settings = settings or get_settings()

    def _effective_size(self, request: IndexQueryRequest) -> int:
        if request.count is not None:
            return min(request.count, self._settings.max_query_count)
        if request.pagination:
            return min(request.pagination.page_size, self._settings.max_query_count)
        return self._settings.default_query_count

    async def execute(
        self, request: IndexQueryRequest
    ) -> Tuple[List[NormalizedRecord], int]:
        """Run the query and return (records, total_hits)."""
        index = resolve_index(request.source, self._settings.index_prefix)
        size = self._effective_size(request)
        dsl = build_query_dsl(request, size)

        logger.debug(
            "ES search index=%s size=%d keyword=%r", index, size, request.keyword
        )

        raw = await self._es.search(
            index=index,
            body=dsl,
            timeout=request.timeout,
        )

        hits = raw.get("hits", {})
        total: int = hits.get("total", {}).get("value", 0)
        records = [
            normalize_hit(hit, source=request.source, fields=request.fields)
            for hit in hits.get("hits", [])
        ]
        return records, total


_service_instance: Optional[QueryService] = None


def get_query_service() -> QueryService:
    global _service_instance
    if _service_instance is None:
        _service_instance = QueryService()
    return _service_instance
