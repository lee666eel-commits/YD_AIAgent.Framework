r"""[S12] 对谈规则＋底稿 → 填进 Claude 桌面版的新对话框（不自动送出）。只在 Windows＋Claude 桌面版用过。

  python talk.py [底稿]          打开；不给路径＝用最新的一份底稿
  python talk.py --test [底稿]   只检查，不打开；不给路径＝用内建样本自检

底稿放在 ~/.claude/memory/talk/底稿/（不放技能夹：升级时技能夹会整个换掉）。
想改规则：把 对谈规则.md 复制到 ~/.claude/memory/talk/ 再改，那一份优先。
"""
import base64, os, re, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import quote, unquote

HERE = Path(__file__).resolve().parent
TALK = Path(os.environ.get("MEM_DIR") or Path.home() / ".claude" / "memory") / "talk"
DRAFTS = TALK / "底稿"
LIMIT = 14000  # claude://claude.ai/new?q= 超过约 14,000 字会被截断
TITLE = "# 这是一场对谈"


def rules():
    mine = TALK / "对谈规则.md"
    text = (mine if mine.is_file() else HERE / "对谈规则.md").read_text(encoding="utf-8-sig").strip()
    if not text.startswith(TITLE):  # 靠这一行认出「框里是不是我们填的旧底稿」
        raise ValueError(f"对谈规则.md 的第一行要以「{TITLE}」开头。")
    return text


def build(path):
    if path.suffix.lower() not in (".md", ".txt"):
        raise ValueError("只收 .md 和 .txt 文字档。")
    body = path.read_text(encoding="utf-8-sig").strip()
    if not body:
        raise ValueError("这份底稿是空的。")
    text = rules() + "\n\n" + body
    if len(text) > LIMIT:
        raise ValueError(f"底稿太长：连规则共 {len(text)} 字，上限 {LIMIT} 字。超过会被截掉，所以没有打开。")
    if len(url(text)) > 30000:  # Windows 命令行上限约 32767
        raise ValueError("底稿的网址太长（英文、符号或换行太多），所以没有打开。请删短一些。")
    return text


def drafts():
    return [p for p in DRAFTS.iterdir() if p.suffix.lower() in (".md", ".txt")] if DRAFTS.is_dir() else []


def newest():
    files = drafts()
    if not files:
        raise ValueError(f"还没有底稿。请先写一份，放进 {DRAFTS}")
    return max(files, key=lambda p: p.stat().st_mtime)


def url(text):
    # 中文不转 %XX：转了网址长九倍，长底稿会超过 Windows 的长度上限
    return "claude://claude.ai/new?q=" + "".join(c if ord(c) > 127 else quote(c, safe="") for c in text)


PS = r"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A=[Windows.Automation.AutomationElement]; $e=$null; $end=(Get-Date).AddSeconds(8)
$c=New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
while(-not $e -and (Get-Date) -lt $end){
  Start-Sleep -Milliseconds 400
  foreach($p in Get-Process claude -ErrorAction SilentlyContinue){ if($p.MainWindowHandle -ne 0){
    foreach($x in $A::FromHandle($p.MainWindowHandle).FindAll('Descendants',$c)){ if($x.Current.ClassName -match 'ProseMirror'){$e=$x} } } } }
if($e){
  $t=$e.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(-1)
  if($env:TALK_CLEAR){ if($t.Length -eq [int]$env:TALK_CLEAR){ $e.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue('') } }
  else { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($t)) } }
"""


def box(clear=""):
    """读（或清空）桌面版输入框；读不到就回空字串，不挡开启。"""
    cmd = ["powershell", "-NoProfile", "-EncodedCommand", base64.b64encode(PS.encode("utf-16-le")).decode()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, creationflags=0x08000000,
                       stdin=subprocess.DEVNULL, env={**os.environ, "TALK_CLEAR": str(clear)})
    return base64.b64decode(r.stdout.strip() or "").decode("utf-8")


def only_ours(text, known):
    """框里是不是只有我们填过的底稿（可叠多份）。桌面版会改标点，所以比文字，再比总字数防用户只补了标点或表情。"""
    bare = lambda s: re.sub(r"\W+", "", s)
    size = lambda s: len(re.sub(r"\s+", "", s))
    head, *parts = text.split(TITLE)
    ours = [k.split(TITLE, 1)[1] for k in known]
    return bool(parts) and not head.strip() and all(
        any(bare(p) == bare(k) and size(p) <= size(k) for k in ours) for p in parts)


def clear_old(current):
    """没送出的旧底稿会跟新的叠在一起，先清掉；框里有用户自己的字就不动。"""
    known = [current]
    for p in drafts():
        try:
            known.append(build(p))
        except (ValueError, OSError):
            pass
    os.startfile("claude://claude.ai/new")
    for _ in range(3):  # 从 Code 页签切过来要一会儿，第一眼可能读到旧页的框
        text = box()
        if only_ours(text, known):
            return box(clear=len(text.encode("utf-16-le")) // 2)


def test(src=None):
    with tempfile.TemporaryDirectory() as d:
        if src is None:
            src = Path(d, "样本.md")
            src.write_text("# 这次聊什么：样本\n\n## 事情走到哪里\n- 还没开始。\n", encoding="utf-8")
        t = build(src)
        assert unquote(url(t).split("q=", 1)[1]) == t
        u = t.replace("，", ",")
        assert only_ours(u, [t]) and only_ours(u + "\n" + u, [t])
        assert not any(only_ours(x, [t]) for x in ("", "用户的字", u + "用户的字", "用户的字" + u, u + "。", u + "👍", "？" + u, u + "……" + u))
        for name, data in (("长.md", "字" * LIMIT), ("空.md", " "), ("图.png", "x"), ("符号.md", "#" * 12000)):
            p = Path(d, name)
            p.write_text(data, encoding="utf-8")
            try:
                build(p)
            except ValueError:
                continue
            raise AssertionError(name)
        print("selftest OK", src.name, len(t), "字，网址", len(url(t)))


def main(args):
    if args[:1] == ["--test"]:
        return test(Path(args[1]) if len(args) > 1 else None)
    src = Path(args[0]) if args else newest()
    text = build(src)
    if sys.platform != "win32":
        raise ValueError(f"自动填入只有 Windows 的写法。请把这两份依次贴进 Claude 的新对话：对谈规则.md、{src}")
    try:
        clear_old(text)
    except Exception:
        pass  # 清不掉顶多叠字，不该挡住开启
    os.startfile(url(text))
    print("已叫 Claude 桌面版打开新对话并填入：", src.name)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    try:
        main(sys.argv[1:])
    except (ValueError, OSError) as e:
        sys.exit(f"没有打开：{e}")
