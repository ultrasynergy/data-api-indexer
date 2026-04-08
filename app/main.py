from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.api.routes import router
from app.clients.elasticsearch_client import get_es_client
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    logger.info(
        "Starting %s (index_prefix=%s hosts=%s)",
        settings.service_name,
        settings.index_prefix,
        settings.elasticsearch_hosts,
    )

    es = get_es_client()
    await es.connect()

    yield

    await es.close()
    logger.info("%s shutdown complete", settings.service_name)


app = FastAPI(
    title="Data API Indexer",
    description=(
        "Indexed-query service for the Data API system. "
        "Provides indexed search over Elasticsearch for records ingested via Logstash."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)
