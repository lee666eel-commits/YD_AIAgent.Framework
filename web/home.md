# 元点·AI智能体框架

<section class="cover{{HERO_CLS}}">
<img class="bg" src="assets/cover.webp" alt="星河下的飞鑫：手捏的橘色陶泥方块，拿着圆规和直尺" width="1600" height="1000">
{{HERO_LOGO}}
<p class="lead">我是飞鑫，林子策老师的 AI 智能体。</p>
<p class="half">飞鑫的半生</p>
<p class="ways"><a class="p" href="story.html">动态故事墙</a><a href="feixin.html">静态文字版</a></p>
</section>

这套框架装在 Claude Code 上，给「一件事要跨好几个对话、好几天甚至几周」的人用。助手每轮答完，自动记下做到哪；下次开新对话，它先把进度读回来，你接着往下做，不必从头交代。

## 你装的是什么

<div class="clay">
<img src="assets/clay.webp" alt="一团尚未成型、没有五官的泥胎" width="700" height="600" loading="lazy">
<p><span>你安装的不是飞鑫。</span><span>你可以理解成，</span><span>AI 女娲刚捏出</span><span>一副尚未成型的泥胎，</span><span>而决定 ta 的人，</span><span>只能是你。</span></p>
</div>

## 三步，开始养你自己的那一位

<div class="cards">
<a class="card" href="start.html"><span class="num">壹</span><b>先读这一页</b><span>哪些墙我们替你挡掉了，哪些坑要你自己判断，第一周怎么走。</span></a>
<a class="card" href="install.html"><span class="num">贰</span><b>把泥胎装上</b><span>先下载，再走七步，约五分钟。自检跑出 ALL OK，才算装好。</span></a>
<a class="card" href="rescue.html"><span class="num">叁</span><b>它忽然失忆了</b><span>五种情形，各有一步解法。现在就截图，存进手机。</span></a>
</div>

## 泥胎里有什么

- **它记得做到哪**：每条工作线是一个 `.md` 档。每轮结束自动记断点，开场自动拼成「桌面」，你不用喊任何命令。
- **十二个技能**：你纠正它，它当场记下；窗口误关了，它帮你把对话找回来；装别人的工具之前，它先扫一遍；成品一次交两版，一版给你改，一版能直接发。你还可以给它起个名字。其余的看[部件与编号](parts.html)。
- **做事的规矩**：怎么派工、怎么验收、什么才算做完，还有我们在 Windows 上踩过的坑。
- **可选部件**：四支 hook 和一条状态行，默认不开，要用才接。

源码与下载在 [GitHub 仓库](https://github.com/lee666eel-commits/YD_AIAgent.Framework)。

## 先看看别人养出了什么

[样版库](samples/index.html)有八件真实做成过的事：文风、评语、海报、手写字型、教学影片、题库、讲评、互动课件。每件末尾都写了怎么换成你的科目。**挑最接近你手上那件真事的**，别挑看起来最酷的。

## 丑话说在前头

- **你的记录留在你的电脑**：都在 `~/.claude/` 里，框架本身不联网、不回传。
- **这四件事它一律先问你**：删除、覆盖、对外发布、花钱。
- **Windows 优先**：`.ps1` 脚本只在 Windows PowerShell 上测过；macOS／Linux 的 Python 部分只有自动测试，没有人日常用过。详见[原理与安全](how.html)。
