#!/usr/bin/env sh
# Fetch -> golden -> gate -> drift -> site -> tests. Does not call the LLM.
set -eu
ROOT=$(cd "$(dirname "$0")" && pwd)
CACHE=${1:-$(mktemp -d)}
echo "cache: $CACHE"
python3 -I "$ROOT/scripts/fetch_pages.py"  "$CACHE"
python3 -I "$ROOT/scripts/build_golden.py" "$CACHE"
python3 -I "$ROOT/scripts/run_gate.py"     "$CACHE"
python3 -I "$ROOT/scripts/drift_test.py"   "$CACHE"
python3 -I "$ROOT/scripts/build_site.py"
python3 -I "$ROOT/tests/test_normalise.py"
python3 -I "$ROOT/tests/test_scorer.py"
