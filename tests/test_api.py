from __future__ import annotations

from fastapi.testclient import TestClient


class TestHealthEndpoint:
    def test_returns_200(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_response_shape(self, client: TestClient) -> None:
        body = client.get("/health").json()
        assert "status" in body
        assert "elasticsearch_connected" in body
        assert "index_prefix" in body
        assert "supported_sources" in body

    def test_es_connected_true(self, client: TestClient) -> None:
        body = client.get("/health").json()
        assert body["elasticsearch_connected"] is True

    def test_index_prefix(self, client: TestClient) -> None:
        body = client.get("/health").json()
        assert body["index_prefix"] == "dataapi"

    def test_supported_sources(self, client: TestClient) -> None:
        body = client.get("/health").json()
        assert "x_posts" in body["supported_sources"]


class TestIndexQueryEndpoint:
    def _query(self, client: TestClient, **kwargs) -> dict:
        payload = {"source": "x_posts", "keyword": "hello", **kwargs}
        resp = client.post("/v1/index/query", json=payload)
        return resp

    def test_returns_200(self, client: TestClient) -> None:
        resp = self._query(client)
        assert resp.status_code == 200

    def test_success_flag(self, client: TestClient) -> None:
        body = self._query(client).json()
        assert body["success"] is True

    def test_response_contains_data(self, client: TestClient) -> None:
        body = self._query(client).json()
        assert isinstance(body["data"], list)
        assert len(body["data"]) == 1

    def test_count_returned(self, client: TestClient) -> None:
        body = self._query(client).json()
        assert body["count_returned"] == 1

    def test_source_echoed(self, client: TestClient) -> None:
        body = self._query(client).json()
        assert body["source"] == "x_posts"

    def test_keyword_echoed(self, client: TestClient) -> None:
        body = self._query(client).json()
        assert body["keyword"] == "hello"

    def test_request_id_echoed(self, client: TestClient) -> None:
        body = self._query(client, request_id="req-99").json()
        assert body["request_id"] == "req-99"

    def test_unsupported_source_returns_422(self, client: TestClient) -> None:
        resp = client.post("/v1/index/query", json={"source": "bad_source", "keyword": "x"})
        assert resp.status_code == 422

    def test_missing_keyword_returns_422(self, client: TestClient) -> None:
        resp = client.post("/v1/index/query", json={"source": "x_posts"})
        assert resp.status_code == 422

    def test_missing_source_returns_422(self, client: TestClient) -> None:
        resp = client.post("/v1/index/query", json={"keyword": "hello"})
        assert resp.status_code == 422

    def test_pagination_in_response(self, client: TestClient) -> None:
        body = self._query(
            client, pagination={"page": 1, "page_size": 10}
        ).json()
        assert body["pagination"] is not None
        assert body["pagination"]["page"] == 1
