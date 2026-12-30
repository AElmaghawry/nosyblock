# Build dist\NosyBlock-Setup-<version>.exe. Needs Inno Setup 6 and: pip install -r packaging\windows\requirements.txt
#Requires -Version 7.4
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location "$PSScriptRoot\..\.."
$ver = python -c "import nosyblock; print(nosyblock.__version__)"
python -m PyInstaller --noconfirm --clean --windowed --name NosyBlock --paths . --specpath build `
  --icon "$PWD\data\nosyblock.ico" --add-data "$PWD\data\nosyblock.ico;data" `
  --add-data "$PWD\nosyblock\quotes.json;nosyblock" packaging\windows\launcher.py
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /Qp "/DAppVersion=$ver" packaging\windows\installer.iss
Write-Output "dist\NosyBlock-Setup-$ver.exe"
