#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 prepare.py

TYPST_BIN="./.bin/typst"
if [[ ! -x "$TYPST_BIN" ]]; then
  if [[ -x "../../verbose-garbanzo/book/.bin/typst" ]]; then
    TYPST_BIN="../../verbose-garbanzo/book/.bin/typst"
  elif command -v typst >/dev/null 2>&1; then
    TYPST_BIN="$(command -v typst)"
  else
    echo "Error: typst binary not found." >&2
    exit 1
  fi
fi

YEAR=$(python3 -c "import yaml; print(yaml.safe_load(open('config.yaml'))['year'])")
SUFFIX=$(python3 -c "import yaml; s=yaml.safe_load(open('config.yaml')).get('version_suffix',''); print('-'+s if s else '')")
OUT="build/ai-2027-and-beyond-${YEAR}${SUFFIX}.pdf"

"$TYPST_BIN" compile template.typ "$OUT"
echo "Built: $(pwd)/$OUT"
