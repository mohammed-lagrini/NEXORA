#!/bin/sh
# Use a fresh SQLite DB for each evaluated mode; never reuse the judge's workspace.
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
server=''
cleanup() {
  if [ -n "$server" ]; then kill "$server" 2>/dev/null || :; wait "$server" 2>/dev/null || :; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
run_mode() {
  name="$1"
  model="$2"
  PORT=0 NEXORA_DB="$tmp/$name.sqlite3" NEXORA_MODEL_RUNTIME="$model" python3 -m backend >"$tmp/$name.log" 2>&1 &
  server=$!
  counter=0
  until grep -q '^NEXORA at http://127.0.0.1:' "$tmp/$name.log"; do
    if [ "$counter" -ge 50 ] || ! kill -0 "$server" 2>/dev/null; then
      cat "$tmp/$name.log" >&2
      return 1
    fi
    counter=$((counter+1))
    sleep 0.1
  done
  base="$(awk '/^NEXORA at / {print $3; exit}' "$tmp/$name.log")"
  if [ "$name" = deterministic ]; then
    python3 benchmarks/measure.py --base "$base" --repeat 5
    python3 benchmarks/measure.py --base "$base" --repeat 3 --corpus benchmarks/corpus-cern.json --out benchmarks/results-cern.json
  else
    python3 benchmarks/measure.py --base "$base" --repeat 3 --out benchmarks/results-local-model.json
    python3 - <<'PY'
import json
from pathlib import Path
r = json.loads(Path("benchmarks/results-local-model.json").read_text())
if not all("local model +" in str(s.get("inference")) for s in r["runs"]):
    raise SystemExit("The model run fell back to deterministic mode; do not count it as a model benchmark.")
PY
  fi
  kill "$server"; wait "$server" 2>/dev/null || :
  server=''
}
run_mode deterministic ''
if [ -n "${NEXORA_MODEL_RUNTIME:-}" ]; then run_mode model "$NEXORA_MODEL_RUNTIME"; fi
