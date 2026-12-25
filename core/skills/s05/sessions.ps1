param(
  [int]$Count = 15,
  [int]$Days = 0,
  [string]$Search = "",
  [string]$Export = "",
  [string]$OutFile = "",
  [switch]$OnlyLost,
  [switch]$All,
  [switch]$AllProjects,  # every folder under projects/, not just $ProjectDir
  # Claude Code names a project dir after the cwd with every non-alphanumeric char turned into '-'
  [string]$ProjectDir = (Join-Path (Join-Path $(if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }) ".claude") ("projects" + [IO.Path]::DirectorySeparatorChar + (($(if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME })) -replace '[^A-Za-z0-9]', '-'))),
  [string]$MemDir = (Join-Path (Join-Path $(if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }) ".claude") "memory")
)
# 找回误关/误删的 Claude Code 对话。删除对话只是从列表移除，.jsonl 原始文件仍在硬盘。
# 误关高亮原理：/clear 不写进当前会话，而是「新开」一个
# SessionStart:clear 的子会话。所以「某会话是否被 /clear 正常收尾」= 它时间上紧邻的
# 下一个会话是否由 :clear 诞生。下一个不是 :clear（而是 :startup 等）→ 未经 /clear 收尾 → 误关候选。
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$SkipPat = 'local-command-caveat|<system-reminder>|command-name|command-message|local-command-stdout|<caveat'
$GhostMark = '无文本用户消息'
$Dirs = if ($AllProjects) { @(Get-ChildItem (Split-Path $ProjectDir) -Directory | ForEach-Object { $_.FullName }) } else { @($ProjectDir) }

# ── se 栏（2026-08-23 加）──────────────────────────────────────────────
# 「误关」只判有没有 /clear 收尾，跟 /s02 无关；很多「误关」其实是干完活直接关窗。
# 这一栏才是「工作有没有落盘」。判据踩过两个坑，都别再犯：
#   ① 禁用 <command-name>/s02</command-name> 正则 —— /s02 可以打在句子里（句子中间也能打 /s02），
#      不生成 command-name 标签，正则全数漏报。改抓 /s02 技能正文特征串。
#   ② 技能正文出现 = /s02 被调用，**不等于跑完**。断电中断的特征就是「有调用、无产物」。
#      所以再验产物窗口：session 结束 ±30 分钟内有没有 progress-*.md / se-inbox 落盘。
# marker 用 skill 载入时的**目录前言路径**，不用「Session-End 跨 session 接续」——
# 后者在任何「讨论 /s02」的 session 里都会出现（本审计自身就被误判成中断）。
# ⚠️ jsonl 里反斜线是 JSON 转义的，必须写双反斜线，否则永远零命中（踩过）。
# 判据在 10 段已知真值上验过 10/10（5 跑过 / 5 没跑过），正反两向都能失败。
$SeMark = @('skills\\s02', 'skills/s02')  # jsonl stores the path JSON-escaped on Windows, plain on macOS/Linux
$SeWindowMin = 30
$SeArtifacts = @()
$SeArtifacts += @(Get-ChildItem (Join-Path $MemDir 'progress-*.md') -ErrorAction SilentlyContinue)
$SeArtifacts += @(Get-ChildItem (Join-Path $MemDir 'se-inbox') -Recurse -File -ErrorAction SilentlyContinue)
$SeArtifacts += @(Get-ChildItem (Join-Path $MemDir 'lines') -File -Filter *.md -ErrorAction SilentlyContinue)  # line.py/se write here

function Get-SeState($file) {
  $hit = Select-String -Path $file.FullName -Pattern $SeMark -SimpleMatch -List -Encoding UTF8 -ErrorAction SilentlyContinue
  if (-not $hit) { return '  无' }
  foreach ($a in $SeArtifacts) {
    if ([math]::Abs(($a.LastWriteTime - $file.LastWriteTime).TotalMinutes) -le $SeWindowMin) { return '  跑完' }
  }
  return '⚠️中断'   # /s02 起了头没落盘 —— 断电中断的特征，最该捞的就是这种
}

function Get-MsgText($content) {
  if ($null -eq $content) { return "" }
  if ($content -is [string]) { return $content }
  return (($content | Where-Object { $_.type -eq 'text' } | ForEach-Object { $_.text }) -join ' ')
}

# 用户真正说的话：压缩摘要不算；桌面版会在第一句前面贴 system-reminder，剪掉它、留下原话
function Get-UserText($o) {
  if ($o.isCompactSummary) { return "" }
  return ((Get-MsgText $o.message.content) -replace '(?s)<system-reminder>.*?</system-reminder>', '').Trim()
}

