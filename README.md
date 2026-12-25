# 元点·AI智能体框架

Claude Code 的通用核心。框架以它的六条大前提「元点」命名：一元复始、不黑、不谄、不逾矩、不拔苗、不断更，见 `docs/元点/`。

给「同一件事会跨好几个对话、几天甚至几周」的人用：Claude 每轮回答后自动记下断点，下次开新对话时自动把「桌面」（各条工作线的灯号与断点）读进来，接着做。

**Windows 优先**：S05、S08、S04 里的 .ps1 脚本只在 Windows PowerShell 上测过；S12 的「一键填入」只有 Windows 的写法；`line.py` 等 Python 部分在 macOS／Linux 上只有自动测试（结果看仓库的 Actions 页），没有人在那两种系统上日常用过。

## 里面有什么（下列部件都在 `core/` 里）

| 编号 | 部件 | 作用 |
|---|---|---|
| H01、H02 | `hooks/line.py` + `hooks/load-active.py` | 线档系统本体：开场注入桌面；每轮结束自动记断点、按关键词认线 |
| H07 | `hooks/error_auto.py` | 自动记报错，每周请助手判断一次，把会再犯的坑写进 `ops/TRAPS.md`：见下面「每周报错判断」 |
| S01、S02 | `skills/s01` `s02` | 认领一条线／整理线档（都是可选的，断点自动记） |
| S03 | `skills/s03` | 把你的纠正即时存成记忆规则 |
| S04 | `skills/s04` | 每周一次体检：线档、报错日志、备份仓状态 |
| S05 | `skills/s05` | 误关窗口／断电后找回对话 |
| S06 | `skills/s06` | 装别人的 skill／工具之前先做外连与破坏性扫描 |
| S07 | `skills/s07` | 判断一篇文章／论文跟你的工作有没有关系 |
| S08 | `skills/s08` | 成品一次交两版：可编辑版＋固定 PDF 版 |
| S09、T01 | `skills/s09` + `tools/rename.py` + `names.json` | **第一次用先跑它**：由你给助手和每个工具起名字，一键改完所有引用，随时可再改、可改回 |
| S10 | `skills/s10` | 测试反馈 `/fk`：随手记问题，只存在你自己的电脑，自动去除学生个资，送不送由你决定 |
| S11 | `skills/s11` | Google Drive：整理乱掉的文件夹；把本机文件夹传上云端、核对过才删本地（要先连上 Drive 连接器） |
| S12 | `skills/s12` | 对谈：先用语音把想法聊清楚、还不动手。备好底稿，填进 Claude 桌面版的新对话，谈完收回原文、记进工作线（「一键填入」只在 Windows＋Claude 桌面版用过） |
| O01–O04 | `ops/` | 派工、验收、判断准则、Windows 常见坑（O04 另有一份附录） |
| O05–O07 | `ops/` | 给助手的信（这套制度会怎么退化）、制度维护协议、三种系统性毛病的修法 |
| H03–H06、T02 | `hooks/` + `tools/statusline.py` | **可选部件，默认不开**：见下面「可选部件」 |
| A01 | `agents/verifier.md` | 独立验收员（产出者不自己验收） |
| — | `memory-template/` | 起始的 `memory/`：一条示例线＋`error-log.md` 模板 |
| — | `CLAUDE.snippet.md` | 贴进你的 `CLAUDE.md`：告诉助手 `ops/` 何时读、两条铁律、它上面还有哪些改不了的层（元观点）、元点六条、skill 触发词（**没有它 ops/ 不会被读到**） |
| — | `settings.snippet.json` | 要合并进 `settings.json` 的 hooks 接线 |
| — | `settings.optional.json` | 可选部件的接线，要哪一样才抄哪一段 |
| — | `../docs/`（在 `core/` 外面） | **新手路径**：地图、急救卡、加装清单、起手建资料库、元点六篇，以及 8 个「照着走一遍」的样版 |

## 安装（约 5 分钟）

**先下载**：打开 <https://github.com/lee666eel-commits/YD_AIAgent.Framework>，按绿色的 **Code** 按钮 → **Download ZIP**，把下载的 ZIP 解压缩（Windows：在文件上按右键 →「全部解压缩」）。会用 git 的，也可以 `git clone https://github.com/lee666eel-commits/YD_AIAgent.Framework.git`。

- 第 1–4 步要用的文件夹和文件，都在解压出来的 `core/` 里。
- 第 5 步的自检，要在解压出来的那一层跑（打开就看得到 `core`、`docs`、`scan` 的那一层）。Windows 的开法：打开那个文件夹，在上方的地址栏打 `powershell`，按 Enter，跳出来的窗口就在那一层。
- 电脑里要先有 Claude Code 和 Python 3；Windows 还要 Git for Windows，没有它 hook 不会跑。
- **Windows 先确认 Python 是真的**：在 PowerShell 打 `python --version`，要看到版本号。如果跳出微软商店，或显示 `Python was not found`，那是 Windows 自带的占位程序，hook 会整个失效。先到 python.org 装 Python（勾选 Add to PATH）；装了还这样，就打开 Windows 设置，搜「应用执行别名」，把 `python.exe` 和 `python3.exe` 两个开关关掉，再重开 Claude Code。

