param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$HermesArgs
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment not found. Creating .venv and installing dependencies..."
    python -m venv "$ProjectRoot\.venv"
    & "$ProjectRoot\.venv\Scripts\python.exe" -m pip install --upgrade pip
    & "$ProjectRoot\.venv\Scripts\python.exe" -m pip install -e ".[cli,pty]"
}

# Force UTF-8 to avoid Windows GBK encoding issues in Hermes output.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

if ($HermesArgs.Count -eq 0) {
    & "$ProjectRoot\.venv\Scripts\hermes.exe"
}
else {
    & "$ProjectRoot\.venv\Scripts\hermes.exe" @HermesArgs
}
