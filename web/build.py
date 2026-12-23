#!/usr/bin/env python3
"""把 README.md 与 docs/*.md 生成成一个多页静态站（web/dist/）。

  python web/build.py            生成 web/dist/（双击 dist/index.html 即可离线看，不需要服务器）
  python web/build.py --check    生成后检查：所有站内链接都指到真实存在的文件
  python web/build.py --brand <品牌包夹> --out <输出夹>   品牌版（页脚署名＋logo）；默认是中性版

唯一来源是原 md：站里没有手抄的正文，改文档后重跑一次即可。只有 home.md（首页）、feixin.md（飞鑫的半生·文字版）、story.html（同一故事的动态版）是专为网站写的。
依赖：pip install markdown（只有生成时要；dist/ 里除了 story.html 有一段内嵌脚本，其余是纯 HTML／CSS；不载入任何外部资源）。
"""
import datetime, html, json, os, re, shutil, sys
import markdown

WEB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WEB)
CFG = json.load(open(os.path.join(WEB, "site.json"), encoding="utf-8"))


def opt(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


# 默认是中性版（无署名、无 logo），仓库里的就是它。品牌版：--brand <夹>（夹内 brand.json／logo.png／favicon.png），
# 品牌包放在仓库外面，输出也指到仓库外：--out <夹>。
BRAND_DIR = opt("--brand")
BRAND = json.load(open(os.path.join(BRAND_DIR, "brand.json"), encoding="utf-8")) if BRAND_DIR else {}
DIST = opt("--out") or os.path.join(WEB, "dist")


def read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def readme_sections():
    """README 按 '## ' 切开：{标题开头: 正文}；'' 是第一个 ## 之前的部分。"""
    parts = re.split(r"\n(?=## )", read("README.md"))
    out = {"": parts[0]}
    for s in parts[1:]:
        title, _, body = s.partition("\n")
        out[title[3:].strip()] = body.strip() + "\n"
    return out


R = readme_sections()
sec = lambda key: next(v for k, v in R.items() if k.startswith(key))

# (文件名, 导航标题, 分组, 内容)；列表顺序 = 上一页／下一页的顺序
SAMPLES = [("a", "A 文风指纹"), ("b", "B 评语与批改"), ("c", "C 海报与两版交付"), ("d", "D 手写字型与老照片"),
           ("e", "E 教学影片与字幕"), ("f", "F 题库与课文测验"), ("g", "G 真题分析与讲评"), ("h", "H 互动课件与小工具")]
SAMPLE_SRC = {"a": "A-文风指纹", "b": "B-评语与批改", "c": "C-海报与两版交付", "d": "D-手写字型与老照片",
              "e": "E-教学影片与字幕对时间", "f": "F-题库与课文测验", "g": "G-真题分析与讲评PPT", "h": "H-互动课件与单文件小工具"}
PAGES = [
    ("index", "首页", "起步", open(os.path.join(WEB, "home.md"), encoding="utf-8").read()),
    ("feixin", "飞鑫的半生", "起步", open(os.path.join(WEB, "feixin.md"), encoding="utf-8").read()),
    ("start", "从这里开始", "起步", read("docs", "00-从这里开始.md")),
    ("install", "安装", "起步", "# 安装\n\n" + sec("安装")),
    ("map", "地图：我在哪", "日常使用", read("docs", "01-地图.md")),
    ("rescue", "急救卡", "日常使用", read("docs", "02-急救卡.md")),
    ("addons", "加装清单", "日常使用", read("docs", "03-加装清单.md")),
    ("wiki", "起手建资料库", "日常使用", read("docs", "04-起手建wiki.md")),
    ("parts", "部件与编号", "了解它", "# 部件与编号\n\n" + sec("里面有什么") + "\n## 可选部件\n\n" + sec("可选部件") + "\n## 编号与命名\n\n" + sec("编号与命名")),
    ("how", "原理与安全", "了解它", "# 原理与安全\n\n## 它怎么运作\n\n" + sec("它怎么运作") + "\n## 网络与权限\n\n" + sec("网络与权限")),
    ("yuandian/index", "元点是什么", "元点", read("docs", "元点", "00-元点是什么.md")),
] + [("yuandian/%d" % i, t, "元点", read("docs", "元点", "%02d-%s.md" % (i, t)))
     for i, t in enumerate(["一元复始", "不黑", "不谄", "不逾矩", "不拔苗", "不断更"], 1)] + [
    ("samples/index", "样版库总览", "样版库", read("docs", "样版", "README.md")),
] + [("samples/" + k, t, "样版库", read("docs", "样版", SAMPLE_SRC[k] + ".md")) for k, t in SAMPLES]

# 文中的《……》引用 → 链接（href 相对站根，下面按页面深度补前缀）
XREF = {"《安装》": "install.html", "《01-地图》": "map.html", "《02-急救卡》": "rescue.html", "《03-加装清单》": "addons.html", "《03》": "addons.html",
        "《04》": "wiki.html", "《04-起手建wiki》": "wiki.html", "《样版/》": "samples/index.html",
        "《样版/E》": "samples/e.html", "《00-从这里开始》": "start.html",
        "《元点/00-元点是什么》": "yuandian/index.html", "《00-元点是什么》": "yuandian/index.html",
        "《元点/01-一元复始》": "yuandian/1.html", "《01-一元复始》": "yuandian/1.html", "《02-不黑》": "yuandian/2.html", "《03-不谄》": "yuandian/3.html",
        "《04-不逾矩》": "yuandian/4.html", "《05-不拔苗》": "yuandian/5.html", "《06-不断更》": "yuandian/6.html"}
# README 里把文件路径写成 `docs/xxx.md`：站上改成站内链接
CODEREF = {"`docs/00-从这里开始.md`": ("start.html", "《从这里开始》")}


def prefix(name):
    return "../" * name.count("/")


def link_xrefs(text, pre):
    for k, href in XREF.items():
        text = text.replace(k, "[%s](%s%s)" % (k, pre, href))
    for k, (href, label) in CODEREF.items():
        text = text.replace(k, "[%s](%s%s)" % (label, pre, href))
    return text


def render(text, pre):
    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc"], extension_configs={"toc": {"toc_depth": "2-3"}})
    body = md.convert(link_xrefs(text, pre))
    body = re.sub(r"<table>.*?</table>", label_cells, body, flags=re.S)
    return body, md.toc_tokens


def label_cells(m):
    """给每个 <td> 标上列名：窄屏时表格改成「一行一张小卡」，列名靠 CSS ::before 显示。"""
    t = m.group(0)
    heads = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]

    def row(r):
        i = iter(heads + [""] * 99)
        return re.sub(r"<td([^>]*)>", lambda c: '<td%s data-label="%s">' % (c.group(1), html.escape(next(i))), r.group(0))
    t = re.sub(r"<tr>(?:(?!</tr>).)*<td.*?</tr>", row, t, flags=re.S)
    return '<div class="tw">%s</div>' % t


