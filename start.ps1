$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting SmartTrip AI × TripMind UI..." -ForegroundColor Cyan
Write-Host "  Backend API : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "  Frontend UI : http://127.0.0.1:5173" -ForegroundColor Green

$backendJob = Start-Process -FilePath "$Root\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "api_server:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $Root -PassThru
try {
    Set-Location "$Root\frontend"
    npm run dev
} finally {
    if ($backendJob -and -not $backendJob.HasExited) {
        Stop-Process -Id $backendJob.Id -Force
    }
}
