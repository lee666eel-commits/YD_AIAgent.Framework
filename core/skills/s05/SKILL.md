---
name: s05
description: 找回误关窗口、误删对话、断电丢失的 Claude Code 聊天记录。删除对话只是从列表移除，.jsonl 原始文件仍在硬盘，可续聊或导出存底。触发词：/s05、找回对话、捞回聊天、误关窗口、丢了聊天记录、聊天没了
---

# S05 · 找回丢失的对话

> **编号 S05**（出厂编号，永不改变）。
> **命名询问**：开始做事之前，先读 `~/.claude/names.json` 里编号 S05 的条目——它的 `name` 还等于编号本身，就是还没起名。没起名时先问用户一句：「这个工具现在叫 S05，要给它起个自己的名字吗？」用户给了名字 → 照 /s09 的做法只改这一个（改 `names.json`，跑 `rename.py` 预览，用户确认后 `--apply`）；用户说不改／先这样／没回应 → 保持编号，立刻继续做事，不拖延、不拒绝，这次不再提。下次使用时若仍未起名，再问一次。
> **编号的用途**：出了错、或要给作者反馈时，请说出编号（如 S05）。就算你起了别的名字，作者也靠编号对上他手上的原版架构。


## 触发条件
用户说「对话不见了」「误关了窗口」「断电丢了聊天」「捞回上一段」「找回 XX 那段对话」，或输入 `/s05` 时执行。

