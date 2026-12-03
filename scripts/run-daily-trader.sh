#!/usr/bin/env bash
# Morning 5-agent QUALITY research runner for Trader News.
#
# Runs 5 parallel specialist agents (Macro, Opinions, Technical/Quant, Podcasts,
# HN /newest gems) with a strict HN-caliber quality bar (MIN_QUALITY=8/10,
# DAILY_LIMIT=18, never padded) and already-submitted URL + semantic dedup,
# then queues into arc/news/inbox/ for smooth all-day drip-feeding.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

DAILY_LIMIT="${DAILY_LIMIT:-18}"
MIN_QUALITY="${MIN_QUALITY:-8}"
MORNING_PUBLISH_NOW="${MORNING_PUBLISH_NOW:-4}"
SITE_URL="${SITE_URL:-http://127.0.0.1:8080}"

cd "$ROOT"

echo "[1/2] Running 5-agent parallel Trader News QUALITY research (limit=${DAILY_LIMIT}, bar=${MIN_QUALITY}/10)..."
python3 scripts/discover_trader_deep.py \
  --days 14 \
  --limit "$DAILY_LIMIT" \
  --min-quality "$MIN_QUALITY" \
  --site-url "$SITE_URL" \
  --hn-newest \
  --llm \
  --out "$TMP_DIR/trader-deep.json"

echo "[2/2] Queuing high-quality picks for all-day balanced drip-feed (morning starter=${MORNING_PUBLISH_NOW})..."
node scripts/backlog-import.mjs --publish-now "$MORNING_PUBLISH_NOW" "$TMP_DIR/trader-deep.json"
echo "Morning Trader News QUALITY batch queued. Live server ingests within 30s and drips all day."