def title_of(text, fallback):
    m = re.search(r"^# (.+)$", text, re.M)
    return m.group(1).strip() if m else fallback


def blurb(text):
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "|", ">", "-", "<", "!", "1.")):
            return re.sub(r"[`*]|\[|\]\([^)]*\)", "", line)[:90]
    return CFG["tagline"]


def nav_html(cur, pre):
    out = []
    groups = []
    for name, title, g, _ in PAGES:
        if not groups or groups[-1][0] != g:
            groups.append((g, []))
        groups[-1][1].append((name, title))
    for g, items in groups:
        out.append('<p class="g">%s</p><ul>' % g)
        for name, title in items:
            cur_attr = ' aria-current="page"' if name == cur else ""
            out.append('<li><a href="%s%s.html"%s>%s</a></li>' % (pre, name, cur_attr, html.escape(title)))
        out.append("</ul>")
    return "".join(out)


def toc_html(tokens):
    if sum(1 for t in tokens) < 3:
        return ""
    li = "".join('<li><a href="#%s">%s</a></li>' % (t["id"], html.escape(t["name"])) for t in tokens)
    return '<details class="toc"><summary>本页目录</summary><ul>%s</ul></details>' % li


def put_toc(body, toc):
    """目录放在标题之后（不是之前）。"""
    return body.replace("</h1>", "</h1>\n" + toc, 1) if toc else body


