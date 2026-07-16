#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ -x ".venv/Scripts/python.exe" ]]; then
  exec ./.venv/Scripts/python.exe main.py
fi

exec python main.py
