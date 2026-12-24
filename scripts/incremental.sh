#!/usr/bin/env bash
# incremental.sh — M1.4 增量入库（Neon 云 pgvector）
set -euo pipefail
cd "$(dirname "$0")/.."

echo "▶ [1/4] chunk..."
python3 scripts/chunk.py --input data/samples/ --output data/processed/chunks.jsonl

echo "▶ [2/4] embed..."
python3 scripts/embed.py \
    --input data/processed/chunks.jsonl \
    --output data/processed/chunks-embedded.jsonl

echo "▶ [3/4] load (upsert)..."
python3 scripts/load_pg.py --input data/processed/chunks-embedded.jsonl

echo "▶ [4/4] verify count..."
python3 scripts/load_pg.py --verify-count
