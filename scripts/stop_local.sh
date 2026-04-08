#!/usr/bin/env bash
# Stop local Docker Compose stack
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$ROOT_DIR"

docker compose -f docker-compose.local.yml down
echo "Local stack stopped."
