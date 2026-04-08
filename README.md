# data-api-indexer

A Python indexed-query service for the Data API system.

This repo is **not a scraper**. It does not collect data from X, Google Maps, or Facebook directly. Its sole responsibilities are:

1. **Indexed search** — expose an HTTP API so the main Data API service can query pre-indexed records.
2. **Logstash ingestion** — include pipeline config that reads NDJSON spool files produced by the main Data API service and indexes them into Elasticsearch.

---

## How it differs from the main Data API service

| | main Data API service | data-api-indexer |
|---|---|---|
| Role | Scrapes sources, writes spool files | Reads indexed data, answers queries |
| Writes spool files | Yes | No |
| Reads Elasticsearch | No | Yes |
| Exposes query API | No | Yes (`POST /v1/index/query`) |
| Runs Logstash | No | Yes (config included) |

---

## Project structure

```
app/
  main.py                          # FastAPI application entry point
  api/
    routes.py                      # GET /health  +  POST /v1/index/query
  core/
    config.py                      # Pydantic Settings (env-driven)
    logging.py                     # Structured logging setup
  models/
    schemas.py                     # Request/response + NormalizedRecord schemas
  clients/
    elasticsearch_client.py        # Async ES client wrapper
  services/
    query_service.py               # DSL builder, source routing, query execution
    normalization_service.py       # Elasticsearch hit → NormalizedRecord

tests/
  conftest.py                      # Pytest fixtures + FastAPI dependency overrides
  test_api.py                      # HTTP endpoint tests
  test_query_service.py            # Unit tests: routing, DSL, normalization

logstash/
  pipelines/
    data_api_spool.conf            # Logstash pipeline for spool ingestion
  pipelines.yml                    # Logstash pipelines registry

elasticsearch/
  index_templates/
    data_api_template.json         # ES index template for all dataapi-* indexes

config/
  indexer.env.example              # Environment variable reference

scripts/
  start_local.sh                   # Start Docker Compose stack + apply template
  stop_local.sh                    # Stop Docker Compose stack
  seed_spool.sh                    # Write a sample spool file for local testing

docker-compose.local.yml           # Elasticsearch + Kibana + Logstash (local only)
requirements.txt
pytest.ini
```

---

## Running the Python service locally

### 1. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp config/indexer.env.example config/indexer.env
# Edit config/indexer.env as needed
```

### 3. Start Elasticsearch locally

```bash
./scripts/start_local.sh
# Elasticsearch: http://localhost:9200
# Kibana:        http://localhost:5601
```

### 4. Start the FastAPI app

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API is now available at `http://localhost:8000`.

---

## Running Logstash locally

Logstash is included in the Docker Compose stack started by `start_local.sh`.  
It watches `/tmp/data-api-spool/**/*.ndjson` for completed spool files.

To produce a sample spool file:

```bash
./scripts/seed_spool.sh
# Writes /tmp/data-api-spool/x_posts/sample_<ts>.ndjson
```

Logstash will pick it up within a few seconds and index it into `dataapi-x-posts-local`.

To run Logstash standalone (outside Docker):

```bash
SPOOL_ROOT_DIR=/tmp/data-api-spool \
ELASTICSEARCH_HOSTS=http://localhost:9200 \
INDEX_PREFIX=dataapi \
logstash -f logstash/pipelines/data_api_spool.conf
```

---

## Spool ingestion contract

The main Data API service writes spool files as:

- **Format**: compact NDJSON (one JSON document per line)
- **Location**: `/tmp/data-api-spool/<source>/`
- **Lifecycle**: written as `*.partial`, renamed to `*.ndjson` when complete

Logstash uses `mode => "read"` to process each completed file exactly once (tracked via sincedb).

Source routing in the Logstash pipeline:

