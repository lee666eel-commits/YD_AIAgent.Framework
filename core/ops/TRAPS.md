# TRAPS — 环境陷阱速查表（Windows + Claude Code）

> 编号 O04（出厂编号；出了错请告诉作者这个编号）。

> 用法：**任何工具第一次报错，重试前先 Grep 关键词，两份一起搜：本档，和 `ops/TRAPS-附录.md`**（浏览器、文件格式、外部服务）。命中→照绕法走；没命中→自行诊断，修好后在对应分类 append 一条（格式：现象→原因→绕法，三行以内）。
> 本档上限 100 行左右，超了就合并同类项，或把少见的移去附录。已确认修复的坑才进表，猜测不进表。
> 本档是起始版，只收通用的 Windows／Claude Code 坑；你自己的坑随使用 append。

## Edit / Write 文件状态

- **Edit/Write 报 `File has not been read yet`** → SessionStart hook 注入、PowerShell 读过、改名前的 Read 都**不算** Read 工具读取 → 编辑前先 `Read`（limit:5 即够）。`ACTIVE.md`／`MEMORY.md` 几乎每 session 必踩一次，把「先 Read 再写」当固定前置动作。
- **Edit 报 `File has been modified since read`** → 本 session 中途用 PowerShell 写过该文件，或并行窗口改过 → 重新 Read 再 Edit；同一文件混用 PowerShell 写入与 Edit 时，PowerShell 写完必须重 Read。
- **Edit 报 `String to replace not found`** → old_string 凭记忆或凭显示拼串：全角／半角标点不一致、Grep 输出转义、frontmatter 被注入额外字段、注入快照旧于磁盘 → 先 Grep 定位行号，再 Read 取原文**精确复制**；超长块拆成多个小 Edit。
- **文件里大量重复分隔符（`---`）致 Edit 匹配多处** → 改 PowerShell `Add-Content` 追加，或 Write 整篇覆写。
- **Edit／Write 在 Windows 上是「写新文件换路径」，会切断硬链接** → 若你把同一个 skill 目录硬链到两处，改一次断一次且无提示 → 改完用 `fsutil hardlink list <档>` 查，只回一条＝已断，要重建。能不用硬链就别用（用复制＋一份权威源）。
- **用 Edit 往没有 frontmatter 的文件开头插 `---` 块，偶尔会多出一个开头空行** → frontmatter 因不在绝对第一行而失效，肉眼看不出 → 批量插完跑一遍：`(Get-Content -LiteralPath $f -TotalCount 1) -eq '---'`；单个文件就 Read 前 3 行确认。

## Shell / 路径

