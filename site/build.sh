#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 prepare.py

HUGO_BIN="./.bin/hugo"
if [[ ! -x "$HUGO_BIN" ]]; then
  if command -v hugo >/dev/null 2>&1; then
    HUGO_BIN="$(command -v hugo)"
  else
    echo "Error: hugo binary not found in site/.bin/hugo or PATH." >&2
    exit 1
  fi
fi

"$HUGO_BIN" --minify
echo "Built: $(pwd)/public"
