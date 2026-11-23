Set-Location "C:\Users\chris\Documents\muse_clone"

$envFile = ".\.env"

if (-not (Test-Path $envFile)) {
    Write-Host "ERROR: No se encuentra el archivo .env" -ForegroundColor Red
    exit 1
}

$requiredVariables = @(
    "DATABASE_URL",
    "XAI_API_KEY",
    "OTEL_SERVICE_NAME",
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "OTEL_EXPORTER_OTLP_PROTOCOL",
    "OTEL_EXPORTER_OTLP_HEADERS"
)

foreach ($variableName in $requiredVariables) {
    $line = Get-Content $envFile |
        Where-Object { $_ -match "^$variableName=" } |
        Select-Object -First 1

    if (-not $line) {
        Write-Host "ERROR: $variableName no existe en .env" -ForegroundColor Red
        exit 1
    }

    $value = $line.Substring($variableName.Length + 1).Trim()

    if ([string]::IsNullOrWhiteSpace($value)) {
        Write-Host "ERROR: $variableName esta vacia" -ForegroundColor Red
        exit 1
    }

    Set-Item -Path "Env:$variableName" -Value $value
}

# Forzar Psycopg a usar la implementacion Python con libpq firmada
$postgresBin = "C:\Program Files\PostgreSQL\17\bin"

if (-not (Test-Path "$postgresBin\libpq.dll")) {
    Write-Host "ERROR: No se encuentra libpq.dll de PostgreSQL 17" -ForegroundColor Red
    exit 1
}

$env:PATH = "$postgresBin;" + $env:PATH
$env:PSYCOPG_IMPL = "python"

$existingServer = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue

if ($existingServer) {
    Write-Host "BRLOX AI ya esta ejecutandose en el puerto 8000." -ForegroundColor Yellow
    exit 0
}

Write-Host "================================"
Write-Host "       ARRANCANDO BRLOX AI"
Write-Host "================================"
Write-Host ""
Write-Host "Entorno virtual: OK"
Write-Host "PostgreSQL: configurado"
Write-Host ""

& ".\venv\Scripts\python.exe" -c "from opentelemetry.instrumentation.auto_instrumentation import run; import sys; sys.argv=['opentelemetry-instrument', r'.\venv\Scripts\python.exe', '-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', '8000']; run()"

