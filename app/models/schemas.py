from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared normalized record
# ---------------------------------------------------------------------------

class NormalizedRecord(BaseModel):
    id: Optional[str] = None
    source: Optional[str] = None
    record_type: Optional[str] = None
    title: Optional[str] = None
    text: Optional[str] = None
    url: Optional[str] = None
    author: Optional[str] = None
    created_at: Optional[str] = None
    engagement: Optional[Dict[str, Any]] = None
    location: Optional[Dict[str, Any]] = None
    rating: Optional[float] = None
    raw: Optional[Dict[str, Any]] = None
    extra: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PaginationRequest(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PaginationResponse(BaseModel):
    page: int
    page_size: int
    total_hits: int
    total_pages: int


# ---------------------------------------------------------------------------
# Query request / response
# ---------------------------------------------------------------------------

class IndexQueryRequest(BaseModel):
    request_id: Optional[str] = None
    source: str
    keyword: str
    timeout: Optional[int] = None
    count: Optional[int] = Field(default=None, ge=1)
    fields: Optional[List[str]] = None
    sort_by: Optional[str] = None
    sort_order: Optional[str] = Field(default="desc", pattern="^(asc|desc)$")
    filters: Optional[Dict[str, Any]] = None
    options: Optional[Dict[str, Any]] = None
    pagination: Optional[PaginationRequest] = None


class IndexQueryResponse(BaseModel):
    success: bool
    request_id: Optional[str] = None
    source: str
    keyword: str
    count_requested: int
    count_returned: int
    data: List[NormalizedRecord] = Field(default_factory=list)
    pagination: Optional[PaginationResponse] = None
    meta: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    elasticsearch_connected: bool
    index_prefix: str
    supported_sources: List[str]