| `source` field value | Elasticsearch index |
|---|---|
| `x_posts` | `dataapi-x-posts-local` |
| `google_maps_reviews` | `dataapi-google-maps-reviews-local` |
| `facebook_posts` | `dataapi-facebook-posts-local` |
| *(anything else)* | `dataapi-generic-local` |

---

## API reference

### `GET /health`

Returns service status and Elasticsearch connectivity.

```json
{
  "status": "ok",
  "elasticsearch_connected": true,
  "index_prefix": "dataapi",
  "supported_sources": ["x_posts", "google_maps_reviews", "facebook_posts"]
}
```

---

### `POST /v1/index/query`

Query indexed records. Used by the main Data API service to retrieve results.

**Request**

```json
{
  "request_id": "req-abc123",
  "source": "x_posts",
  "keyword": "climate change",
  "count": 10,
  "fields": ["title", "text", "author", "created_at"],
  "sort_by": "created_at",
  "sort_order": "desc",
  "filters": {
    "author": "alice"
  },
  "pagination": {
    "page": 1,
    "page_size": 10
  }
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `source` | string | Yes | One of `supported_sources` |
| `keyword` | string | Yes | Full-text search term |
| `request_id` | string | No | Echoed in response for correlation |
| `count` | int | No | Max records to return (capped at `MAX_QUERY_COUNT`) |
| `fields` | list[string] | No | Restrict returned fields |
| `sort_by` | string | No | Field name to sort by |
| `sort_order` | string | No | `asc` or `desc` (default `desc`) |
| `filters` | object | No | Key/value term filters |
| `timeout` | int | No | Override query timeout in seconds |
| `pagination` | object | No | `page` + `page_size` |

**Response**

```json
{
  "success": true,
  "request_id": "req-abc123",
  "source": "x_posts",
  "keyword": "climate change",
  "count_requested": 10,
  "count_returned": 3,
  "data": [
    {
      "id": "post-001",
      "source": "x_posts",
      "record_type": null,
      "title": "Climate summit update",
      "text": "Major climate change agreement reached...",
      "url": "https://x.com/user/status/001",
      "author": "alice",
      "created_at": "2024-01-15T12:00:00Z",
      "engagement": { "likes": 420, "retweets": 88 },
      "location": null,
      "rating": null,
      "raw": { ... },
      "extra": null
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 10,
    "total_hits": 3,
    "total_pages": 1
  },
  "meta": {
    "total_hits": 3,
    "index_prefix": "dataapi"
  },
  "error": null
}
```

---

## Elasticsearch query flow

```
POST /v1/index/query
        │
        ▼
  Validate request (Pydantic)
        │
        ▼
  resolve_index(source, prefix)
  → "dataapi-x-posts-local"
        │
        ▼
  build_query_dsl(request, size)
  → { query: { bool: { must: [multi_match], filter: [...] } }, size, sort, _source }
        │
        ▼
  ElasticsearchClient.search(index, dsl)
        │
        ▼
  normalize_hit(hit) × N
  → List[NormalizedRecord]
        │
        ▼
  IndexQueryResponse
```

---

## Running tests

```bash
pytest
```

Tests use FastAPI dependency injection overrides and `AsyncMock` — no live Elasticsearch required.

---

## Environment variables

See [`config/indexer.env.example`](config/indexer.env.example) for the full reference.

Key variables:

| Variable | Default | Description |
|---|---|---|
| `ELASTICSEARCH_HOSTS` | `["http://localhost:9200"]` | ES node URLs |
| `INDEX_PREFIX` | `dataapi` | Prefix for all managed indexes |
| `SUPPORTED_SOURCES` | `["x_posts","google_maps_reviews","facebook_posts"]` | Allowed source values |
| `DEFAULT_QUERY_COUNT` | `20` | Records returned when `count` is omitted |
| `MAX_QUERY_COUNT` | `100` | Hard cap on records per request |
| `SPOOL_ROOT_DIR` | `/tmp/data-api-spool` | Root directory watched by Logstash |
