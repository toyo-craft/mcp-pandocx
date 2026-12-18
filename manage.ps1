param(
    [ValidateSet('install','update','list','use','rollback','register','examples','doctor')][string]$Action = 'list',
    [ValidateSet('validated','latest')][string]$Mode,
    [string]$InstallRoot,
    [string]$Version,
    [string]$Clients,
    [ValidateSet('ask','validated','stop')][string]$Fallback = 'ask',
    [switch]$Offline,
    [switch]$NonInteractive,
    [switch]$ReplaceExisting
)
$ErrorActionPreference = 'Stop'
if (-not $InstallRoot) {
    if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'state.json')) { $InstallRoot = $PSScriptRoot }
    else { $InstallRoot = Join-Path $env:LOCALAPPDATA 'mcp-pandocx' }
}
$ManagerPath = Join-Path $PSScriptRoot 'manager.py'
if (-not (Test-Path -LiteralPath $ManagerPath)) { $ManagerPath = Join-Path $PSScriptRoot 'package\manager.py' }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv is required on PATH. See docs/INSTALL.md.' }
$ManagerArgs = @($Action, '--root', $InstallRoot, '--fallback', $Fallback)
if ($Mode) { $ManagerArgs += @('--mode', $Mode) }
if ($Version) { $ManagerArgs += @('--version', $Version) }
if ($Clients) { $ManagerArgs += @('--clients', $Clients) }
if ($Offline) { $ManagerArgs += '--offline' }
if ($NonInteractive) { $ManagerArgs += '--non-interactive' }
if ($ReplaceExisting) { $ManagerArgs += '--replace-existing' }
$UvArgs = @('--cache-dir', (Join-Path $InstallRoot 'cache\uv'))
if ($Offline) { $UvArgs += '--offline' }
& uv @UvArgs run --no-project --no-config --python 3.13 python -X utf8 $ManagerPath @ManagerArgs
exit $LASTEXITCODE
