param([string]$m)
$refFiles=@((Join-Path $m 'MEMORY.md'),(Join-Path $m 'reference_compendium.md') | ? { Test-Path -LiteralPath $_ })+(Get-ChildItem (Join-Path $m 'archive') -File -Filter *.md -EA SilentlyContinue | % FullName)+(Get-ChildItem $m -Filter 'feedback_principle_*.md' | % FullName)
$txt=($refFiles | % { [IO.File]::ReadAllText($_) }) -join "`n"
$free=Get-ChildItem $m -Filter 'feedback_*.md' | ? { $_.Name -notlike 'feedback_principle_*' -and -not $txt.Contains($_.BaseName) } | % BaseName
$ripe=@()
foreach($p in Get-ChildItem $m -Filter 'feedback_principle_*.md'){
  $c=[IO.File]::ReadAllText($p.FullName); $sec=[regex]::Match($c,'(?s)## 候选[^\n]*\n(.*?)(\n## |\z)').Groups[1].Value
  foreach($row in ($sec -split "`n")){ if($row -match '^\|' -and $row -notmatch '^\|\s*-' -and $row -notmatch '篇数'){ $cells=$row.Trim().Trim('|').Split('|'); $n=[regex]::Match($cells[-1],'\d+').Value; if($n -and [int]$n -ge 2){ $ripe+="$($p.BaseName): $($cells[0].Trim())（$n 篇）" } } }
}
$mem=Get-Item (Join-Path $m 'MEMORY.md'); $lines=(Get-Content $mem.FullName).Count
[pscustomobject]@{free=$free; ripe=$ripe; lines=$lines; bytes=$mem.Length; warn=($lines -ge 180 -or $mem.Length -ge 23040)}
