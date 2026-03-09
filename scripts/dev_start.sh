#!/usr/bin/env bash
# ==========================================================================
# Life Into Space RAG Chat -- Development Launcher (Linux / macOS)
# ==========================================================================
# This script checks prerequisites, runs migrations, and starts the backend
# and frontend in separate terminal windows / tabs.
#
# Usage:
#   chmod +x scripts/dev_start.sh
#   ./scripts/dev_start.sh
# ==========================================================================

set -euo pipefail

# --------------------------------------------------------------------------
# Resolve project root (parent of scripts/)
# --------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# --------------------------------------------------------------------------
# Colours for output
# --------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Colour

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

echo ""
echo "========================================"
echo " Life Into Space RAG Chat -- Dev Launcher"
echo "========================================"
echo ""

# --------------------------------------------------------------------------
# 1. Check PostgreSQL
# --------------------------------------------------------------------------
echo "[1/5] Checking PostgreSQL ..."

if command -v pg_isready &>/dev/null; then
    if pg_isready -q 2>/dev/null; then
        info "PostgreSQL is accepting connections."
    else
        warn "PostgreSQL does not appear to be running."
        warn "Start it with:  sudo systemctl start postgresql"
        warn "Or if using Docker:  docker compose up -d"
        echo ""
    fi
else
    # pg_isready not on PATH -- try a raw TCP check on port 5432
    if (echo >/dev/tcp/localhost/5432) 2>/dev/null; then
        info "Something is listening on port 5432 (assuming PostgreSQL)."
    else
        warn "Could not detect PostgreSQL on port 5432."
        warn "Make sure PostgreSQL is running before continuing."
        echo ""
    fi
fi

# --------------------------------------------------------------------------
# 2. Check Ollama
# --------------------------------------------------------------------------
echo "[2/5] Checking Ollama ..."

if curl -sf http://localhost:11434/api/version >/dev/null 2>&1; then
    info "Ollama is running."
else
    warn "Ollama does not appear to be running on port 11434."
    warn "Start it with:  ollama serve"
    warn "Then pull a model:  ollama pull llama3.2:latest"
    echo ""
fi

# --------------------------------------------------------------------------
# 3. Check backend .env
# --------------------------------------------------------------------------
echo "[3/5] Checking backend .env ..."

if [ ! -f "$PROJECT_ROOT/backend/.env" ]; then
    warn "backend/.env not found. Creating from .env.example ..."
    cp "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/backend/.env"
    warn "Please edit backend/.env and set your DATABASE_URL password."
    echo ""
else
    info "backend/.env exists."
fi

# --------------------------------------------------------------------------
# 4. Run Alembic migrations
# --------------------------------------------------------------------------
echo "[4/5] Running database migrations ..."

pushd "$PROJECT_ROOT/backend" >/dev/null
if python -m alembic upgrade head; then
    info "Migrations applied."
else
    error "Alembic migration failed. Check your DATABASE_URL and that"
    error "the ragdb database exists with the vector extension enabled."
    popd >/dev/null
    exit 1
fi
popd >/dev/null

# --------------------------------------------------------------------------
# 5. Start backend and frontend
# --------------------------------------------------------------------------
echo "[5/5] Starting services ..."

# --- Detect terminal emulator for opening new windows ---
open_terminal() {
    local title="$1"
    local cmd="$2"

    if [[ "$OSTYPE" == darwin* ]]; then
        # macOS -- use osascript to open a new Terminal.app tab
        osascript -e "
            tell application \"Terminal\"
                activate
                do script \"$cmd\"
            end tell
        "
    elif command -v gnome-terminal &>/dev/null; then
        gnome-terminal --title="$title" -- bash -c "$cmd; exec bash"
    elif command -v xterm &>/dev/null; then
        xterm -T "$title" -e bash -c "$cmd; exec bash" &
    elif command -v konsole &>/dev/null; then
        konsole --new-tab -e bash -c "$cmd; exec bash" &
    else
        # Fallback: run in background in current terminal
        warn "No GUI terminal detected. Running $title in background."
        bash -c "$cmd" &
    fi
}

info "Starting backend (uvicorn on port 8000) ..."
open_terminal "RAG Chat Backend" \
    "cd '$PROJECT_ROOT/backend' && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

info "Starting frontend (Vite on port 3000) ..."
open_terminal "RAG Chat Frontend" \
    "cd '$PROJECT_ROOT/frontend' && npm run dev"

echo ""
echo "========================================"
echo " All services launched."
echo " Backend:  http://localhost:8000"
echo " Frontend: http://localhost:3000"
echo " API docs: http://localhost:8000/docs"
echo "========================================"
echo ""
