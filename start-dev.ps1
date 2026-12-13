Write-Host "Starting FinShield AI Backend (port 8010) and Frontend (port 3000)..." -ForegroundColor Cyan

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; npm.cmd --prefix frontend run dev"

Write-Host "Open http://localhost:3000 on this PC." -ForegroundColor Green
