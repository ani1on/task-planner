param([Parameter(Mandatory)][uri]$ApiUrl)
$ErrorActionPreference = 'Stop'
if ($ApiUrl.Scheme -ne 'https' -or $ApiUrl.UserInfo -or $ApiUrl.Query -or $ApiUrl.Fragment) { throw 'Provide a public HTTPS API URL' }
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force build | Out-Null
Set-Content -LiteralPath build/api-url.txt -Value $ApiUrl.AbsoluteUri.TrimEnd('/') -Encoding ascii
& .\venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name TaskPlanner --specpath build --paths . --collect-data client.themes --add-data "$($PWD.Path)\build\api-url.txt:client/core" client/main.py
if ($LASTEXITCODE) { throw 'Build failed' }
Get-FileHash dist/TaskPlanner.exe
