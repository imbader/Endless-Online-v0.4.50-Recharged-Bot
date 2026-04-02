#Requires -Version 5.1
<#
.SYNOPSIS
  Copies NSBOT 4.1 public release files (no user profiles/settings) to a target folder.

.USAGE
  From repo root (where ns-3.01.py lives), either:
    Double-click:  Copy-Public-Release.bat
    Or:
    cd /d "D:\path\to\NSBOT-repo"
    powershell -ExecutionPolicy Bypass -File ".\tools\copy_public_release.ps1"

  Full path (works from any directory):
    powershell -ExecutionPolicy Bypass -File "D:\path\to\NSBOT-repo\tools\copy_public_release.ps1"

  Custom output folder:
    powershell -ExecutionPolicy Bypass -File ".\tools\copy_public_release.ps1" -Destination "C:\Users\you\Desktop\Public Release\ns-4.1-OfficialRelease"
#>
param(
    [string] $Destination = "C:\Users\bader\Desktop\Public Release\ns-4.1-OfficialRelease"
)

$ErrorActionPreference = "Stop"
# tools/ -> repository root
$RepoRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "ns-3.01.py"))) {
    throw "Could not find ns-3.01.py; run this script from the repo (tools/copy_public_release.ps1)."
}

$src = $RepoRoot
$dst = $Destination
Write-Host "Repository: $src"
Write-Host "Destination: $dst"

New-Item -ItemType Directory -Force -Path $dst | Out-Null

$rootFiles = @(
    "ns-3.01.py",
    "eo_launcher.py",
    "eo_split_launcher.py",
    "aob_scan_endless.py",
    "aob_diff_clients.py",
    "input_spoofer.js",
    "Launch_EO.bat",
    "Copy-Public-Release.bat",
    "Start-NSBOT.bat",
    "launcher_config.example.json",
    "eo_split_config.example.json",
    "requirements.txt",
    "readme.md",
    ".gitignore"
)
foreach ($f in $rootFiles) {
    $p = Join-Path $src $f
    if (Test-Path -LiteralPath $p) {
        Copy-Item -LiteralPath $p -Destination $dst -Force
        Write-Host "  + $f"
    }
}

$configDst = Join-Path $dst "config"
New-Item -ItemType Directory -Force -Path $configDst | Out-Null
foreach ($f in @("README.md", "aob_overrides.example.json")) {
    $p = Join-Path (Join-Path $src "config") $f
    if (Test-Path -LiteralPath $p) {
        Copy-Item -LiteralPath $p -Destination (Join-Path $configDst $f) -Force
        Write-Host "  + config\$f"
    }
}

$wmSrc = Join-Path $src "walkable_maps"
$wmDst = Join-Path $dst "walkable_maps"
if (Test-Path -LiteralPath $wmSrc) {
    New-Item -ItemType Directory -Force -Path $wmDst | Out-Null
    robocopy $wmSrc $wmDst /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    # robocopy exit 0-7 = success
    if ($LASTEXITCODE -gt 7) {
        throw "robocopy failed with exit $LASTEXITCODE"
    }
    Write-Host "  + walkable_maps\ (mirror)"
}

$toolsDst = Join-Path $dst "tools"
New-Item -ItemType Directory -Force -Path $toolsDst | Out-Null
$scriptPath = if ($PSCommandPath) { $PSCommandPath } else { Join-Path $PSScriptRoot "copy_public_release.ps1" }
$selfName = Split-Path -Leaf $scriptPath
Copy-Item -LiteralPath $scriptPath -Destination (Join-Path $toolsDst $selfName) -Force
Write-Host "  + tools\$selfName"
$artSrc = Join-Path $src "tools\_Start-NSBOT-console-art.ps1"
if (Test-Path -LiteralPath $artSrc) {
    Copy-Item -LiteralPath $artSrc -Destination (Join-Path $toolsDst "_Start-NSBOT-console-art.ps1") -Force
    Write-Host "  + tools\_Start-NSBOT-console-art.ps1"
}

Write-Host "Done."
Write-Host "Excluded by design: config profiles (*.json presets), nsbot_config.json, logs, debug logs, game asset trees."
