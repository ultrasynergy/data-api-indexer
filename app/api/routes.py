from __future__ import annotations

import math
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.clients.elasticsearch_client import ElasticsearchClient, get_es_client
from app.core.config import Settings, get_settings
from app.models.schemas import (
    HealthResponse,
    IndexQueryRequest,
    IndexQueryResponse,
    PaginationResponse,
)
from app.services.query_service import QueryService, get_query_service

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def _settings() -> Settings:
    return get_settings()


def _es_client() -> ElasticsearchClient:
    return get_es_client()


def _query_service() -> QueryService:
    return get_query_service()


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse, tags=["ops"])
async def health(
    settings: Annotated[Settings, Depends(_settings)],
    es: Annotated[ElasticsearchClient, Depends(_es_client)],
) -> HealthResponse:
    connected = await es.ping()
    return HealthResponse(
        status="ok" if connected else "degraded",
        elasticsearch_connected=connected,
        index_prefix=settings.index_prefix,
        supported_sources=settings.supported_sources,
    )


# ---------------------------------------------------------------------------
# POST /v1/index/query
# ---------------------------------------------------------------------------

@router.post(
    "/v1/index/query",
    response_model=IndexQueryResponse,
    tags=["query"],
    status_code=status.HTTP_200_OK,
)
async def index_query(
    request: IndexQueryRequest,
    settings: Annotated[Settings, Depends(_settings)],
    service: Annotated[QueryService, Depends(_query_service)],
) -> IndexQueryResponse:
    if request.source not in settings.supported_sources:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported source '{request.source}'. "
                   f"Supported: {settings.supported_sources}",
        )

    count_requested = (
        min(request.count, settings.max_query_count)
        if request.count is not None
        else settings.default_query_count
    )

    try:
        records, total_hits = await service.execute(request)
    except Exception as exc:
        logger.exception("Query execution failed: %s", exc)
        return IndexQueryResponse(
            success=False,
            request_id=request.request_id,
            source=request.source,
            keyword=request.keyword,
            count_requested=count_requested,
            count_returned=0,
            error=str(exc),
        )

    pagination_resp: PaginationResponse | None = None
    if request.pagination:
        page_size = min(request.pagination.page_size, settings.max_query_count)
        total_pages = max(1, math.ceil(total_hits / page_size))
        pagination_resp = PaginationResponse(
            page=request.pagination.page,
            page_size=page_size,
            total_hits=total_hits,
            total_pages=total_pages,
        )

    return IndexQueryResponse(
        success=True,
        request_id=request.request_id,
        source=request.source,
        keyword=request.keyword,
        count_requested=count_requested,
        count_returned=len(records),
        data=records,
        pagination=pagination_resp,
        meta={"total_hits": total_hits, "index_prefix": settings.index_prefix},
    )
