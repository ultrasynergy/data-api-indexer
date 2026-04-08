#!/usr/bin/env bash
# Write a sample NDJSON spool file to test Logstash ingestion locally.
set -euo pipefail

SPOOL_ROOT="${1:-/home/xander/Documents/tmp/data-api-spool}"
SOURCE="${2:-x_posts}"

DIR="$SPOOL_ROOT/$SOURCE"
mkdir -p "$DIR"

PARTIAL="$DIR/sample_$(date +%s).partial"
FINAL="${PARTIAL%.partial}.ndjson"

cat > "$PARTIAL" <<'EOF'
{"id":"post-001","source":"x_posts","title":"Hello World","text":"This is a test post","author":"tester","created_at":"2024-01-15T12:00:00Z","likes":42,"retweets":7}
{"id":"post-002","source":"x_posts","title":"Another post","text":"Indexing works","author":"alice","created_at":"2024-01-15T13:00:00Z","likes":10}
EOF

mv "$PARTIAL" "$FINAL"
echo "Wrote spool file: $FINAL"
