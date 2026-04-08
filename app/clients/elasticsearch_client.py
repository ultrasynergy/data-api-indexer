from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from elasticsearch import AsyncElasticsearch, ConnectionError, NotFoundError, TransportError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class ElasticsearchClient:
    """Thin async wrapper around the official Elasticsearch client."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()
        self._client: Optional[AsyncElasticsearch] = None

    def _build_client(self) -> AsyncElasticsearch:
        s = self._settings
        kwargs: Dict[str, Any] = {
            "hosts": s.elasticsearch_hosts,
            "request_timeout": s.default_query_timeout_seconds,
        }

        if s.elasticsearch_api_key:
            kwargs["api_key"] = s.elasticsearch_api_key
        elif s.elasticsearch_username and s.elasticsearch_password:
            kwargs["basic_auth"] = (s.elasticsearch_username, s.elasticsearch_password)

        return AsyncElasticsearch(**kwargs)

    async def connect(self) -> None:
        if self._client is None:
            self._client = self._build_client()
            logger.info("Elasticsearch client initialised (hosts=%s)", self._settings.elasticsearch_hosts)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.info("Elasticsearch client closed")

    @property
    def client(self) -> AsyncElasticsearch:
        if self._client is None:
            raise RuntimeError("ElasticsearchClient.connect() has not been called")
        return self._client

    async def ping(self) -> bool:
        try:
            return await self.client.ping()
        except (ConnectionError, TransportError) as exc:
            logger.warning("Elasticsearch ping failed: %s", exc)
            return False

    async def search(
        self,
        index: str,
        body: Dict[str, Any],
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        effective_timeout = timeout or self._settings.default_query_timeout_seconds
        try:
            response = await self.client.search(
                index=index,
                body=body,
                request_timeout=effective_timeout,
            )
            return dict(response)
        except NotFoundError:
            logger.warning("Index not found: %s", index)
            return {"hits": {"hits": [], "total": {"value": 0}}}
        except (ConnectionError, TransportError) as exc:
            logger.error("Elasticsearch search error on index=%s: %s", index, exc)
            raise


# Module-level singleton used by the FastAPI app lifespan
_client_instance: Optional[ElasticsearchClient] = None


def get_es_client() -> ElasticsearchClient:
    global _client_instance
    if _client_instance is None:
        _client_instance = ElasticsearchClient()
    return _client_instance