# 恢复命令：扫多个项目夹时要先回到那段对话原来的目录，resume 才找得到
function Get-ResumeCmd($path, $id) {
  if ($AllProjects) {
    foreach ($l in (Get-Content $path -Encoding UTF8 -TotalCount 25)) {
      try { $cwd = ($l | ConvertFrom-Json).cwd } catch { continue }
      if ($cwd) { return "Set-Location -LiteralPath '$($cwd -replace "'", "''")'; claude --resume $id" }
    }
  }
  return "claude --resume $id"
}

function Get-FirstUserText($path) {
  foreach ($l in (Get-Content $path -Encoding UTF8)) {
    try { $o = $l | ConvertFrom-Json } catch { continue }
    if ($o.type -eq 'user' -and $o.message.role -eq 'user') {
      $txt = Get-UserText $o
      if ($txt.Length -gt 1 -and $txt -notmatch $SkipPat) { return $txt }
    }
  }
  return "($GhostMark)"
}

# 会话「诞生方式」：SessionStart:clear / startup / resume / compact。只读头部，便宜。
function Get-StartReason($path) {
  foreach ($l in (Get-Content $path -Encoding UTF8 -TotalCount 25)) {
    if ($l -match 'SessionStart:(\w+)') { return $matches[1] }
  }
  return 'unknown'
}

function Resolve-Path-ByPrefix($id) {
  $hit = @($Dirs | ForEach-Object { Get-ChildItem (Join-Path $_ "*.jsonl") } | Where-Object { $_.BaseName -like "$id*" })
  $same = @($hit | Where-Object { $_.BaseName -eq $id })
  if ($same.Count -gt 0) { $hit = $same }
  if ($hit.Count -eq 1) { return $hit[0].FullName }
  if ($hit.Count -gt 1) { Write-Output "前缀 $id 匹配到多个，请补全:"; $hit | ForEach-Object { Write-Output "  $($_.FullName)" }; exit 1 }
  Write-Output "找不到 $id"; exit 1
}

# ── 导出模式：把整段对话转成 Markdown 存底 ──
if ($Export) {
  $path = Resolve-Path-ByPrefix $Export
  $sb = [System.Text.StringBuilder]::new()
  [void]$sb.AppendLine("# 对话存档 — $([System.IO.Path]::GetFileNameWithoutExtension($path))")
  [void]$sb.AppendLine("> 导出时间：$(Get-Date -Format 'yyyy-MM-dd HH:mm')  来源：$path`n")
  foreach ($l in (Get-Content $path -Encoding UTF8)) {
    try { $o = $l | ConvertFrom-Json } catch { continue }
    if ($o.type -eq 'user' -and $o.message.role -eq 'user') {
      $txt = Get-UserText $o
      if ($txt.Length -gt 1 -and $txt -notmatch $SkipPat) { [void]$sb.AppendLine("`n## 🧑 用户`n`n$txt") }
    } elseif ($o.type -eq 'assistant' -and $o.message.role -eq 'assistant') {
      $txt = (Get-MsgText $o.message.content).Trim()
      if ($txt.Length -gt 0) { [void]$sb.AppendLine("`n## 🤖 助手`n`n$txt") }
    }
  }
  if (-not $OutFile) { $OutFile = Join-Path (Split-Path $path) "EXPORT-$([System.IO.Path]::GetFileNameWithoutExtension($path)).md" }
  $sb.ToString() | Out-File -FilePath $OutFile -Encoding utf8
  Write-Output "已导出 → $OutFile"
  exit 0
}

# ── 列表模式：最近会话总览（含「误关」高亮）──
$files = @($Dirs | ForEach-Object { Get-ChildItem (Join-Path $_ "*.jsonl") } | Sort-Object LastWriteTime -Descending)

# 先为全部文件求 startReason（用于判断下一个会话是否由 /clear 诞生；与筛选无关，须用全表）
$start = @{}
foreach ($f in $files) { $start[$f.FullName] = Get-StartReason $f.FullName }
# 每段对话在「同一个项目夹里」的下一段：别的夹的 /clear 不算数
$next = @{}; $seen = @{}
foreach ($f in $files) { $next[$f.FullName] = $seen[$f.DirectoryName]; $seen[$f.DirectoryName] = $f.FullName }

$cutoff = if ($Days -gt 0) { (Get-Date).AddDays(-$Days) } else { [datetime]::MinValue }
$rows = @(); $lost = @(); $ghostHidden = 0; $shown = 0
for ($i = 0; $i -lt $files.Count; $i++) {
  $f = $files[$i]
  if ($Days -gt 0 -and $f.LastWriteTime -lt $cutoff) { break }
  if ($Days -le 0 -and $shown -ge $Count -and -not $Search) { break }
  $topic = Get-FirstUserText $f.FullName
  if ($Search -and $topic -notmatch [regex]::Escape($Search)) { continue }

  $isGhost = $topic -match $GhostMark
  # 被 /clear 正常收尾 = 同夹里紧邻的更新会话由 :clear 诞生
  $closedByClear = $next[$f.FullName] -and ($start[$next[$f.FullName]] -eq 'clear')

  if ($i -eq 0)            { $state = '🟢当前'; $color = 'Green' }
  elseif ($isGhost)        { $state = '· 空白'; $color = 'DarkGray' }
  elseif ($closedByClear)  { $state = '  正常'; $color = 'Gray' }
  else                     { $state = '⚠️误关'; $color = 'Yellow' }

  $isLost = ($state -eq '⚠️误关')
  if ($OnlyLost -and -not $isLost) { continue }
  if ($isGhost -and -not $All -and -not $OnlyLost) { $ghostHidden++; continue }

  $shown++
  $topicShort = if ($topic.Length -gt 44) { $topic.Substring(0,44)+'…' } else { $topic }
  $se = Get-SeState $f
  $cmd = Get-ResumeCmd $f.FullName $f.BaseName
  $rows += [PSCustomObject]@{
    N = $shown; State = $state; Color = $color; Se = $se
    时间 = $f.LastWriteTime.ToString('MM-dd HH:mm'); KB = [math]::Round($f.Length/1KB,0)
    话题 = $topicShort; Cmd = $cmd
  }
  if ($isLost) { $lost += [PSCustomObject]@{ N=$shown; Cmd=$cmd; T=$topicShort; Se=$se; Time=$f.LastWriteTime.ToString('MM-dd HH:mm') } }
}

# ── 误关候选：置顶高亮（最可能是你要找的那段）──
if ($lost.Count -gt 0) {
  Write-Host ""
  Write-Host "⚠️  误关候选（未用 /clear 收尾，最可能是你要找的）" -ForegroundColor Yellow
  foreach ($x in $lost) {
    Write-Host ("  [{0}] {1}  s02:{2}  {3}" -f $x.N, $x.Time, $x.Se.Trim(), $x.T) -ForegroundColor Yellow
    Write-Host ("       {0}" -f $x.Cmd) -ForegroundColor DarkYellow
  }
  Write-Host "  s02 栏：跑完=已落盘／中断=/s02 起了头没产物(断电特征，优先捞)／无=没跑过 /s02" -ForegroundColor DarkGray
} elseif ($OnlyLost) {
  Write-Host "（范围内没有误关候选——都被 /clear 正常收尾了）" -ForegroundColor Green
}

# ── 完整列表 ──
if (-not $OnlyLost) {
  Write-Host ""
  Write-Host ("{0,-7}{1,-3}{2,-12}{3,6}  {4,-7}{5}" -f '状态','#','时间','KB','s02','话题')
  Write-Host ("{0,-7}{1,-3}{2,-12}{3,6}  {4,-7}{5}" -f '------','--','----------','-----','-----','----')
  foreach ($r in $rows) {
    $line = "{0,-7}{1,-3}{2,-12}{3,6}  {4,-7}{5}" -f $r.State, $r.N, $r.时间, $r.KB, $r.Se, $r.话题
    if ($r.Color -eq 'Gray') { Write-Host $line } else { Write-Host $line -ForegroundColor $r.Color }
  }
  Write-Host "s02 栏：跑完=已落盘／⚠️中断=/s02 起了头没产物(断电特征)／无=没跑过 /s02。「误关」只判 /clear，与 s02 无关。" -ForegroundColor DarkGray

  Write-Host ""
  Write-Host "续聊命令（复制整行到终端）："
  foreach ($r in $rows) {
    $tag = if ($r.State -eq '⚠️误关') { ' ⚠️' } else { '' }
    Write-Host ("  [{0}] {1}{2}" -f $r.N, $r.Cmd, $tag)
  }

  if ($ghostHidden -gt 0) {
    Write-Host ""
    Write-Host ("（已隐藏 {0} 个 /clear 新建的空白会话；加 -All 显示）" -f $ghostHidden) -ForegroundColor DarkGray
  }
  Write-Host ""
  Write-Host "只看误关： powershell -File `"$PSCommandPath`" -OnlyLost"
  Write-Host "导出存底： powershell -File `"$PSCommandPath`" -Export <ID前8位>"
}
