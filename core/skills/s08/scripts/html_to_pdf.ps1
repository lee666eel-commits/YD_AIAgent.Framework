# Akimbo: HTML -> fixed-version PDF via Edge headless, then verify page count.
# Comments kept ASCII on purpose: PowerShell 5.1 mis-decodes non-BOM UTF-8 scripts
# under the system codepage, which silently breaks lines with CJK in them.
# Usage: powershell -File html_to_pdf.ps1 -Html "<in.html>" -Pdf "<out.pdf>" [-ExpectPages N]
param(
  [Parameter(Mandatory=$true)][string]$Html,
  [Parameter(Mandatory=$true)][string]$Pdf,
  [int]$ExpectPages = 0
)

$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe" }
if (-not (Test-Path $edge)) { Write-Error "Edge not found"; exit 1 }

$htmlFull = (Resolve-Path $Html).Path
# System.Uri encodes CJK paths -> file:///C:/.../%E6%B5%B7... (avoids "filename parsed as URL").
$uri = (New-Object System.Uri($htmlFull)).AbsoluteUri
# Unique temp profile: avoids fighting an already-open Edge (else 0x5 / exit 21).
$prof = Join-Path $env:TEMP ("edge_akimbo_" + [guid]::NewGuid().ToString("N"))

# -Wait blocks until Edge exits, so the PDF is fully written before we read (no race).
$edgeArgs = @('--headless=new','--disable-gpu','--no-pdf-header-footer',"--user-data-dir=$prof","--print-to-pdf=$Pdf",$uri)
Start-Process -FilePath $edge -ArgumentList $edgeArgs -NoNewWindow -Wait

# Small retry in case a file handle lingers briefly after exit.
$enc = [System.Text.Encoding]::GetEncoding("iso-8859-1")
$bytes = $null
for ($i = 0; $i -lt 20; $i++) {
  if (Test-Path $Pdf) {
    try { $bytes = [System.IO.File]::ReadAllBytes($Pdf); if ($bytes.Length -gt 0) { break } } catch { }
  }
  Start-Sleep -Milliseconds 150
}
Remove-Item -Recurse -Force $prof -ErrorAction SilentlyContinue

if ($null -eq $bytes -or $bytes.Length -eq 0) { Write-Error "PDF not produced: $Pdf"; exit 1 }

# Count /Type/Page objects (more robust than /Count, which some Edge builds compress into object streams).
$pages = ([regex]::Matches($enc.GetString($bytes), '/Type\s*/Page(?![s])')).Count

if ($ExpectPages -gt 0 -and $pages -ne $ExpectPages) {
  Write-Output "WARN: $Pdf has $pages pages, expected $ExpectPages -- tighten @page margin / font-size / line-height and reprint"
  exit 2
}
Write-Output "OK: $Pdf  Pages: $pages"
