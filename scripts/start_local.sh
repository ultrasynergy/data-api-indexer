#!/usr/bin/env bash
# Start local Elasticsearch + Kibana + Logstash via Docker Compose
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$ROOT_DIR"

echo "Starting local stack (Elasticsearch + Kibana + Logstash)..."
docker compose -f docker-compose.local.yml up -d

echo ""
echo "Waiting for Elasticsearch to be ready..."
until curl -sf http://localhost:9200/_cluster/health > /dev/null; do
  sleep 2
done

echo "Elasticsearch is up."

echo ""
echo "Applying index template..."
curl -sf -X PUT http://localhost:9200/_index_template/dataapi \
  -H 'Content-Type: application/json' \
  -d @"$ROOT_DIR/elasticsearch/index_templates/data_api_template.json" \
  | python3 -m json.tool || true

echo ""
echo "Services running:"
echo "  Elasticsearch : http://localhost:9200"
echo "  Kibana        : http://localhost:5601"
echo ""
echo "Start the FastAPI app:"
echo "  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
