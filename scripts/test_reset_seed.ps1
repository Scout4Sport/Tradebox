param(
    [switch]$SkipTests,
    [switch]$FullReset
)

$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    throw "Python venv not found at $py"
}

Write-Host "Applying migrations..."
& $py manage.py migrate

if ($FullReset) {
    Write-Host "Full reset selected: flushing entire database and reseeding."
    & $py manage.py seed_test_data --reset-all --confirm-reset-all
} else {
    Write-Host "Refreshing demo/test data only (non-demo tenant data is preserved)."
    & $py manage.py seed_test_data
}

if (-not $SkipTests) {
    Write-Host "Running test suite..."
    & $py manage.py test
}

Write-Host "Done."
