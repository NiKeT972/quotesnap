#!/usr/bin/env bash
# QuoteSnap one-command start for macOS / Linux.
# Needs Python 3.11 or 3.12 and Node.js 20+. Works with no API keys (demo mode).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

# --- pick a Python 3.11/3.12
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.12 python3.11 python3; do command -v "$c" >/dev/null && { PY="$c"; break; }; done
fi
"$PY" -c 'import sys; assert sys.version_info[:2] in ((3,11),(3,12)), sys.version' 2>/dev/null \
  || echo "[QuoteSnap] Warning: $PY is not Python 3.11/3.12; continuing anyway."

# --- backend virtualenv + packages (reinstalled only when requirements.txt changes)
if [ ! -d backend/.venv ]; then
  echo "[QuoteSnap] Creating virtual environment..."
  "$PY" -m venv backend/.venv
fi
# shellcheck disable=SC1091
source backend/.venv/bin/activate
if ! cmp -s backend/requirements.txt backend/.venv/requirements.installed; then
  echo "[QuoteSnap] Installing Python packages..."
  python -m pip install --upgrade pip >/dev/null
  pip install -r backend/requirements.txt
  cp backend/requirements.txt backend/.venv/requirements.installed
fi

# --- .env (optional; demo mode works without keys)
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[QuoteSnap] Created .env from .env.example. Add GROQ_API_KEY for vision extraction (optional)."
fi

# --- frontend build (npm install only when package.json changes)
if command -v npm >/dev/null; then
  pushd frontend >/dev/null
  if ! cmp -s package.json node_modules/.package.installed; then
    echo "[QuoteSnap] Installing UI packages..."
    npm install --no-audit --no-fund
    cp package.json node_modules/.package.installed
  fi
  echo "[QuoteSnap] Building the UI..."
  npm run build --silent
  popd >/dev/null
elif [ ! -f frontend/dist/index.html ]; then
  echo "[QuoteSnap] Node.js not found and the UI is not built. Install Node.js 20+ from nodejs.org." >&2
  exit 1
fi

PORT="${PORT:-8000}"
echo
echo "[QuoteSnap] Running on http://localhost:$PORT  (Ctrl+C to stop)"
( sleep 2; (command -v open >/dev/null && open "http://localhost:$PORT") \
  || (command -v xdg-open >/dev/null && xdg-open "http://localhost:$PORT") || true ) >/dev/null 2>&1 &
cd backend
exec python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
