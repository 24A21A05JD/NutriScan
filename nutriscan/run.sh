#!/usr/bin/env bash
# One-command local run: backend on :8000, web client on :5500. Dev mode (no Firebase) unless DEV_MODE=0.
cd "$(dirname "$0")/backend" || exit 1
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate && pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
export DEV_MODE="${DEV_MODE:-1}" CORS_ORIGINS="http://localhost:5500,http://127.0.0.1:5500"
(cd ../web && python3 -m http.server 5500 >/dev/null 2>&1) &
trap 'kill 0' EXIT
echo "Open http://localhost:5500  (set ANTHROPIC_API_KEY in backend/.env for real scans)"
uvicorn main:app --port 8000
