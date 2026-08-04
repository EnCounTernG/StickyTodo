param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Backup', 'Restore')]
    [string]$Action,

    [Parameter(Mandatory = $true)]
    [string]$PortableRoot,

    [Parameter(Mandatory = $true)]
    [string]$BackupRoot,

    [Parameter(Mandatory = $true)]
    [string]$ExamplesRoot
)

$ErrorActionPreference = 'Stop'
$portableFiles = @(
    'data\memos.json',
    'data\weekly_reports.json',
    'config.json'
)

if ($Action -eq 'Backup') {
    New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null
    foreach ($relativePath in $portableFiles) {
        $source = Join-Path $PortableRoot $relativePath
        if (Test-Path -LiteralPath $source) {
            $destination = Join-Path $BackupRoot $relativePath
            New-Item -ItemType Directory -Force -Path (Split-Path $destination -Parent) | Out-Null
            Copy-Item -LiteralPath $source -Destination $destination -Force
        }
    }
    exit 0
}

New-Item -ItemType Directory -Force -Path (Join-Path $PortableRoot 'data') | Out-Null
foreach ($relativePath in $portableFiles) {
    $saved = Join-Path $BackupRoot $relativePath
    $destination = Join-Path $PortableRoot $relativePath
    if (Test-Path -LiteralPath $saved) {
        New-Item -ItemType Directory -Force -Path (Split-Path $destination -Parent) | Out-Null
        Copy-Item -LiteralPath $saved -Destination $destination -Force
    }
}

$defaults = @{
    'memos.json' = 'memos.example.json'
    'weekly_reports.json' = 'weekly_reports.example.json'
}
foreach ($name in $defaults.Keys) {
    $destination = Join-Path (Join-Path $PortableRoot 'data') $name
    if (-not (Test-Path -LiteralPath $destination)) {
        $example = Join-Path $ExamplesRoot $defaults[$name]
        Copy-Item -LiteralPath $example -Destination $destination -Force
    }
}
