# TRAPS 附录 — 浏览器、文件格式、外部服务

> 编号 O04 附录（跟 `ops/TRAPS.md` 同一个编号）。

> 用法跟主档一样：工具第一次报错，先 Grep，不必整份读。这里收的是做到那件事才会遇到的坑。
> 外部服务的限制会变：照绕法走之前，花一分钟确认它现在还是这样；变了就改这一条。

## 浏览器 / 网页

- **浏览器脚本里别把顶层 `const`／`let` 命名成 `chrome`、`event`、`history` 这类内建全局名** → 真 Chrome 里抛 `Identifier 'chrome' has already been declared`，整个 script 不执行；而 claude-in-chrome 的 `javascript_tool` 跑在 isolated world，eval 能过，会漏检 → 诊断「语法没错却不执行的空白页」时，用 iframe＋`window.addEventListener('error', …)` 包一层才抓得到。
- **`file://` 双击打开的本地 HTML，复制按钮不能只写 `navigator.clipboard.writeText`**（非 secure context 下可能不存在或静默拒绝，用户只会觉得按钮没反应）→ 三级兜底：clipboard API → `document.execCommand('copy')`（临时 textarea）→ 自动选中文字并提示按 Ctrl+C。
- **单文件 HTML＋localStorage 的工具，「记录消失」多半是 UI 状态（当前作业名、筛选、选中项）没持久化**，不是数据丢了 → 凡决定「看到哪笔记录」的状态都要持久化并提供已有值下拉；导出要真下载（Blob＋`a.download`），别只写剪贴板。找回 localStorage 要解析 Chrome 的 LevelDB（有 snappy 压缩，`grep` 看不到）；别用浏览器自动化读它判「没了」——它接的可能是另一个 profile。
- **`computer` 工具的截图不压缩时，会把缓存读取推到每轮近百万 token** → 判「为什么这么贵」先看截图调用次数；能用 `read_page`／`get_page_text` 就别截图。
- **往 CodeMirror／Jupyter 类网页编辑器一次性 `type` 含换行的长字符串，每个新行的第一个字符会丢**（`import os` 变 `mport os`）→ 每行单独一次 `type`（不含 `\n`）＋单独 `key Return`，可塞进一次 `browser_batch`；缩进用 `shift+Tab` 而不是猜 Backspace 次数。
- **WebFetch 读需要登录的社交平台帖子（如 Facebook）会半真半假地编造细节**（讲者对、年份错，比整段编造更危险）→ 涉及日期／规模等数字，必须用浏览器实抓复核，或明告用户该结果不可信。
- **CSS `aspect-ratio` 会输给 flex item 的 `min-height:auto`**，竖幅图撑爆卡片 → `min-height:0`＋图片绝对定位。**CJK 字体栈要和内容字集匹配**：繁体字体打头时，简体字会静默换字形、半行掉 fallback。**Chrome 导出 PDF 时 CJK 一律嵌成 Type3、不能转 CMYK，CSS 渐层会被烤成 72dpi 点阵** → 要送印的稿别用渐层做大面积底；验收要把真 PDF 逐页转成图来看，只看浏览器截图抓不到这几条。
- **Chrome 开了 remote debugging，端口连得上，`/json/version` 却是 404** → Chrome 136 起对默认的 user-data-dir 封掉这个功能 → 另开一个专用 `--user-data-dir` 的 Chrome，由用户自己登入。搭配 Playwright 时先接管弹窗（`page.on("dialog", lambda d: d.accept())`），否则离开页面的确认框会把连线打断；自动按确认只用在你自己开的分页。
- **claude-in-chrome 的截图全黑，或同一段内容出现两次** → 分页被浏览器当成隐藏，动画与重绘都停了，不是网页的问题 → 先查 `document.hidden`；验证结构用 `querySelectorAll(…).length`，别靠截图。
- **claude-in-chrome 的 `resize_window` 报成功，窗口却没变** → 手机版面改用真手机或 Playwright 的 viewport 看，别重试。
- **`computer` 截图或脚本注入超时** → 等几秒重试一次；还不行就开新分页重新载入，别在原分页死磕。
- **claude-in-chrome 打不开 `file://`** → `python -m http.server <端口>`，再开 `http://localhost:<端口>`。
- **claude-in-chrome 的 `file_upload` 单次总量上限 10 MB，而且只收本对话共享目录里的档** → 大文件改用 Playwright 的 `set_input_files`，或请用户自己上传。
- **Playwright 用全新的 profile 登入 Google，被判定不安全** → 不自动化登入，请用户在一般浏览器里登。
- **Playwright 截图卡住** → 网页在等外部字体 → `goto(url, {waitUntil:'domcontentloaded'})`，并给 `screenshot` 设超时。
- **`position:absolute; inset:0` 拉不满 `<canvas>`、`<img>`、`<video>`** → 它们保持自己的固有尺寸 → 另外写 `width:100%; height:100%`。

## 文件格式 / Office / 排版

