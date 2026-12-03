#!/usr/bin/env bash
# 3-Day Compounding Discovery Audit across Trader News & Venture News.
# 1. Seeds/verifies all active RSS feeds in data/sources_registry.json
# 2. Sweeps rotating HN Algolia query slices & auto-discovers RSS feeds for
#    high-performing independent blogs/Substacks/labs
# 3. Auto-promotes top verified high-signal sources & probates dead feeds
# 4. Audits Venture News funding-round regional & stage coverage
# 5. Writes timestamped Markdown reports to data/audit_reports/
set -euo pipefail

AUTO_PROMOTE="${AUTO_PROMOTE:-2}"

echo "=== [1/2] Trader News 3-Day Compounding Audit ==="
(cd /Users/mac/code/sharc && python3 scripts/source_registry.py audit --site trader --auto-promote "$AUTO_PROMOTE")

echo ""
echo "=== [2/2] Venture News 3-Day Compounding Audit ==="
(cd /Users/mac/code/venture-news && python3 scripts/source_registry.py audit --site venture --auto-promote "$AUTO_PROMOTE")
