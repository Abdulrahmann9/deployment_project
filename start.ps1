param(
    [ValidateSet('App', 'Stack')][string]$Mode = 'App',
    [string]$PythonExecutable,
    [switch]$PrepareOnly
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Assert-Success([string]$Message) {
    if ($LASTEXITCODE -ne 0) { throw $Message }
}

if ($Mode -eq 'Stack') {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker was not found. Install and start Docker Desktop, then open a new terminal and retry. To run just the app, double-click Start.cmd.'
    }
    & docker info *> $null
    Assert-Success 'Docker is not running. Start Docker Desktop and wait for its engine to be ready.'
    & docker compose version
    Assert-Success 'Docker Compose is unavailable. Install Docker Desktop with Compose support.'
    if (-not (Test-Path -LiteralPath '.env')) {
        $passwordBytes = New-Object byte[] 24
        $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $generator.GetBytes($passwordBytes) } finally { $generator.Dispose() }
        $localPassword = [Convert]::ToBase64String($passwordBytes)
        Set-Content -LiteralPath '.env' -Value "GRAFANA_ADMIN_PASSWORD=$localPassword" -Encoding ascii
        Write-Host 'Created .env with a local Grafana password. This file is excluded from Git.'
    }
    & docker compose config --quiet
    Assert-Success 'Compose configuration failed. Check the error above and your .env file.'
    if ($PrepareOnly) { exit 0 }
    & docker compose up --build --detach --wait --wait-timeout 180
    Assert-Success 'The stack failed to start. Run docker compose logs to inspect it.'
    Write-Host 'App: http://localhost:8000'
    Write-Host 'Grafana: http://localhost:3000 (admin; password is in .env)'
    Write-Host 'Prometheus: http://localhost:9090'
    exit 0
}

$venvPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    $candidates = @()
    if ($PythonExecutable) { $candidates += $PythonExecutable }
    else {
        foreach ($commandName in @('py', 'python', 'python3')) {
            $command = Get-Command $commandName -ErrorAction SilentlyContinue
            if ($command -and $command.Source -notlike '*WindowsApps\python*') { $candidates += $command.Source }
        }
    }
    $selectedPython = $null
    foreach ($candidate in $candidates) {
        & $candidate -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>$null
        if ($LASTEXITCODE -eq 0) { $selectedPython = $candidate; break }
    }
    if (-not $selectedPython) { throw 'Python 3.12 or later was not found. Install Python from python.org, enable PATH, and retry.' }
    & $selectedPython -m venv .venv
    Assert-Success 'Could not create the Python environment.'
}

$hasher = [Security.Cryptography.SHA256]::Create()
try {
    $requirementsText = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'requirements.txt')) + [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'requirements-dev.txt'))
    $requirementsHash = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($requirementsText)))
} finally { $hasher.Dispose() }
$stamp = Join-Path $PSScriptRoot '.venv/requirements.sha256'
if (-not (Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $requirementsHash) {
    & $venvPython -m pip install -r requirements-dev.txt
    Assert-Success 'Dependencies could not be installed. Check your internet connection and retry.'
    Set-Content -LiteralPath $stamp -Value $requirementsHash -Encoding ascii
}
if ($PrepareOnly) { Write-Host 'Python environment is ready.'; exit 0 }
Write-Host 'Open http://localhost:8000 in your browser. Press Ctrl+C here to stop the app.'
& $venvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Assert-Success 'The app stopped with an error. If port 8000 is busy, stop the earlier app or Docker stack first.'
