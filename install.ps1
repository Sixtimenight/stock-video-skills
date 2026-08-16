param(
    [string]$CodexHome,
    [string]$Destination,
    [switch]$SkipDependencies
)

$ErrorActionPreference = "Stop"
$installer = Join-Path $PSScriptRoot "install.py"
$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    $pythonExe = $python.Source
    $pythonArgs = @()
} else {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if (-not $py) {
        throw "Python 3 is required. Install Python, then run this installer again."
    }
    $pythonExe = $py.Source
    $pythonArgs = @("-3")
}

$args = @($pythonArgs + @($installer))
if ($CodexHome) { $args += @("--codex-home", $CodexHome) }
if ($Destination) { $args += @("--destination", $Destination) }
if ($SkipDependencies) { $args += "--skip-dependencies" }
& $pythonExe @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
