@echo off
REM One-command local run for Windows: backend on :8000, web client on :5500 (dev mode)
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
if not exist .env copy .env.example .env
set DEV_MODE=1
set CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
start "NutriScan web" /d "%~dp0web" python -m http.server 5500
echo Open http://localhost:5500  (set ANTHROPIC_API_KEY in backend\.env for real scans)
uvicorn main:app --port 8000
