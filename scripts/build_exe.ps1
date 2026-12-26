param(
    [string]$Version = "v1.3.2"
)
$ErrorActionPreference = "Stop"
$projRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projRoot
try {
    # Parse numeric version parts for Windows PE metadata (e.g. v1.1 -> 1.1.0.0)
    $cleanVer = $Version.Trim().TrimStart('v', 'V')
    $parts = @($cleanVer -split '\.' | ForEach-Object {
        if ($_ -match '^\d+$') { [int]$_ } else { 0 }
    })
    while ($parts.Count -lt 4) { $parts += 0 }
    $v1, $v2, $v3, $v4 = $parts[0], $parts[1], $parts[2], $parts[3]
    $verStr = "$v1.$v2.$v3.$v4"

    $buildDir = Join-Path $projRoot "build"
    New-Item -ItemType Directory -Force -Path $buildDir | Out-Null
    $verFile = Join-Path $buildDir "version_info.txt"
    $exeName = "VAM-Assistant-$Version"

    $verContent = @"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($v1, $v2, $v3, $v4),
    prodvers=($v1, $v2, $v3, $v4),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          u'040904B0',
          [
            StringStruct(u'CompanyName', u'Saimairu'),
            StringStruct(u'FileDescription', u'VAM Assistant'),
            StringStruct(u'FileVersion', u'$verStr'),
            StringStruct(u'InternalName', u'VAM-Assistant'),
            StringStruct(u'LegalCopyright', u'Copyright (c) 2026 Saimairu'),
            StringStruct(u'OriginalFilename', u'$exeName.exe'),
            StringStruct(u'ProductName', u'VAM Assistant'),
            StringStruct(u'ProductVersion', u'$Version')
          ]
        )
      ]
    ),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"@
    Set-Content -Path $verFile -Value $verContent -Encoding UTF8

    python -m PyInstaller `
        --noconfirm `
        --clean `
        --noconsole `
        --onefile `
        --name "$exeName" `
        --version-file "$verFile" `
        --icon "assets\icon.ico" `
        --paths "src" `
        --add-data "src\web\index.html;src\web" `
        --add-data "plugin\VaMVaultBridge.cs;plugin" `
        --add-data "config.json;." `
        --add-data "assets\icon.ico;assets" `
        --add-data "assets\icon.png;assets" `
        --hidden-import "server" `
        --hidden-import "vault_manager" `
        --hidden-import "tkinter" `
        --hidden-import "tkinter.filedialog" `
        --hidden-import "pystray._win32" `
        --hidden-import "PIL._tkinter_finder" `
        --hidden-import "certifi" `
        --collect-data "certifi" `
        "src\desktop_app.py"
    $exe = Join-Path $projRoot "dist\$exeName.exe"
    if (-not (Test-Path $exe)) { throw "Build finished but $exeName.exe not found!" }
    $mb = [math]::Round((Get-Item $exe).Length / 1MB, 2)
    Write-Host "Built standalone executable: $exe ($mb MB)"
} finally {
    Pop-Location
}
