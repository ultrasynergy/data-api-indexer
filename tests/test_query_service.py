from __future__ import annotations

import pytest

from app.models.schemas import IndexQueryRequest, PaginationRequest
from app.services.normalization_service import normalize_hit
from app.services.query_service import (
    QueryService,
    build_query_dsl,
    resolve_index,
)


class TestSourceRouting:
    def test_x_posts(self) -> None:
        assert resolve_index("x_posts", "dataapi") == "dataapi-x-posts-local"

    def test_google_maps_reviews(self) -> None:
        assert resolve_index("google_maps_reviews", "dataapi") == "dataapi-google-maps-reviews-local"

    def test_facebook_posts(self) -> None:
        assert resolve_index("facebook_posts", "dataapi") == "dataapi-facebook-posts-local"

    def test_unknown_source_falls_back_to_generic(self) -> None:
        assert resolve_index("unknown_thing", "dataapi") == "dataapi-generic-local"

    def test_custom_prefix(self) -> None:
        assert resolve_index("x_posts", "myprefix") == "myprefix-x-posts-local"


class TestQueryDSLBuilder:
    def _make_request(self, **kwargs) -> IndexQueryRequest:
        return IndexQueryRequest(source="x_posts", keyword="test", **kwargs)

    def test_multi_match_present(self) -> None:
        dsl = build_query_dsl(self._make_request(), size=10)
        must = dsl["query"]["bool"]["must"]
        assert any("multi_match" in clause for clause in must)

    def test_keyword_in_query(self) -> None:
        dsl = build_query_dsl(self._make_request(keyword="python"), size=10)
        must = dsl["query"]["bool"]["must"]
        assert must[0]["multi_match"]["query"] == "python"

    def test_size_applied(self) -> None:
        dsl = build_query_dsl(self._make_request(), size=42)
        assert dsl["size"] == 42

    def test_filter_term_applied(self) -> None:
        dsl = build_query_dsl(
            self._make_request(filters={"author": "alice"}), size=10
        )
        filters = dsl["query"]["bool"]["filter"]
        assert {"term": {"author": "alice"}} in filters

    def test_filter_terms_applied_for_list(self) -> None:
        dsl = build_query_dsl(
            self._make_request(filters={"tags": ["a", "b"]}), size=10
        )
        filters = dsl["query"]["bool"]["filter"]
        assert {"terms": {"tags": ["a", "b"]}} in filters

    def test_sort_by_applied(self) -> None:
        dsl = build_query_dsl(
            self._make_request(sort_by="created_at", sort_order="asc"), size=10
        )
        assert dsl["sort"] == [{"created_at": {"order": "asc"}}]

    def test_default_sort_by_score(self) -> None:
        dsl = build_query_dsl(self._make_request(), size=10)
        assert dsl["sort"] == [{"_score": {"order": "desc"}}]

    def test_field_selection(self) -> None:
        dsl = build_query_dsl(
            self._make_request(fields=["title", "author"]), size=10
        )
        assert dsl["_source"] == ["title", "author"]

    def test_pagination_offset(self) -> None:
        req = self._make_request(pagination=PaginationRequest(page=3, page_size=10))
        dsl = build_query_dsl(req, size=10)
        assert dsl["from"] == 20  # (3-1) * 10

    def test_no_offset_on_page_1(self) -> None:
        req = self._make_request(pagination=PaginationRequest(page=1, page_size=10))
        dsl = build_query_dsl(req, size=10)
        assert "from" not in dsl


class TestNormalizationService:
    def _hit(self, **kwargs) -> dict:
        return {"_id": "id1", "_source": kwargs}

    def test_basic_fields_mapped(self) -> None:
        record = normalize_hit(
            self._hit(title="Hello", text="body", author="alice", source="x_posts"),
            source="x_posts",
        )
        assert record.id == "id1"
        assert record.title == "Hello"
        assert record.text == "body"
        assert record.author == "alice"
        assert record.source == "x_posts"

    def test_text_fallback_content(self) -> None:
        record = normalize_hit(self._hit(content="some content"), source="x_posts")
        assert record.text == "some content"

    def test_url_fallback_link(self) -> None:
        record = normalize_hit(self._hit(link="https://example.com"), source="x_posts")
        assert record.url == "https://example.com"

    def test_author_fallback_username(self) -> None:
        record = normalize_hit(self._hit(username="bob"), source="x_posts")
        assert record.author == "bob"

    def test_engagement_extracted(self) -> None:
        record = normalize_hit(self._hit(likes=10, shares=5), source="x_posts")
        assert record.engagement == {"likes": 10, "shares": 5}

    def test_location_extracted(self) -> None:
        record = normalize_hit(self._hit(lat=1.0, lon=2.0), source="x_posts")
        assert record.location == {"latitude": 1.0, "longitude": 2.0}

    def test_rating_coerced(self) -> None:
        record = normalize_hit(self._hit(rating="4.5"), source="x_posts")
        assert record.rating == pytest.approx(4.5)

    def test_unknown_fields_in_extra(self) -> None:
        record = normalize_hit(self._hit(custom_field="value"), source="x_posts")
        assert record.extra is not None
        assert record.extra.get("custom_field") == "value"

    def test_raw_preserved(self) -> None:
        src = {"title": "T", "text": "B"}
        record = normalize_hit({"_id": "x", "_source": src}, source="x_posts")
        assert record.raw == src

    def test_field_selection_zeros_others(self) -> None:
        record = normalize_hit(
            self._hit(title="T", text="B", author="A"),
            source="x_posts",
            fields=["title"],
        )
        assert record.title == "T"
        assert record.text is None


class TestQueryServiceIntegration:
    @pytest.mark.asyncio
    async def test_execute_returns_records(
        self, query_service: QueryService
    ) -> None:
        request = IndexQueryRequest(source="x_posts", keyword="hello")
        records, total = await query_service.execute(request)
        assert total == 1
        assert len(records) == 1
        assert records[0].id == "abc123"

    @pytest.mark.asyncio
    async def test_execute_respects_count_cap(
        self, query_service: QueryService
    ) -> None:
        request = IndexQueryRequest(source="x_posts", keyword="hello", count=9999)
        await query_service.execute(request)
        # Verify ES was called with capped size (max_query_count=100)
        call_kwargs = query_service._es.search.call_args
        body = call_kwargs.kwargs.get("body") or call_kwargs.args[1]
        assert body["size"] <= 100
