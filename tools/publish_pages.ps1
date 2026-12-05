# Run with: powershell -ExecutionPolicy Bypass -File tools/publish_pages.ps1
# (no registry change; process-scoped bypass only)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$env:MW_FORCE_TMPDIR = Join-Path $root 'wiki-engine\tmp'
$php = Join-Path $root 'wiki-engine\php\php.exe'
$edit = Join-Path $root 'wiki-engine\mediawiki\maintenance\edit.php'
$gen = Join-Path $root 'wiki-engine\tmp\gen'
$manifest = Get-Content -Encoding UTF8 -LiteralPath (Join-Path $gen 'manifest.txt')
foreach ($line in $manifest) {
  if (-not $line.Trim()) { continue }
  $parts = $line -split "`t"
  $title = $parts[0]; $file = $parts[1]
  $path = Join-Path $gen $file
  if (-not (Test-Path -LiteralPath $path)) { throw ('missing ' + $path) }
  $text = Get-Content -Raw -Encoding UTF8 -LiteralPath $path
  Write-Output ('publishing: ' + $title + ' (' + $text.Length + ' chars)')
  $text | & $php $edit --summary='generated from notes/ md source' $title
  if ($LASTEXITCODE -ne 0) { throw ('failed: ' + $title) }
}
Write-Output 'PUBLISH DONE'