- **Edge headless 印 PDF**：输入必须 `file:///C:/...` 百分号编码**绝对 URL** + 独立 `--user-data-dir` 临时 profile（默认 profile 被占用报 0x5）。
- **LibreOffice headless 转 PDF**：`soffice.exe` 通常在 `C:\Program Files\LibreOffice\program\`（不在 PATH）；生成器末尾别 print 中文路径。
- **openpyxl：`ws.cell(r, c, value=None)` 不会清空格子** → None 被当成「没给值」→ 用 `ws.cell(r, c).value = None`；清完逐行读回来核对。
- **openpyxl：合并储存格的边框读不到** → `MergedCell` 没有 border → 要完整保留格式，就直接搬原档里的 sheet XML 和 `styles.xml`。
- **openpyxl 用 `rich_text=True` 读写过的 xlsx，Excel 说要修复，修完富文本不见** → LibreOffice 照样打得开，所以验不出 → 局部字色与粗体改用 Excel COM；验收要用真的 Excel 打开。
- **Word COM 报「接收者已拒绝这个呼叫」** → 多半有残留的 `WINWORD.EXE` 占着 → 先看有没有用户自己开着的窗口，请用户关掉再转，别对同一个实例硬试。
- **PPT、PDF 生成没报错，不代表版面对** → 用 PyMuPDF 打开核页数，再把每页转成图看过。
- **PowerPoint 的 `ppt*.tmp` 不是垃圾** → 那是自动恢复的版本链，可能是唯一找得回的旧版 → 清理前先当 zip 打开，读 `docProps/core.xml` 认出它属于哪一份。
- **建 `.lnk` 捷径用 `WScript.Shell`，路径含中文或特殊符号就失败** → 它不支持 Unicode → 用 `Add-Type` 包 `IShellLinkW`＋`IPersistFile`，建完读回目标核对。
- **PowerShell 5.1 的 `ConvertTo-Json` 会把嵌套数组压坏** → 计划表这类资料别经 JSON 来回转，直接写在脚本里，或改用 Python。
- **opencc 繁转简，「著／着」会转错** → 转完人工看一遍（「著名」「著作」保留「著」）。
- **ASS 字幕算每屏放几行：libass 的行距等于字号，不是 1.5 倍**（在微软雅黑、1920×1080 量过）→ 换了字体要自己从成片量，别套公式。

## 外部服务 / 连接器 / 下载

- **WebFetch 报 `unable to get local issuer certificate`** → 本机 CA 链问题，改走 claude-in-chrome。
- **javascript_tool 返回值被 `[BLOCKED: Cookie/query string data]` 假阳性拦截** → 只取需要的字段拼成短字串；不要倒整段 outerHTML。
- **Google Drive 连接器的上传与下载走 base64**，几 MB 的原图会塞满上下文 → 大文件复制进 Drive 桌面版的串流盘，再用 `search_files` 取链接。
- **Drive `search_files` 结果太长** → 加 `excludeContentSnippets: true`；翻页有时回空清单却还带 `nextPageToken`，改用文件名精准搜，别空转。
- **Drive `read_file_content` 对纯图片的档回空内容** → 没有文字层，不是故障；Google Form 读不到就改读它的回应表。
- **Drive 连接器只能下载当前版本** → 要旧版，请用户在 Drive 网页「管理版本」自己下载。
- **往用户看得到的同步夹更新文件，别「先清空再复制」** → 用户可能刚放了新东西进去 → 先列目标夹，只覆盖或删除自己这一轮建的档。
- **Canva 连接器连续查导出进度报 `Too many requests`** → 被限流 → 隔久一点再查；大设计分段导出。
- **Canva 连接器编辑不了页数很多的设计**（177 页的被拒）→ 把要改的页复制成小设计，在副本里改；用连接器加页，单一设计最多加到 100 页，而且没有删页的工具，多出来的页要请用户在 Canva 里删；改字号不会自动重排，存之前先看预览图。
- **（使用者回报，作者未复测）Google 表格连接器：在已分享的表上加锁，或把有锁的表复制进已分享的文件夹，有编辑权限的人会自动进入可编辑名单，等于没锁** → 用 `updateProtectedRange` 改掉名单，再读回核对。
- **（使用者回报，作者未复测）Google 表格连接器新建的表，地区是 `en_US`，输入 `05/01/2027` 会变成 5 月 1 日** → 先设好 `locale` 和 `timeZone` 再填日期。
- **（使用者回报，作者未复测）Google 表格用 `repeatCell` 涂底色，有时回报成功却没涂上，原因不明** → 改用 `updateCells`，涂完读回颜色。
- **curl 报 exit 60（证书验证失败）** → 先用 `openssl s_client` 看清是自签还是缺中间证书，别因为浏览器打得开就断定没问题；不自己加 `-k`，停下交用户决定。
- **yt-dlp 用 `--cookies-from-browser` 读 Chrome 或 Edge 报 DPAPI 错误** → 新版浏览器把 cookie 加密了 → 请用户自己导出 `cookies.txt`；那个档等于登入凭证，不外传、不进仓库。

## Claude Code 与这台电脑

- **`.bat` 含中文＋`for` 循环报 `do was unexpected at this time`；加 BOM 反而更糟；变量里存字面量 `%` 会被吃掉** → 批处理控制流全用纯 ASCII，中文只放 echo 输出或变量值；不加 BOM；字面量 `%` 写 `%%`。
- **`git gc` 在 Windows 上因目录被占用会逐个问 y/n（最多 256 次）** → 输出长得像 `git push`，会让你误判「备份已推」 → 判备份是否真在远端只信 `git ls-remote origin` 与 `git rev-list origin/main..HEAD` 的计数，不信输出长相；Alt+F4 掐掉是安全的。
- **自己加总 `~/.claude/projects/*.jsonl` 的 token，数字会虚高好几倍** → 续聊和压缩会把旧记录复制进新档 → 要按消息编号去重；官方的用量百分比在本机算不出来，看 T02 或应用里的用量页。
- **人不在电脑前、用手机跟后台任务对话** → 存到桌面的档，手机看不到，要用 `SendUserFile` 送；`/plugin` 这类交互命令跑不了，把命令打印出来，等用户回到电脑前自己跑。
- **Everything 的命令行 `es.exe` 报 `Error 8: Everything IPC not found`** → Everything 主程序没开 → 先开它；起不来就退回限定目录的搜索，并在回报里写明搜过哪里。
- **好几个不相干的软件同时变卡** → 先查整机（是不是开了节能模式、CPU 有没有被降频），再怀疑某一个软件。
