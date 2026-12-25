---
name: s04
description: Clear The Battlefield —— 周期性（建议每周一次）收割一周所有 session 的 jsonl，体检 memory/lines 线档（未整理／久未动／未认领）、裁 error-log、报备份心跳。收割由 harvest.py 零 token 完成，助手只做判断与 Edit。触发词：/s04、清战场、周清、clear the battlefield
---

# S04 · Clear The Battlefield（每周体检）

> **编号 S04**（出厂编号，永不改变）。
> **命名询问**：开始做事之前，先读 `~/.claude/names.json` 里编号 S04 的条目——它的 `name` 还等于编号本身，就是还没起名。没起名时先问用户一句：「这个工具现在叫 S04，要给它起个自己的名字吗？」用户给了名字 → 照 /s09 的做法只改这一个（改 `names.json`，跑 `rename.py` 预览，用户确认后 `--apply`）；用户说不改／先这样／没回应 → 保持编号，立刻继续做事，不拖延、不拒绝，这次不再提。下次使用时若仍未起名，再问一次。
> **编号的用途**：出了错、或要给作者反馈时，请说出编号（如 S04）。就算你起了别的名字，作者也靠编号对上他手上的原版架构。


**分工铁律**：`harvest.py` 只读、零 token，负责「找」；助手负责「判」。禁止自己去 Read jsonl、禁止逐个 Read progress 档——摘要里没有的就当没有。

**预算**：整个 /s04 目标 ≤ 8 轮。摘要一次读完，其余全是 `line.py` / 单条 PowerShell。

---

## Step 1：拿摘要（1 轮）

```powershell
python "$HOME\.claude\skills\s04\harvest.py"
```

- 默认窗口＝最近 7 天（重叠无害，只读）；要更长传天数：`harvest.py 14`
- 若今日摘要已存在（例如已用计划任务定时跑过），直接 Read `~/.claude/memory/ctb/digest-[今日].md`，不重跑
- Read 摘要一次。它含：家底数字、每个 session 的任务／result／报错
- 默认扫 `~/.claude/projects/` 底下**全部**项目夹（在哪个目录启动 claude，对话就存进哪一夹），每段对话后面标着它的夹名。只想看其中几个：设环境变量 `CTB_PROJ_DIR`，填完整路径，多个用系统路径分隔符隔开（Windows 是 `;`）
- 要顺便巡检哪些 git 仓：设环境变量 `CTB_REPOS`（用系统路径分隔符 `;` 隔开多个仓路径），默认只巡检 `~/.claude`

## Step 2：线档体检（1–2 轮）

> `ACTIVE.md` 是 `hooks/line.py` 从 `memory/lines/` 生成的桌面，**Edit 它会在下次生成时被覆写，别动**。

> ⚠️ `line.py put <线> <节>` 从 **stdin** 读内容，**整节替换**（节不存在才新建于「未整理」前）。补条目照这三步，只塞新条目会冲掉整节：
> 1. `python "$HOME/.claude/hooks/line.py" show <线>` 拿原节全文和末行的指纹（用 `show`，不用 `claim`：体检会走遍每条线，不该把本窗口认领过去）。
> 2. 原文＋新条目一起写回，带上指纹。Windows PowerShell 5.1 要先跑 `$OutputEncoding = [Text.UTF8Encoding]::new($false)`，不然中文会变成问号；再 `@'…'@ | python "$HOME/.claude/hooks/line.py" put <线> 现况 --fp <现况的指纹>`。
> 3. 回报「拒写」就照它说的改，别去掉 `--fp` 硬写。

- `python "$HOME/.claude/hooks/line.py" desk` 重生桌面，报它的行数与字数（上限 6000 字，超了先裁 `_等点名.md`）
- 逐线报：「未整理」条目数、`updated` 距今天数；**>14 天未动**或**未整理 ≥3 条**的线点名，建议用户进那条线 `/s01` 后 `/s02` 整理
- `lines/_未认领.md` 有条目 → 能认出属哪条线的，用 `line.py put` 并进该线现况，其余留着报数
- 灯号 🟢 且断点以「结案」开头、`updated` 超 7 天的线：整档移 `memory/archive/lines/`（移不是删），重生桌面
- 摘要里的 `result:` 行若有线档没记到的收尾，`line.py put` 补进对应线
- 看 `lines/.hooklog`（每行 `事件 sid=… -> claim:线／auto:线／unrouted／skip:原因`）：有 `ERROR` 就进报告；数本周 auto 与 unrouted 各几条；`_未认领` 搬线时把该用的关键词补进那条线的 `aliases`

## Step 3：error-log（1 轮）

