$ErrorActionPreference = 'Stop'
$portableRoot = Join-Path $PSScriptRoot 'dist\StickyTodo'
$running = Get-Process -Name StickyTodo -ErrorAction SilentlyContinue | Where-Object {
    $_.Path -eq (Join-Path $portableRoot 'StickyTodo.exe')
}
if ($running) {
    throw 'Exit the installed StickyTodo instance before rebuilding this directory.'
}
$examplesRoot = Join-Path $PSScriptRoot 'data'
$dataHelper = Join-Path $PSScriptRoot 'scripts\portable_data.ps1'
$backupRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("StickyTodo-build-" + [guid]::NewGuid())

& $dataHelper -Action Backup -PortableRoot $portableRoot -BackupRoot $backupRoot -ExamplesRoot $examplesRoot
try {
    & .\.venv\Scripts\pyinstaller.exe --noconfirm --clean StickyTodo.spec
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }
    & $dataHelper -Action Restore -PortableRoot $portableRoot -BackupRoot $backupRoot -ExamplesRoot $examplesRoot
    Copy-Item .\README.md .\dist\StickyTodo\README.md -Force
    Write-Host 'Portable app: dist\StickyTodo\StickyTodo.exe'
}
finally {
    if (Test-Path -LiteralPath $backupRoot) {
        & $dataHelper -Action Restore -PortableRoot $portableRoot -BackupRoot $backupRoot -ExamplesRoot $examplesRoot
        Remove-Item -LiteralPath $backupRoot -Recurse -Force
    }
}