def page(i):
    name, nav_title, group, text = PAGES[i]
    pre = prefix(name)
    is_home = name == "index"
    if is_home:
        logo = '<img src="assets/logo.png" alt="" class="hero-logo" width="360" height="275">\n' if BRAND else ""
        text = text.replace("{{HERO_LOGO}}\n", logo).replace("{{HERO_CLS}}", "" if BRAND else " nologo")
    body, toks = render(text, pre)
    h1 = title_of(text, nav_title)
    nav = nav_html(name, pre)
    prev_l = next_l = ""
    if i > 0:
        p = PAGES[i - 1]
        prev_l = '<a class="prev" href="%s%s.html"><small>上一页</small>%s</a>' % (pre, p[0], html.escape(p[1]))
    if i < len(PAGES) - 1:
        n = PAGES[i + 1]
        next_l = '<a class="next" href="%s%s.html"><small>下一页</small>%s</a>' % (pre, n[0], html.escape(n[1]))
    b = BRAND
    brand_credit = ('<img data-brand-logo="%s" class="credit-logo" src="%sassets/logo.png" alt="%s">%s 整理'
                    % (b["logo_id"], pre, html.escape(b["name"]), html.escape(b["name"]))) if b else ""
    mark = ('<img src="%sassets/favicon.png" alt="" width="28" height="28">' % pre) if b else '<i class="seal"></i>'
    icon = ('<link rel="icon" href="%sassets/favicon.png">' % pre) if b else ""
    pager = "" if is_home else '<nav class="pager" aria-label="翻页">%s%s</nav>' % (prev_l, next_l)
    return """<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title} · {site}</title>
<meta name="description" content="{desc}">
{icon}
<link rel="stylesheet" href="{pre}assets/style.css">
</head>
<body>
<a class="skip" href="#main">跳到正文</a>
<header class="top">
  <a class="brand" href="{pre}index.html">{mark}<span>{site}</span></a>
  <details class="menu"><summary>目录</summary><nav aria-label="全站目录">{nav}</nav></details>
</header>
<div class="wrap">
  <nav class="side" aria-label="全站目录">{nav}</nav>
  <main id="main"><article class="{cls}">
{body}
  </article>
  {pager}
  <footer class="foot"><span class="credit">{credit}</span><span>{site} · {date} 生成 · 正文随文档仓库同步</span></footer>
  </main>
</div>
</body>
</html>
""".format(title=html.escape(nav_title if not is_home else CFG["title"]), site=html.escape(CFG["title"]), desc=html.escape(blurb(text)),
           pre=pre, icon=icon, mark=mark, nav=nav, cls="home" if is_home else "doc", body=put_toc(body, "" if is_home else toc_html(toks)), pager=pager,
           credit=brand_credit, date=datetime.date.today().isoformat())


def build():
    os.makedirs(DIST, exist_ok=True)
    for f in os.listdir(DIST):  # 只清内容、不删夹子本身：夹子可能正被资源管理器／浏览器打开
        p = os.path.join(DIST, f)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    shutil.copytree(os.path.join(WEB, "assets"), os.path.join(DIST, "assets"))
    shutil.copy(os.path.join(WEB, "story.html"), DIST)
    for d in ("samples", "yuandian"):
        os.makedirs(os.path.join(DIST, d))
    for f in ("logo.png", "favicon.png") if BRAND else ():
        shutil.copy(os.path.join(BRAND_DIR, f), os.path.join(DIST, "assets", f))
    for i, (name, *_rest) in enumerate(PAGES):
        open(os.path.join(DIST, name + ".html"), "w", encoding="utf-8", newline="\n").write(page(i))
    open(os.path.join(DIST, ".nojekyll"), "w").close()  # GitHub Pages：别让 Jekyll 吞掉下划线开头的文件
    print("built %d pages -> %s" % (len(PAGES), DIST))


def check():
    bad = 0
    for dp, _, fs in os.walk(DIST):
        for f in fs:
            if not f.endswith(".html"):
                continue
            p = os.path.join(dp, f)
            for m in re.finditer(r'(?:href|src)="([^"#:]+)(?:#([^"]*))?"', open(p, encoding="utf-8").read()):
                tgt = os.path.normpath(os.path.join(dp, m.group(1)))
                if not os.path.exists(tgt):
                    print("断链：%s -> %s" % (os.path.relpath(p, DIST), m.group(1)))
                    bad += 1
    print("link check:", "OK" if not bad else "%d broken" % bad)
    return bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 路径里有中文或符号时，Windows 预设编码会印到报错
    build()
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
