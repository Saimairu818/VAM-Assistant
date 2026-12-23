$ErrorActionPreference = "Stop"
$projRoot = Split-Path -Parent $PSScriptRoot
$cfgPath = Join-Path $projRoot "config.json"
$cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
$vamRoot = $cfg.vam_root
$src = Join-Path $projRoot "plugin\VaMVaultBridge.cs"
$dstDir = Join-Path $vamRoot "Custom\Scripts\VaMVaultBridge"
New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
$dst = Join-Path $dstDir "VaMVaultBridge.cs"
Copy-Item -LiteralPath $src -Destination $dst -Force
Write-Host "Deployed VaMVaultBridge.cs -> $dst"
