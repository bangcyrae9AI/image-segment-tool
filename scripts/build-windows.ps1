param([string]$Version = '3.1.0')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path $PSScriptRoot -Parent
Push-Location $repoRoot
try {
    python -m PyInstaller --noconfirm --clean --onefile --windowed --name 'Image Segment Tool 3.0' --distpath dist --workpath build --specpath build client/main.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed' }
    $package = Join-Path $repoRoot 'release/portable'
    New-Item -ItemType Directory -Force -Path $package | Out-Null
    Copy-Item -LiteralPath 'dist/Image Segment Tool 3.0.exe' -Destination $package -Force
    foreach ($file in @('README.md','LICENSE','THIRD_PARTY_NOTICES.md')) {
        Copy-Item -LiteralPath $file -Destination $package -Force
    }
    Copy-Item -LiteralPath 'licenses' -Destination $package -Recurse -Force
    Compress-Archive -Path "$package/*" -DestinationPath "release/Image-Segment-Tool-$Version-Windows-x64-portable.zip" -Force
    $compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    if (-not (Test-Path -LiteralPath $compiler)) { throw 'Install Inno Setup 6 to build the installer.' }
    & $compiler "/DAppVersion=$Version" 'installer/windows.iss'
    if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
    $hashes = Get-ChildItem release -File | Where-Object Extension -in '.exe','.zip' | Sort-Object Name | ForEach-Object {
        "$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)"
    }
    [IO.File]::WriteAllLines((Join-Path $repoRoot 'release/SHA256SUMS.txt'), $hashes, [Text.UTF8Encoding]::new($false))
} finally { Pop-Location }
