from __future__ import annotations

import os
from functools import lru_cache
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", "config/indexer.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Elasticsearch
    elasticsearch_hosts: List[str] = Field(
        default=["http://localhost:9200"],
        description="List of Elasticsearch host URLs",
    )
    elasticsearch_username: Optional[str] = Field(default=None)
    elasticsearch_password: Optional[str] = Field(default=None)
    elasticsearch_api_key: Optional[str] = Field(default=None)

    # Index
    index_prefix: str = Field(default="dataapi")
    supported_sources: List[str] = Field(
        default=["x_posts", "google_maps_reviews", "facebook_posts"]
    )

    # Query defaults
    default_query_timeout_seconds: int = Field(default=10)
    default_query_count: int = Field(default=20)
    max_query_count: int = Field(default=100)

    # Spool / Logstash
    spool_root_dir: str = Field(default="/tmp/data-api-spool")
    logstash_since_db_path: str = Field(default="/var/lib/logstash/sincedb")

    # Service
    log_level: str = Field(default="INFO")
    service_name: str = Field(default="data-api-indexer")


@lru_cache
def get_settings() -> Settings:
    return Settings()
