# Starts FraudLens at http://localhost:8010  (MongoDB must be running)
Set-Location $PSScriptRoot
$need = "import fastapi, uvicorn, pymongo, pandas, pyarrow, xgboost, jwt, bcrypt"
$ErrorActionPreference = "SilentlyContinue"
$py = @(".\.venv\Scripts\python.exe", "$env:LOCALAPPDATA\Microsoft\WindowsApps\python.exe") + @(Get-Command python -All | ForEach-Object Source) |
    Where-Object { $_ -and (Test-Path $_) } | Where-Object { & $_ -c $need 2>$null; $LASTEXITCODE -eq 0 } | Select-Object -First 1
$ErrorActionPreference = "Continue"
if (-not $py) {
    Write-Host "Installing Python libraries (first time only, about 300 MB)..."
    python -m venv .venv; $py = ".\.venv\Scripts\python.exe"; & $py -m pip install -r backend\requirements.txt
}
if (-not (Test-Path "frontend\dist\index.html")) { Push-Location frontend; npm install; npm run build; Pop-Location }
Write-Host "Using $py"
& $py -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8010
