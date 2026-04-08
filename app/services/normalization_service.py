from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.models.schemas import NormalizedRecord

logger = logging.getLogger(__name__)


def normalize_hit(
    hit: Dict[str, Any],
    source: str,
    fields: Optional[List[str]] = None,
) -> NormalizedRecord:
    """Convert a raw Elasticsearch hit into a NormalizedRecord.

    The mapping is intentionally loose: any field that does not map to a known
    NormalizedRecord attribute lands in ``extra`` so that no data is silently
    dropped.
    """
    src: Dict[str, Any] = hit.get("_source", {})

    # Known top-level mappings
    record = NormalizedRecord(
        id=hit.get("_id") or src.get("id"),
        source=src.get("source") or source,
        record_type=src.get("record_type") or src.get("type"),
        title=src.get("title"),
        text=src.get("text") or src.get("content") or src.get("body"),
        url=src.get("url") or src.get("link"),
        author=src.get("author") or src.get("username") or src.get("user"),
        created_at=src.get("created_at") or src.get("timestamp") or src.get("date"),
        engagement=_extract_engagement(src),
        location=_extract_location(src),
        rating=_coerce_float(src.get("rating") or src.get("stars")),
        raw=src,
    )

    # Collect leftover fields into extra
    known = {
        "id", "source", "record_type", "type", "title", "text", "content", "body",
        "url", "link", "author", "username", "user", "created_at", "timestamp",
        "date", "rating", "stars",
        "likes", "shares", "comments", "retweets", "reactions",
        "latitude", "longitude", "lat", "lon", "place", "address",
    }
    leftover = {k: v for k, v in src.items() if k not in known}
    if leftover:
        record.extra = leftover

    # Apply field selection (keep only requested fields on the record)
    if fields:
        record = _apply_field_selection(record, fields)

    return record


def _extract_engagement(src: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    candidates = {
        "likes": src.get("likes"),
        "shares": src.get("shares"),
        "comments": src.get("comments"),
        "retweets": src.get("retweets"),
        "reactions": src.get("reactions"),
    }
    result = {k: v for k, v in candidates.items() if v is not None}
    return result or None


def _extract_location(src: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    candidates = {
        "latitude": src.get("latitude") or src.get("lat"),
        "longitude": src.get("longitude") or src.get("lon"),
        "place": src.get("place"),
        "address": src.get("address"),
    }
    result = {k: v for k, v in candidates.items() if v is not None}
    return result or None


def _coerce_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _apply_field_selection(
    record: NormalizedRecord, fields: List[str]
) -> NormalizedRecord:
    """Zero-out any NormalizedRecord fields not in the requested field list."""
    record_dict = record.model_dump()
    for key in list(record_dict.keys()):
        if key not in fields and key not in ("id", "source"):
            record_dict[key] = None
    return NormalizedRecord(**record_dict)