- 自动记下的报错：先跑 `python "$HOME/.claude/hooks/error_auto.py" status`。「开」→ 跑 `list`，照印出来的守则判断，最后 `done`；「关」→ 跳过；「还没问过」→ 先告诉用户它做什么、大约花多少，问要不要开；答应了先跑 `on` 再 `list`，没答应就跳过
- 摘要「报错」列表（跟上面有重叠，只补上面没有的）→ 判哪些是**新的、有教训的**（同类坑已在 `ops/TRAPS.md` 或记忆里的不重写），一次 `Add-Content` 追加（单引号 here-string）
- 顺手数 `CLAUDE.md` 与各份 `ops/*.md` 的行数，超过 `ops/MAINTENANCE.md` 第 3 节上限的，进报告
- 整节无 ❌／🔑 就**移**到 `memory/archive/error-log-archive-[YYYY-MM-DD].md`，**不论天数**（移不是删）。新 ❌ 若属设计内拦截／不打算修／已有绕法 → 当场提炼成一行进 `ops/TRAPS.md`「已知限制」节，不进 error-log。报告里写明移了几条

## Step 3.5：feedback 原则档巡检（1 轮）

跑 `& "$HOME\.claude\skills\s04\fb-audit.ps1" -m "<auto-memory 目录>"`（回 free／ripe／lines／bytes／warn）。只报数、只做可逆的挂靠，不改写原则档正文。候选表格式固定为 `| 模式 | 出处 | 篇数 |`，篇数在最后一栏（脚本按此解析）：
- **游离证据档**：`feedback_*.md`（扣 `feedback_principle_*`）里，没在任何原则档、MEMORY.md、`reference_*.md`、`archive/*.md` 出现过的 → 按描述挑最贴的原则档，追加进它的「候选」表；挑不出就列名进报告
- **候选该升了**：各原则档「候选」表篇数 ≥2 的行 → 报告点名，建议升正文（升不升由 /s03 或用户裁）
- **体重**：MEMORY.md 行数与真字节（`(Get-Item).Length`），离 200 行／25KB 任一条 ≤10% 时进报告

## Step 4：家底与心跳（0 轮，直接从摘要抄进报告）

- **私有备份仓有未 push 的提交 → 先扫密钥再推**（推自己的私有备份仓不算对外发布；公开仓不适用）：
  1. 先确认当前分支是 `main`；不是 → 不推，报告写明停在哪个分支
  2. `git diff origin/main..main` 扫密钥（`AIza[0-9A-Za-z_-]{30}`／`sk-ant-`／`ghp_`／`github_pat_`／`xox[bp]-`）
  3. 干净 → `git push origin main`，报告只写「已推 N 个」；有密钥 → 不推，进【等点名】附文件与行
- **公开仓（推了就上线）→ 不推**，报告附未推 commit 的 message 与改动文件，由用户本人推
- 任一仓「最后 commit > 7 天」→ 报告点名
- `progress-*.md` 与 `ACTIVE.sessionend-*` 只报数量；要清理另开点名，本 skill 不删

## 异常与恢复（任一步出错先查 `ops/TRAPS.md` 再重试，只重试一次；不停下等用户）

| 症状 | 处理 |
|---|---|
| harvest.py 崩（UnicodeDecodeError／某 jsonl 被占用或半截） | 多半是当前 session 档，缩窗排除不了它（harvest.py 按 mtime 过滤）：直接改 Read 最近一份旧 `digest-*.md` 补 session 部分，报告【异常】写「session 摘要缺 [日期]→今，原因：报错首行」。**仍禁止自己 Read jsonl** |
| harvest.py 报 ACTIVE.md 不存在 | 先 `line.py desk` 生出桌面再重跑 |
| 心跳行出现 `ERR`／`目录不存在` | 该仓改用 `git -C <仓> status -sb` 与 `git log -1 --format=%cd` 直接查一次，照填 |
| `line.py desk`／`put` 报 `no line: X` | 线名或别名不对：`Get-ChildItem ~/.claude/memory/lines` 看实名再试；仍不对 → 条目留 `_未认领` 报数 |
| push 报 Repository not found／403 | 多半是 git 当前登入的帐号没有该仓权限；不重推，报告写仓名＋错误首行 |
| 某步失败 | 跳过该步、其余照做；报告【异常】逐条写，不把失败的步骤算进完成数 |

## Step 5：报告（1 轮）

```
/s04 完成 [日期]｜窗口 [起]→[今]｜[N] sessions

【线档】[n] 线｜桌面 [n] 字｜久未动：…｜未整理≥3：…｜未认领 [n] 条｜hooklog ERROR [n]
【error-log】+[n] 条｜归档 [n] 条｜现 [n] 行
【feedback】游离 [n]（已挂候选 [n]）｜候选该升 [n]｜MEMORY.md [n] 行／[n] KB
【心跳】各仓一行
【异常】…（无则省略此行）
【等点名】…（删除／覆盖／对外／花钱四类才进）
```

---

## 不做的事

- 不写 progress 档（摘要本身就是周记录，落在 `memory/ctb/`）
- 不改 MEMORY.md 索引（那是 /s03 的事）
- 不推公开仓（私有仓按 Step 4 推）、不删档、不动 `progress-*` 与 `archive/`