1. 把 `hooks/` `skills/` `ops/` `agents/` `tools/` 与 `names.json` 复制进 `~/.claude/`（Windows：`C:\Users\<你>\.claude\`），已有同名的先备份。
2. 把 `memory-template/` 复制成 `~/.claude/memory/`（已有 `memory/` 就只拷 `lines/` 与 `error-log.md`）。
3. 把 `settings.snippet.json` 里的 `hooks` 合并进 `~/.claude/settings.json`（只合并 `hooks`，别覆盖你原有的）。hook 命令会自动探测 `python3`／`python`，不必改。
4. 把 `CLAUDE.snippet.md` 的内容贴进 `~/.claude/CLAUDE.md`。
5. 跑 `python scan/install_test.py`：它会在临时目录里把整套装一遍并实测各入口，看到 `ALL OK` 才算装得动。
   再跑一次 `python "$HOME/.claude/tools/rename.py" --apply`：让 S10 的出厂预设名 `fk` 生效（之后输入 `/fk` 就是反馈）。
6. 把 `memory/lines/示例线.md` 改名成你自己的第一条工作线（`aliases` 填你会在对话里提到的关键词）。
7. 新开一个对话，输入 `/s09`：给助手起名字，给每个工具起你自己的名字。

**升级旧版**（`memory/` 全程不用动）：

1. 备份整个 `~/.claude/`。
2. 把旧的框架技能移出 `~/.claude/skills/`：`names.json` 里每一项现在的名字，就是要移走的那个夹（装过一次的，S10 那个夹叫 `fk`）。你自己另外装的技能不要动。再把 `~/.claude/.names-applied.json` 移走。漏了这一步，旧名和新编号会各有一份。
3. 照上面第 1 步复制新版。再从刚才的备份里，把旧 `names.json` 里你起的名字抄进新的那份；你自己在 `ops/TRAPS.md` 补过的坑（包括「每周报错判断补进来的」那一节）也从备份抄过来。
4. **先**用新的 `CLAUDE.snippet.md` 换掉 `CLAUDE.md` 里旧的那一段，**再**跑 `python "$HOME/.claude/tools/rename.py" --apply`。顺序反了，`CLAUDE.md` 里会留着编号而不是你起的名字。

**你的系统不同，上面几步的写法也不同：**

| | Windows | macOS／Linux |
|---|---|---|
| 命令行 | PowerShell | 终端（Terminal） |
| 家目录里的 `.claude` | `C:\Users\<你>\.claude\` | `~/.claude/` |
| Python 命令 | `python`（装 Python 时勾选 Add to PATH）；不行就试 `py` | `python3`（macOS 默认没有 `python`） |
| 第 5 步自检 | `python scan/install_test.py` | `python3 scan/install_test.py` |
| 会用到 PowerShell 的部件 | 都可用 | S04、S05、S08 里的 `.ps1` 脚本**未在 macOS／Linux 上测过**，装 PowerShell 7（`pwsh`）也不保证；线档系统本体（H01、H02）与其余技能不依赖它（例外：S11 的「出库」、S12 的「一键填入」，只有 Windows 的写法） |

每次更新，GitHub 都会自动在 Windows、macOS、Linux 三种系统的干净环境上跑一次 `install_test.py`，结果看仓库的 Actions 页。**没有测过**的是：你本人在 macOS／Linux 上日常使用那几个 `.ps1` 部件。

**项目目录名**：Claude Code 按你启动 `claude` 时所在的目录给对话分夹。S04 默认扫全部的夹，想限定就设环境变量 `CTB_PROJ_DIR`（多个用 `;` 隔开，macOS／Linux 用 `:`）；S05 默认只找「home 目录」那一夹，加 `-AllProjects` 就扫全部。

**刚开始？先读 `docs/00-从这里开始.md`。**

**网页版**：<https://lee666eel-commits.github.io/YD_AIAgent.Framework/>，手机也能看。同一份网页也在 `web/dist/`（用浏览器打开 `index.html`，离线可看）。正文只有一份——`README.md` 与 `docs/*.md`；改了文档，重新生成即可：`pip install markdown`，再 `python web/build.py --check`（同时检查站内链接）。

## 可选部件（默认不开）

复制 `hooks/`、`tools/` 之后，这几样已经在你电脑里，但没有接线，不会跑。想要哪一样，就把 `settings.optional.json` 里对应的那一段，**加进** `~/.claude/settings.json` 同名的清单里（`Stop` 已经有一项，是在后面再加一项，不要盖掉）；`statusLine` 是最外层的键，跟 `hooks` 并排。

| 编号 | 接在哪 | 它做什么 | 开之前要知道 |
|---|---|---|---|
| H03 | `PreToolUse` | 助手往记忆档写「已完成」时，提醒它先拿出证据 | 只提醒，不拦截；经 `line.py` 写的线档它看不到 |
| H04 | `Stop` | 每轮把助手说的话存成一份可读的日志，放 `~/.claude/session-logs/` | 存的是明文，不会自动清理；别把那个夹放进会公开的仓库 |
| H05 | `UserPromptSubmit` | 你说「我先走了」「晚点回来」，助手做完手上的事就自动整理线档 | 靠关键词，会漏；删除、对外、花钱的事仍然等你回来 |
| H06 | `Stop` | 自动清掉干净、而且内容已经并入 `main` 的 git worktree；开头说明列出的情况一律保留 | **会删目录和对应的 `worktree-*` 分支，不逐次问。**不会合并，也不会推送。要另外写 `~/.claude/worktree-tidy.json` 点名哪个仓才会动；先读 `hooks/worktree-tidy.py` 开头 |
| T02 | `statusLine` | 状态行：模型、用量百分比、花钱速度、上下文大小 | 用量百分比只有订阅方案才有 |

## 每周报错判断（H07，默认打开，第一次会先问你）

- **自动记录**：每轮结束，hook 把工具报错的**种类**（工具名、错误类别、找不到的命令名或模块名、几十句固定说法）记进 `memory/error-auto.md`，不花 token。不抄原文，因为失败的输出里常夹着文件或聊天内容；认不出种类的只记次数。你按拒绝的、权限拦截的不记。判断时助手看不懂的，会从你电脑里的对话记录调出最多 5 条原文来看。
- **每周判断**：每周用量重置后，你第一次开新对话时，助手做完你交代的事，再看一遍这周的清单：会再犯的坑写进 `ops/TRAPS.md`，要你动手的写进 `error-log.md`，其余归档不删。读不到重置时间（没接状态行 T02）就每满 7 天一次。
- **第一次不会直接跑**：助手先说明它做什么、大约花多少 token，由你选开、不开、或先看清单。没回答就不跑，下周再问一次。
- **花多少**：作者用试作版实测一次（一周 54 段对话、40 种报错，用 Opus 5.6）：新读入约 3 万、输出约 6 千 token，另有每一步重读对话的缓存，按标价约 1 美元。你的数字会随报错多少、对话长短和模型而变。
- **随时开关**：跟助手说「关掉／打开每周报错判断」，或自己跑 `python "$HOME/.claude/hooks/error_auto.py" off`（或 `on`）。关了仍会记录；看现况用 `status`。
- **抓不到的**：没有报错却做错的事；AI 也可能判错，所以归档都留着。

## 编号与命名

每个部件都有一个出厂**编号**（技能 S、钩子 H、制度文件 O、代理 A、工具 T），写在各自文件的开头。出厂时每个技能的名字就是它的编号（输入 `/s01` 即可使用）。

- **命名由你定**：每次使用一个还没起名的技能前，助手会问一句要不要起名。不起就继续用编号，下次再问一次。我相信你们会起，起了就不再问。
- **编号永远有效**：就算你把它们都改成了自己的名字，**出错时请告诉作者编号**（如「S04 报错了」）。他靠编号对上手里的原版架构，不必猜你的名字指哪一个。要找作者，请在本仓库的 Issues 留言。
- 想看编号对应什么：上面的表；想改名：`/s09`。

## 它怎么运作（一句话版）

每条工作线＝`memory/lines/` 下一个 .md 档。你照常聊天；每轮结束 hook 把「你说了什么／助手最后说了什么」记进最贴近的那条线的「未整理」区；下次开场 hook 把所有线的断点拼成桌面注入。你不用喊任何命令。

## 网络与权限

- 框架的程序不联网、不回传任何东西；每周报错判断打开后，那份清单会像平常聊天一样送给 Claude。所有记录都在你自己电脑的 `~/.claude/` 里。
- 会碰网络的只有你主动触发的：S06（`git clone` 你给的链接）、S07（读你给的网页）、S11（经你连上的 Drive 连接器）、S12（把底稿填进 Claude 桌面版的对话框，你按了送出就会成为 Claude 的对话）、S04（若你配了备份仓，扫完密钥后会 `git push` 到**你自己的**私有备份仓；不想自动推就删掉 `skills/s04/SKILL.md` Step 4 的推送一条）。
- 删除、覆盖已有内容、对外发布、花钱：助手一律要先问你（两条铁律在 `CLAUDE.snippet.md` 与开场注入里）。唯一的例外是可选部件 H06：你在配置里点名了哪个仓，它就在那个仓里自动清理，不逐次问。

`scan/install_test.py` 随包附上，供你自己验证安装。

本框架由个人制作，与 Anthropic 没有隶属关系，也不是官方产品。

## 授权

- **内容**（文档、技能说明 `SKILL.md`、制度档 `ops/`、记忆模板、网页说明）：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)——可自由使用、改编、商用，须署名「林子策 Lim Zi Chung」、附授权链接，改过要注明。全文见 `LICENSE`。
- **程序代码**（`.py`、`.ps1`、`.sh`、`.json` 等）：MIT，见 `LICENSE-CODE`。