- **Bash 工具 + 中文路径报 `No such file or directory`**（报错里中文变八进制转义）→ Git Bash 对命令行中文参数编码不稳 → 文件操作用 PowerShell 工具。
- **Glob 工具对含中文的路径静默回 `No files found`** → 工具侧问题 → 中文路径下找档用 Grep 工具或 `Get-ChildItem`；**别把 Glob 空结果当「档案不存在」**。
- **Glob／Grep 裸 `**/xxx` 模式从主目录起扫会超时**（文件数十万级）→ 一律带 scoped 绝对路径前缀；已知目录直接 `Get-ChildItem -LiteralPath` 列。
- **列目录前不加限制** → 数百档的夹整夹列出会被 harness 转存 → 一律带 `-Filter` 或 `Select-Object -First N`。
- **路径含 `[ ]`** → PowerShell 当通配符（Move-Item／Test-Path／Join-Path 全中招）→ 一律 `-LiteralPath`，`Export-Csv`、`Add-Content` 也一样。
- **Bash 工具跑原生 exe，开头是 `/` 的参数被 MSYS 转成 Windows 路径** → 报 `Too many arguments` → 走 PowerShell 工具，或参数写 `//e:true`，或前缀 `MSYS_NO_PATHCONV=1`。传给 python 的 `/xxx` 参数同样会被改写成 `C:/Program Files/Git/xxx`，还会静默写进产物 → 交付前搜一遍 `Program Files`。
- **Bash 的 `/tmp` 与 node／python 的路径解析不一致** → 临时脚本别写 `/tmp`，落当前工作目录或 scratchpad 绝对路径。
- **PowerShell 5.1 语法缺口**：无 `&&`／`||`（用 `A; if ($?) { B }`）、无三元／`??`、无 `-MaxDepth`（用 `-Depth`）、无 `tail`／`Head`（用 `Select-Object -First/-Last`）。
- **PS 5.1 里对原生 exe 重定向 stderr（`2>&1`）** → 每行 stderr 被包成 ErrorRecord，exit 0 也报 `$?=false`；`git push` 成功时也往 stderr 印 `To https://...` → 判成败只看 exit code，别看有没有 stderr。脚本里设了 `$ErrorActionPreference='Stop'` 时，第一行 stderr 就会让脚本中止 → 要留完整 stderr，让 cmd 做重定向：`cmd /c "<命令> > `"$f`" 2>&1"`，再看 `$LASTEXITCODE`。
- **`.ps1` 含中文 + 无 BOM** → PS 5.1 按系统码页解析，悄悄吃掉脚本行（变量空、行不执行、不报错）→ Write 工具与 Bash heredoc 存的 .ps1 恒为无 BOM：要么注释／字面量纯 ASCII，要么用 PS 自己 `Out-File -Encoding utf8` 生成（PS 5.1 会带 BOM）。**征状是「零工作量却回成功」**（checked=0 之类）→ 一律当失败处理。
- **`Out-File`／`Set-Content` 默认 UTF-16 LE（或系统码页）** → 其他工具读出乱码，`.env` 带 BOM 会读不到第一个 KEY → 加 `-Encoding utf8`；要无 BOM 用 `[System.Text.UTF8Encoding]::new($false)`。
- **PS 双引号 here-string 吃反引号**：`@"..."@` 里反引号是转义字符，写 markdown code span 会被吃掉。写含反引号／`$` 的文本一律用 `@'...'@`。
- **Python print 中文炸 `UnicodeEncodeError (cp1252)`** → 控制台码页 → 脚本顶部 `sys.stdout.reconfigure(encoding='utf-8')` 或前缀 `PYTHONUTF8=1`；文件通常**已保存成功**，只是 print 崩——先确认产物再重跑。
- **`python -c` 内嵌中文必炸；PS here-string 不会当单一参数交给 python；Bash 单引号里的 `\` 与 Python 字符串两层叠加出错** → **给 python 的多行代码一律写成 .py 再 `python -u <file>`，禁走 `-c`**；含 Windows 路径的字符串加 `r` 前缀。
- **用 Bash 双引号包含反引号的文本，反引号会被当成命令替换执行** → 凡内容含反引号或反斜线，一律先 Write 成文件再跑。
- **sed 处理含反斜线的 Windows 路径** → `unterminated 's' command` → 路径处理改用 Python。更糟的是不报错：替换串里的 `\U`、`\L`、`\n` 会被 GNU sed 当成大小写转换或换行，中文被静默搅烂。
- **背景任务只跑出一行就停** → 指令接了 `| head -N`，第 N+1 行输出时破管打断进程 → 背景任务一律不接 `head`。
- **robocopy 退出码是位掩码：<8 均为成功变体**（0=无需复制，1=复制成功，2=有多余文件…），≥8 才是真失败 → harness 标 failed 时先看退出码是否 <8，再读目标夹实际文件数核实。别把 robocopy 和 `Remove-Item`／`Compress-Archive` 串在同一行，`/E` 会被安全检查误当成路径，拆成独立调用。
- **删空的目录 `os.rmdir` 报 `WinError 5`，即使夹是空的** → 夹带着 READONLY 属性（从外接硬盘拷回来的常见）→ 先 `os.chmod(d, stat.S_IWRITE | stat.S_IREAD)` 再删。
- **空变量吞路径：`A && T=...; rm "$T"/*`** → A 失败时 T 没赋值，`;` 后照跑成 `rm /*` → 删除一律写 `"${T:?}"/*`，赋值别挂在 `&&` 链里，删前 `[ -d "$T" ] || exit 1`。
- **搬家／删目录前先扫目录联接**：`Get-ChildItem -Recurse -Force -Attributes ReparsePoint`。robocopy 复制不了联接（退出码含 8，联接位置变空夹）；PS 5.1 `Remove-Item -Recurse` 可能顺着联接删到目标目录 → 先 `[IO.Directory]::Delete(<联接>, $false)` 只拆链接，再删其余。
- **inquirer 类交互 CLI（箭头选单）一渲染即抛错** → PowerShell 工具与 `!` 输入框都**不提供真 TTY** → 找该 CLI 的非交互旗标，或请用户开真 Terminal 自己跑；别重试、别硬灌 stdin。
- **git ls-files／ls-tree 输出的中文路径默认带双引号+八进制转义** → 用正则匹配会漏判 → 先 `git -c core.quotepath=off`。
- **Bash 工具的 heredoc 会把 `\\` 压成 `\`**（即使是 `<<'EOF'`）→ 写含反斜线的 Python／JSON／ASS 字幕脚本必坏，而且坏得不均匀（`\f` 变成换页符，静默出错）→ 凡含反斜线的文件内容一律用 **Write 工具**写；非写进 heredoc 不可时用 `chr(92)` 或 raw string。
- **Windows 上 python 读 stdin／写 stdout 默认走 cp1252** → hook 脚本读到的 JSON 里中文变乱码 → 脚本开头 `sys.stdin.reconfigure(encoding='utf-8', errors='replace')` 与 `sys.stdout.reconfigure(encoding='utf-8')`。
- **PowerShell 函数里用 `Write-Output` 打进度，会混进 `return` 的值** → 外部变量变成「字符串＋对象」的数组，下游报 MethodNotFound → 函数里的进度／调试一律 `Write-Host`。
- **容量盘点用 `Get-ChildItem -Recurse` 逐目录加总会重复计 junction**（用户目录下的 `Local Settings`、`Application Data` 常各算一遍，报出翻倍的假数字）→ 用 `robocopy <路径> NULL /L /S /XJ /BYTES /NFL /NDL /NJH /R:0 /W:0` 看 `Bytes:` 行；逐夹加总必须等于根总数，对不上就是有一边看错了。
- **背景任务：`TaskStop` 只杀被登记的进程，bash 里起的孙进程会活下来，造成双跑** → 判法用 `Get-CimInstance Win32_Process` 数同名进程，别信停止回报；长批量任务开跑前先数同名进程，非零就拒启；改正在运行的 `.sh` 要换新文件名，别原地覆写（bash 按字节偏移续读，新旧内容会拼在一起）；用 `Stop-Process` 按命令行匹配会把自己也杀掉（匹配串拆成两半再拼）。
- **PowerShell 变量名不分大小写：`foreach($l in …)` 会覆盖外层的 `$L`** → 全档内容被冲成一行，写回去就毁了 → 循环变量起不同的名；覆写前先备份，写回前检查行数。
- **PowerShell 5.1 不展开传给外部程序的 `~`** → `python ~/.claude/x.py` 被当成当前目录下的 `~` 夹 → 在 PowerShell 里写 `$HOME\.claude\…`；`~/` 只在 Bash 里可靠。
- **`New-Item` 没有 `-LiteralPath`** → 方括号路径建目录用 `[IO.Directory]::CreateDirectory($p)`。
- **`-ErrorAction SilentlyContinue` 仍让工具报 Exit code 1** → 它只压掉输出 → 看内容判成败；要真吞掉，用 `try { … -ErrorAction Stop } catch {}`。
- **在 Bash 里跑 `Get-Content` 这类 cmdlet** → exit 127 → PowerShell 语法一律走 PowerShell 工具。
- **要提权的命令报 exit 5 Access denied** → 不硬绕 → `Start-Process <exe> -ArgumentList … -Verb RunAs -Wait` 弹出系统确认，用户点一下；跑完要复验。
- **Python 原始字串以反斜线结尾（`r'<夹>\'`）** → `SyntaxError: unterminated string literal` → 目录末尾不放反斜线，用 `os.path.join`。
- **`os.walk(topdown=False)` 删空夹只删得掉最底层** → 上层的 `dirs` 清单在遍历开始时就定了 → 反复扫，直到某一轮删掉 0 个。
- **后台脚本起子进程，桌面一直弹出终端窗口** → 没有控制台的父进程起 git、cmd、powershell，每个各弹一个 → Windows 上 `subprocess.run(…, creationflags=subprocess.CREATE_NO_WINDOW)`。
- **`python -I` 报 `ModuleNotFoundError`，不加 `-I` 却正常** → `-I` 关掉了用户目录里的套件 → 先分清是没装，还是被 `-I` 挡住。

## Hook / 权限拦截

- **`rm -rf`／`robocopy /MIR` 清预存文件被 auto 分类器拦** → 泛化授权（"同步一下"）不覆盖具体删除对象 → 先 `robocopy /L` dry-run 看会删什么；确需删除预存内容→AskUserQuestion 点名该路径让用户确认。
- **分类器误拦（其判断与已核实事实不符）** → 不硬绕：禁 `-k`、`-Force`、`--no-verify`、`-ExecutionPolicy Bypass`、关 hook → AskUserQuestion 点名对象说明理由，或请用户 `!` 前缀自跑该命令。用浏览器自动化批量删除线上内容也会被挡，同样交用户自己点。
- **改 `settings.json`／`hooks/` 被判 Self-Modification 拦下** → 不绕；备好改动与一行 `!` 指令，由用户本人执行。
- **新建 `agents/*.md` 后立即派发报 `Agent type 'X' not found`** → agent 注册表不随文件落盘即时刷新 → 等下一轮／新 session 再派；急用时按 TEMPLATES.md 模板 5 手组 prompt 走 general-purpose。
- **PostToolUse hook 取工具输入走 stdin，不是环境变量** → 读环境变量会静默零触发。
- **SessionStart hook 注入的上下文有字符上限**（实测约 1 万字符触发）→ 超了不报错，只注入约 2KB 预览，后面的内容静默丢失 → 注入的桌面保持在 6000 字符内（`line.py` 的 `DESK_CAP` 就是为此）；量法：直接跑 hook 脚本，对输出的 `additionalContext` 数字符（不是字节）。
- **Auto Mode 分类器看得到：你的消息、工具调用、CLAUDE.md；看不到工具的执行结果** → 「清理一下」「改一下」这类笼统授权不能覆盖「删除预先存在的文件」；要让它放行，用户消息里须点名具体路径与动作。

## Git / GitHub / worktree

- **GitHub 单文件 100MB 硬限** → 大视频不进仓库，传视频平台后 iframe 嵌入。
- **gh 登入 ≠ git 可推**：裸 `git push` 走的是旧缓存凭证，403 时先怀疑身份不符 → `gh auth setup-git`。
- **交互式登入（`gh auth login`、`gcloud auth login`）在 harness 内跑不完** → 请用户 `!` 前缀自跑；`gh auth login --with-token` 用 classic token 时要带 `repo`、`workflow`、`read:org` 三个 scope。
- **push 时出 `failed to delete .git/worktrees/…: Permission denied`** → git 顺手清旧 worktree 登记被 Windows 占用挡住，不影响提交与推送，忽略。
- **Windows 上 `git worktree remove` 报 Permission denied，目录与 `.git/worktrees/<名>` 残留** → 里面有只读档 → 先确认分支已并入 main、路径确实在 `.claude/worktrees/` 下、里面没有要留的档，再去掉只读属性删除，最后 `git worktree prune`。H06 不处理这种残留，要人看过再删。
- **`~/.claude` 自己是 git 仓、对话又开在它的 worktree 里：改了设定却「没用」** → worktree 是另一份独立的副本，hook 只读正本 → 离开 worktree 改正本，或等分支并回去。
- **后台任务改档报 `hasn't isolated its changes yet`** → 后台任务默认要先进 worktree 才能改 git 仓里的档 → 照提示先 `EnterWorktree`；确实要在原处改，由用户在 `settings.json` 设 `worktree.bgIsolation` 为 `none`。

## 桌面 / 文件

- **目标文件在 Office／WPS／PowerPoint 中开着** → PermissionError／EBUSY → 输出改新文件名递增版本（-v2／-v3）；操作 xlsx／pptx 前先想「用户是不是开着它」。
- **Read 工具读 PDF 直接失败**（无 `pdftoppm`）→ 走 PyMuPDF 渲染 PNG 再 Read。
- **`Measure-Object -Line` 不计空行**：数档案真实行数用 `(Get-Content <档> -Encoding UTF8).Count`。
- **`claude plugin uninstall` 只解除注册不删磁盘** → 卸载后要另外手动删目录。

## 已知限制（设计内拦截／不打算修／已有绕法）

- **`line.py desk` 写 `ACTIVE.md` 偶发 `PermissionError [WinError 5]`** → 并发 hook 或文件被占用；下一轮 hook 自动重生，无需处理。
- **Git Bash 没有 `jq`** → 解析 JSON 用 python。前台 `sleep` 被禁 → 用 Monitor 或 run_in_background。
- **heredoc 里的 Python 字串含 `\U`／`\u`**（如 Windows 路径）报 `unicodeescape` → 用 `r'''…'''` 原始字串。
- **`line.py put` 报「拒写」** → 看它写的原因：没有收到内容＝上游管道断了，先把内容写成 utf-8 档、确认非空再管道；中文变成问号＝PowerShell 5.1 没设 `$OutputEncoding`；指纹不符或找不到那一节＝别的窗口改过，重读合并后再 put；参数看不懂＝照它印的写法改。`_未认领`、`_等点名` 这类下划线档它不收（报 `no line`）→ 直接改文件。
