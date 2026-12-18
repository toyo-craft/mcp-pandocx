$ErrorActionPreference = 'Stop'
$State = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $State.active -or $State.active -notmatch '^[A-Za-z0-9._-]+$') { throw 'No valid active release.' }
$ReleasePath = Join-Path (Join-Path $PSScriptRoot 'releases') $State.active
$Manifest = Get-Content -LiteralPath (Join-Path $ReleasePath 'release.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($Manifest.status -ne 'passed') { throw 'Active release has not passed conversion tests.' }
foreach ($Property in $Manifest.environment.PSObject.Properties) {
    [Environment]::SetEnvironmentVariable($Property.Name, [string]$Property.Value, 'Process')
}
& (Join-Path $ReleasePath '.venv\Scripts\python.exe') -X utf8 (Join-Path $ReleasePath 'server.py')
exit $LASTEXITCODE
