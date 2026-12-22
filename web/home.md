# 元点·AI智能体框架

<section class="hero{{HERO_CLS}}">
{{HERO_LOGO}}
<div>
<p class="kicker">Claude Code · 通用核心</p>
<p class="lead">给「同一件事会跨好几个对话、几天甚至几周」的人用：助手每轮回答后自动记下断点，下次开新对话时自动把「桌面」读进来，你接着做，不必从头交代。</p>
</div>
</section>

## 三步，从哪里开始

<div class="cards">
<a class="card" href="start.html"><span class="num">壹</span><b>先读这一页</b><span>哪些墙我们替你挡掉，哪些坑留给你自己判断；以及第一周怎么走。</span></a>
<a class="card" href="install.html"><span class="num">贰</span><b>装上它</b><span>先下载，再走七步，约五分钟。装完有一条自检，看到 ALL OK 才算数。</span></a>
<a class="card" href="rescue.html"><span class="num">叁</span><b>助手忽然失忆了</b><span>五种情形、各给一步解法。建议截图放手机。</span></a>
</div>

## 里面有什么

- **线档系统**：每条工作线是一个 `.md` 档；每轮结束自动记断点，开场自动拼成「桌面」。你不用喊任何命令。
- **十二个技能**：认领线、整理线、即时存下你的纠正、每周体检、找回对话、装工具前先扫一遍、判断一篇文章有没有用、成品一次交两版、给助手和工具起你自己的名字、随手记反馈（只存本机）、整理 Google Drive、动手前先对谈。
- **元点**：框架以它命名的六条大前提，一元复始、不黑、不谄、不逾矩、不拔苗、不断更。见 [元点是什么](yuandian/index.html)。
- **制度文件**：怎么派工、怎么验收、什么算做完、Windows 上的常见坑、规矩怎么维护。
- **可选部件**：四支 hook 和一条状态行，默认不开，要用才接。
- **新手路径**与**样版库**：分清 Desktop 与 Code，助手失忆怎么办；以及别人真实做成功过的八件事，每件末尾写了「换成你的科目」。

完整清单见 [部件与编号](parts.html)。源码与下载在 [GitHub 仓库](https://github.com/lee666eel-commits/YD_AIAgent.Framework)。

## 想先看看别人怎么用

[样版库](samples/index.html)收了八个照着走一遍的例子：文风、评语、海报、手写字型、教学影片、题库、讲评、互动课件。**挑最接近你手上那件真事的**，不要挑看起来最酷的。

## 它不做什么

- 不联网、不回传：所有记录留在你自己电脑的 `~/.claude/`。
- 删除、覆盖、对外发布、花钱：助手一律先问你。
- **Windows 优先**：`.ps1` 脚本只在 Windows PowerShell 上测过；macOS／Linux 的 Python 部分只有自动测试，没有人日常用过。详见 [原理与安全](how.html)。
