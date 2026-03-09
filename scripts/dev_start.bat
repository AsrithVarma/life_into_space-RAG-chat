@echo off
REM ==========================================================================
REM Life Into Space RAG Chat -- Development Launcher (Windows)
REM ==========================================================================
REM This script checks prerequisites, runs migrations, and starts the backend
REM and frontend in separate command windows.
REM ==========================================================================

setlocal enabledelayedexpansion

echo.
echo ========================================
echo  Life Into Space RAG Chat -- Dev Launcher
echo ========================================
echo.

REM --------------------------------------------------------------------------
REM Resolve project root (parent of scripts/)
REM --------------------------------------------------------------------------
set "PROJECT_ROOT=%~dp0.."

REM --------------------------------------------------------------------------
REM 1. Check PostgreSQL
REM --------------------------------------------------------------------------
echo [1/5] Checking PostgreSQL ...

sc query postgresql-x64-18 >nul 2>&1
if %errorlevel% equ 0 (
    echo       PostgreSQL service found.
) else (
    sc query postgresql-x64-17 >nul 2>&1
    if !errorlevel! equ 0 (
        echo       PostgreSQL service found.
    ) else (
        sc query postgresql-x64-16 >nul 2>&1
        if !errorlevel! equ 0 (
            echo       PostgreSQL service found.
        ) else (
            REM Fallback: try connecting directly
            pg_isready >nul 2>&1
            if !errorlevel! neq 0 (
                echo [WARNING] Could not detect a running PostgreSQL service.
                echo          Make sure PostgreSQL is running on port 5432.
                echo          If using Docker, run: docker compose up -d
                echo.
                pause
            ) else (
                echo       PostgreSQL is accepting connections.
            )
        )
    )
)

REM --------------------------------------------------------------------------
REM 2. Check Ollama
REM --------------------------------------------------------------------------
echo [2/5] Checking Ollama ...

curl -s http://localhost:11434/api/version >nul 2>&1
if %errorlevel% neq 0 (
    echo [WARNING] Ollama does not appear to be running on port 11434.
    echo          Start Ollama and pull a model:
    echo            ollama pull llama3.2:latest
    echo.
    pause
) else (
    echo       Ollama is running.
)

REM --------------------------------------------------------------------------
REM 3. Check backend .env
REM --------------------------------------------------------------------------
echo [3/5] Checking backend .env ...

if not exist "%PROJECT_ROOT%\backend\.env" (
    echo [WARNING] backend\.env not found.
    echo          Creating from .env.example -- please edit the DATABASE_URL password.
    copy "%PROJECT_ROOT%\.env.example" "%PROJECT_ROOT%\backend\.env" >nul
    echo          File created at: backend\.env
    echo.
)

REM --------------------------------------------------------------------------
REM 4. Run Alembic migrations
REM --------------------------------------------------------------------------
echo [4/5] Running database migrations ...

pushd "%PROJECT_ROOT%\backend"
python -m alembic upgrade head
if %errorlevel% neq 0 (
    echo [ERROR] Alembic migration failed. Check your DATABASE_URL and that
    echo        the ragdb database exists with the vector extension enabled.
    popd
    pause
    exit /b 1
)
popd

echo       Migrations applied.

REM --------------------------------------------------------------------------
REM 5. Start backend and frontend
REM --------------------------------------------------------------------------
echo [5/5] Starting services ...

echo       Starting backend  (uvicorn on port 8000) ...
start "RAG Chat Backend" cmd /k "cd /d "%PROJECT_ROOT%\backend" && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

echo       Starting frontend (Vite on port 3000) ...
start "RAG Chat Frontend" cmd /k "cd /d "%PROJECT_ROOT%\frontend" && npm run dev"

echo.
echo ========================================
echo  All services launched.
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:3000
echo  API docs: http://localhost:8000/docs
echo ========================================
echo.

endlocal
