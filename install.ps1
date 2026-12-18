param(
    [ValidateSet('validated','latest')][string]$Mode,
    [string]$InstallRoot,
    [string]$Clients,
    [ValidateSet('ask','validated','stop')][string]$Fallback = 'ask',
    [switch]$Offline,
    [switch]$NonInteractive,
    [switch]$ReplaceExisting
)
& (Join-Path $PSScriptRoot 'manage.ps1') -Action install @PSBoundParameters
exit $LASTEXITCODE