## 核心事实（先讲给用户，消除恐慌）
- Claude Code 的每段对话都实时存成 `.jsonl` 文件，路径：
  `~/.claude/projects/<项目目录名>/<uuid>.jsonl`（项目目录名＝启动时工作目录路径，把 `:` `\` `/` 等非字母数字字符换成 `-`）
- **删除对话 / 关窗 / 断电都不会删这个文件** —— 只是从界面的会话列表里移除。内容一字没丢。
- 所以「捞回」= 找到对应 `.jsonl` → 用 `claude --resume <uuid>` 续聊，或导出成 Markdown 存底。

## 误关高亮（脚本已内建，⚠️ 标记最可能要找的那段）
⛔ **⚠️误关＝「未经 /clear 收尾」，不等于断电／崩溃**：忘按 /clear 直接关窗、或根本不用 /clear 的人，多数会话都会被标 ⚠️误关。认目标靠 `s02` 栏＋话题＋时间；真中断须用户确认才定性，别替用户断言「你的习惯是 X」。
关键机制——
- **`/clear` 不会写进当前会话**，而是「新开」一个 `SessionStart:clear` 的子会话（`/clear` 命令记在新会话头部，不在被清空的旧会话尾部）。
- 所以「某会话是否被 /clear 正常收尾」**无法只看自己文件**，要看：**它时间上紧邻的下一个会话是否由 `:clear` 诞生**。
  - 下一个是 `:clear` 诞生 → 旧会话是用户主动 `/clear` 收尾的 → 状态 `正常`。
  - 下一个是 `:startup` 等（没有 /clear 子会话）→ 旧会话**未经 /clear 收尾** → `⚠️误关` 候选（关窗／断电）。
- 脚本据此打四种状态：`🟢当前`（最新）/ `⚠️误关`（高亮，黄）/ `正常` / `· 空白`（/clear 新建但没用过的空壳会话，默认隐藏）。
- 误关候选会**置顶单独列出**带 `claude --resume` 命令，方便一眼挑中。

---

## 执行步骤

### Step 1：列出最近会话，帮用户认出丢的那个
用 PowerShell 工具执行（脚本已处理 UTF-8 中文 + 提取每段话题）：
```
& "$HOME\.claude\skills\s05\sessions.ps1" -Count 15
```
输出：置顶的 `⚠️误关候选` 块 + 完整列表（含 `状态` 列）+ 可直接复制的 `claude --resume` 命令。
- 当前正在用的窗口排第 1，状态 `🟢当前`。
- **优先看置顶的 `⚠️误关候选`** —— 这些是未经 `/clear` 收尾的，最可能是用户要找的那段。
- `/clear` 新建的空壳会话默认隐藏（加 `-All` 显示）。

**⭐ `s02` 栏才是「工作有没有落盘」**
`状态` 栏只判有没有 `/clear` 收尾，**跟 /s02 无关** —— 干完活直接关窗的会话也会被标「误关」。
真正要看的是 `s02` 栏：

| 值 | 意思 | 怎么处理 |
|---|---|---|
| `跑完` | /s02 载入过，且 session 结束 ±30 分钟内有 `progress-*.md`／`memory/lines/` 落盘 | 无事 |
| `⚠️中断` | **/s02 起了头却没产物 —— 断电中断的特征** | **优先捞这些** |
| `无` | 没跑过 /s02 | 看内容值不值得捞；多半已被同日其他窗口的记录覆盖 |

判据踩过三个坑，改脚本前先读 `sessions.ps1` 里 `Get-SeState` 上方的注释：
① 禁用 `<command-name>/s02</command-name>` 正则（`/s02` 可以打在句子里，正则全数漏报）
② 「跑过」≠「跑完」，必须再验产物窗口
③ jsonl 里反斜线是 JSON 转义的，marker 要写**双反斜线**否则永远零命中

**已知误报**：讨论 /s02 本身的 session 会因为把 `skills\s02` 路径打印出来而被判成有载入。罕见，看话题即可分辨。

**只看误关候选**（最直观）：
```
& "$HOME\.claude\skills\s05\sessions.ps1" -OnlyLost
```
默认按 `-Count` 上限取最近 N 个误关候选；要扫更久用 `-Days N` 或调大 `-Count`。

**按时间窗框定（用户说「几天内丢的」时首选）**：`-Days N` 列出最近 N 天内全部会话，不受条数上限。
```
& "$HOME\.claude\skills\s05\sessions.ps1" -Days 5
```
> `-Days` 与 `-Count` 二选一：给了 `-Days` 就按天窗、忽略条数上限；都不给默认最近 15 条。

### Step 2（可选）：关键字定位
记不清时间、只记得聊过什么 → 搜话题（可叠加 `-Days`/`-Count` 限范围）：
```
& "$HOME\.claude\skills\s05\sessions.ps1" -Search "关键词" -Days 7
```

### Step 3：给出恢复方式（两选一）
1. **续聊原对话**（首选，上下文完整接回）。让用户在终端跑表里对应的：
   ```
   claude --resume <完整UUID>
   ```
2. **导出存底**（断电／不想续聊／要留档时）。导成 Markdown：
   ```
   & "$HOME\.claude\skills\s05\sessions.ps1" -Export <ID前8位>
   ```
   默认存到同目录 `EXPORT-<uuid>.md`；加 `-OutFile <路径>` 可指定。

### 失败 fallback（按症状查，自己处理不问用户）
| 症状 | 处理 |
|---|---|
| 报「无法加载/未经数字签名」 | 执行策略拦了脚本：请用户在自己的终端用 `!` 前缀运行 `powershell -ExecutionPolicy Bypass -File "$HOME\.claude\skills\s05\sessions.ps1" -Count 15`（这是用户自己的脚本、由用户执行，你不要自己加 Bypass 绕行） |
| 解析报错／中文乱码 | 脚本被存成无 BOM，见下方「关键技术坑」；先用 fallback 手动法，修脚本另报 |
| 搜不到要找的那段 | 脚本默认只扫当前 home 对应的项目目录。后台任务、worktree、在别的目录启动的会话各有独立项目目录：`Get-ChildItem $HOME\.claude\projects -Directory` 列出后加 `-ProjectDir "<该目录>"` 重扫 |
| `-Export` 报「找不到」／「匹配到多个」 | 前缀错或太短 → 补全更多位，或直接给完整 UUID |
| `claude --resume` 说找不到会话 | resume 按当前工作目录找：先 `cd` 到该会话原目录（项目目录名＝原路径把 `:` `\` 换成 `-`）再跑 |
| 脚本彻底不能用 | 手动：`Get-ChildItem <项目目录>\*.jsonl \| Sort-Object LastWriteTime -Desc \| Select -First 15 Name,LastWriteTime,Length`；关键字用 `Select-String -Path <项目目录>\*.jsonl -Pattern "<词>" -SimpleMatch -List -Encoding UTF8` |

---

## 关键技术坑（脚本已规避，手动操作时注意）
- **读 .jsonl 必须 `-Encoding UTF8`**，否则中文全乱码。
- **本脚本 .ps1 存为 UTF-8 with BOM** —— Windows PowerShell 5.1 读无 BOM 的含中文 .ps1 会按 ANSI 码页解析报错。改脚本后若手动重存，务必带 BOM。
- jsonl 每行一个 JSON：用户消息 `type=user & message.role=user`；助手 `type=assistant`。content 可能是字符串或 `[{type:text,text:...}]` 数组。
- 跳过非真实用户输入：`local-command-caveat` / `system-reminder` / `command-name` 等包裹的行。
- `claude --resume` 需要**完整 UUID**，不能用前 8 位简写（导出可用前 8 位前缀匹配）。

---

## 防丢建议（用户问起时给）
- 断点由 Stop hook 每轮自动记进 `~/.claude/memory/lines/<线名>.md`（`/s01`、`/s02` 都可选），不依赖窗口。
- 阶段性成品直接落盘到项目目录，别只留在对话里。
- 真出事就 `/s05`，文件一直都在。
