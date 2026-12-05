#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f "frontend/dist/index.html" ]; then
  echo "[VoiceGuard AI] Building frontend bundle..."
  (cd frontend && npm install && npm run build)
fi

export VOICEGUARD_SEED_SAMPLES=1
echo "[VoiceGuard AI] Starting unified dashboard + API on http://127.0.0.1:8000"
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
