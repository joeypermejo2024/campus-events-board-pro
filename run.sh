#!/usr/bin/env bash
# One-command local runner: installs dependencies, builds the frontend, prepares
# a SQLite database, and serves the API + UI together on http://127.0.0.1:8000.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# Node may live in a per-user tools directory on machines without a global install.
if ! command -v node >/dev/null 2>&1 && [ -x "$HOME/.local/node/bin/node" ]; then
  export PATH="$HOME/.local/node/bin:$PATH"
fi

for tool in node npm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Error: $tool is not on PATH. Install Node.js 20+ and rerun." >&2
    exit 1
  fi
done

NODE_MAJOR="$(node -p "process.versions.node.split('.')[0]")"
if [ "$NODE_MAJOR" -lt 18 ]; then
  echo "Error: Node.js 18+ is required (20+ recommended). Found $(node --version)." >&2
  exit 1
fi

VENV="$ROOT/backend/.venv"
if [ ! -x "$VENV/bin/python" ]; then
  PYTHON_BIN=""
  for candidate in python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
      "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)'; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
  if [ -z "$PYTHON_BIN" ]; then
    echo "Error: Python 3.12+ is required and was not found on PATH." >&2
    exit 1
  fi
  echo "Creating backend virtual environment..."
  if ! "$PYTHON_BIN" -m venv "$VENV"; then
    echo "Error: could not create the venv. On Debian/Ubuntu install python3.12-venv." >&2
    exit 1
  fi
fi
PY="$VENV/bin/python"

if ! "$PY" -m pip --version >/dev/null 2>&1; then
  echo "Bootstrapping pip in the virtual environment..."
  "$PY" -m ensurepip --upgrade >/dev/null
fi

echo "Installing backend dependencies..."
"$PY" -m pip install --quiet --disable-pip-version-check -r "$ROOT/backend/requirements.txt"

cd "$ROOT/frontend"
if [ ! -d node_modules ] || [ "$ROOT/frontend/package-lock.json" -nt "$ROOT/frontend/node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm ci --no-audit --no-fund
fi
echo "Building frontend..."
npm run build

cd "$ROOT/backend"
# SQLite keeps the first run dependency-free. Export DATABASE_URL to use Postgres.
export DATABASE_URL="${DATABASE_URL:-sqlite:///./dev.db}"
export ENVIRONMENT="${ENVIRONMENT:-development}"

if [[ "$DATABASE_URL" == sqlite* ]]; then
  echo "Preparing SQLite database (backend/dev.db)..."
  "$PY" -m app.seed --create-tables
else
  echo "Applying database migrations..."
  "$PY" -m alembic upgrade head
  "$PY" -m app.seed
fi

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"

cat <<BANNER

Campus Events Pro Plus is starting.

  App:       http://$HOST:$PORT
  API docs:  http://$HOST:$PORT/docs
  Member:    member@example.com / demo-password-123
  Organizer: organizer@example.com / demo-password-123

Press Ctrl+C to stop. Use PORT=8001 or HOST=0.0.0.0 to override.

BANNER

exec "$PY" -m uvicorn app.main:app --reload --host "$HOST" --port "$PORT"
