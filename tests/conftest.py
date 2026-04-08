from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.clients.elasticsearch_client import ElasticsearchClient
from app.core.config import Settings
from app.main import app
from app.services.query_service import QueryService


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        elasticsearch_hosts=["http://localhost:9200"],
        index_prefix="dataapi",
        supported_sources=["x_posts", "google_maps_reviews", "facebook_posts"],
        default_query_count=20,
        max_query_count=100,
    )


@pytest.fixture()
def mock_es_client() -> ElasticsearchClient:
    client = MagicMock(spec=ElasticsearchClient)
    client.ping = AsyncMock(return_value=True)
    client.search = AsyncMock(
        return_value={
            "hits": {
                "hits": [
                    {
                        "_id": "abc123",
                        "_source": {
                            "source": "x_posts",
                            "title": "Test post",
                            "text": "hello world keyword",
                            "author": "tester",
                            "created_at": "2024-01-01T00:00:00Z",
                        },
                    }
                ],
                "total": {"value": 1},
            }
        }
    )
    return client


@pytest.fixture()
def query_service(mock_es_client: ElasticsearchClient, test_settings: Settings) -> QueryService:
    return QueryService(es_client=mock_es_client, settings=test_settings)


@pytest.fixture()
def client(mock_es_client: ElasticsearchClient, test_settings: Settings) -> TestClient:
    from app.api.routes import _es_client, _settings, _query_service
    from app.services.query_service import QueryService

    service = QueryService(es_client=mock_es_client, settings=test_settings)

    app.dependency_overrides[_settings] = lambda: test_settings
    app.dependency_overrides[_es_client] = lambda: mock_es_client
    app.dependency_overrides[_query_service] = lambda: service

    with TestClient(app, raise_server_exceptions=True) as c:
        yield c

    app.dependency_overrides.clear()
