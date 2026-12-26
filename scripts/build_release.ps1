param(
    [string]$Version = "v1.3.1"
)
$ErrorActionPreference = "Stop"
$projRoot = Split-Path -Parent $PSScriptRoot
$distDir = Join-Path $projRoot "dist"
$stageDir = Join-Path $distDir "VAM-Assistant-source"
$zipPath = Join-Path $distDir "VAM-Assistant-$Version-source.zip"

if (Test-Path $stageDir) { Remove-Item $stageDir -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
New-Item -ItemType Directory -Force -Path $stageDir | Out-Null

$items = @(
    "config.json",
    "requirements-build.txt",
    "LICENSE",
    "README.md",
    "README.zh-TW.md",
    "README.zh-CN.md",
    ".gitignore",
    "assets",
    "src",
    "plugin",
    "scripts",
    "tests"
)
foreach ($item in $items) {
    $src = Join-Path $projRoot $item
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $stageDir $item) -Recurse -Force
    }
}

# Remove any caches, binaries, or local runtime files from staging
Get-ChildItem -Path $stageDir -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Get-ChildItem -Path $stageDir -Recurse -File -Include "*.exe", "*.spec", "*.pyc", "*.pyo", "*.db", "*.db-wal", "*.db-shm", "config.local.json", "HANDOFF.md", "last_*_report.json" | Remove-Item -Force -ErrorAction SilentlyContinue

Compress-Archive -Path $stageDir -DestinationPath $zipPath -CompressionLevel Optimal
Remove-Item $stageDir -Recurse -Force

$szKB = [math]::Round((Get-Item $zipPath).Length / 1KB, 1)
Write-Host "Built source-only package: $zipPath ($szKB KB)"
