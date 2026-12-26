#!/bin/sh
# Ask the bridge one question:  ./examples/ask.sh "Is a daily backup enough for a home lab?"
set -eu
cd "$(dirname "$0")/.."
BODY=$(python3 -c 'import json,sys; print(json.dumps({"messages":[{"role":"user","content":sys.argv[1]}]}))' "$1")
curl -sS "http://127.0.0.1:${PORT:-7731}/v1/chat/completions" \
  -H "Authorization: Bearer $(cat secrets/bridge.key)" -H "Content-Type: application/json" -d "$BODY"
echo
