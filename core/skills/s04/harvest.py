"""ctb harvest: read-only. jsonl + se-inbox + repo state -> one digest file. Zero LLM tokens."""
import glob, json, os, re, subprocess, sys, time
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")
HOME = os.path.expanduser("~")
# One folder per directory Claude Code was started in. Default: all of them. To limit it, list folders separated
# by os.pathsep (';' on Windows): CTB_PROJ_DIR="C:\\a;C:\\b"
PROJS = [p for p in os.environ.get("CTB_PROJ_DIR", "").split(os.pathsep) if p] or glob.glob(os.path.join(HOME, ".claude", "projects", "*"))
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
MEM = os.path.join(HOME, ".claude", "memory")
OUT_DIR = os.path.join(MEM, "ctb")
# extra git repos to check on, separated by os.pathsep (';' on Windows): CTB_REPOS="C:\work\a;C:\work\b"
REPOS = [os.path.join(HOME, ".claude")] + [r for r in os.environ.get("CTB_REPOS", "").split(os.pathsep) if r]
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 7

os.makedirs(OUT_DIR, exist_ok=True)
since = time.time() - DAYS * 86400

def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""

def sh(cmd, cwd=None):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20).stdout.strip()
    except Exception as e:
        return f"ERR {e}"

def count_lines(p):
    try:
        return sum(1 for _ in open(p, encoding="utf-8-sig"))
    except Exception:
        return -1

sessions = []
for f in sorted((f for p in PROJS for f in glob.glob(os.path.join(glob.escape(p), "*.jsonl"))), key=os.path.getmtime):
    if os.path.getmtime(f) < since:
        continue
    title, results, errors, cmds, turns = None, [], [], set(), 0
    with open(f, encoding="utf-8") as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except Exception:
                continue
            t = e.get("type")
            c = (e.get("message") or {}).get("content")
            if t == "user":
                s = "" if e.get("isCompactSummary") else REMINDER.sub("", text_of(c)).strip()
                if title is None and s and not s.lstrip().startswith("<") and "[Session" not in s[:20]:
                    title = re.sub(r"\s+", " ", s)[:90]
                for m in re.finditer(r"<command-name>(/[\w.>-]+)</command-name>", s):
                    cmds.add(m.group(1))
                if isinstance(c, list):
                    for b in c:
                        if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                            msg = re.sub(r"\s+", " ", text_of(b.get("content")) or str(b.get("content")))[:160]
                            if msg and msg not in errors:
                                errors.append(msg)
            elif t == "assistant":
                turns += 1
                s = text_of(c)
                for m in re.finditer(r"^\s*result:\s*(.+)$", s, re.M):
                    results.append(m.group(1).strip()[:300])
    if turns == 0:
        continue
    sessions.append(dict(id=os.path.basename(f)[:8], proj=os.path.basename(os.path.dirname(f)), mtime=datetime.fromtimestamp(os.path.getmtime(f)).strftime("%m-%d %H:%M"),
                         title=title or "(无标题)", turns=turns, cmds=sorted(cmds), result=results[-1] if results else None, errors=errors))

inbox = []
for p in sorted(glob.glob(os.path.join(MEM, "se-inbox", "*.md"))):
    inbox.append((os.path.basename(p), open(p, encoding="utf-8-sig").read().strip()))

repo_lines = []
for r in REPOS:
    if not os.path.isdir(r):
        repo_lines.append(f"- {r}: 目录不存在"); continue
    last = sh(["git", "log", "-1", "--format=%cd", "--date=short"], r)
    branch = sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], r)
    unpushed = sh(["git", "rev-list", "--count", f"origin/{branch}..HEAD"], r)
    dirty = len([l for l in sh(["git", "status", "--porcelain"], r).splitlines() if l.strip()])
    repo_lines.append(f"- {r}: 最后commit {last}｜未push {unpushed}｜未commit档 {dirty}")

today = datetime.now().strftime("%Y-%m-%d")
out = [f"# ctb digest {today}（窗口 {datetime.fromtimestamp(since).strftime('%m-%d %H:%M')} → 现在）", ""]
out += ["## 家底", f"- error-log.md：{count_lines(os.path.join(MEM,'error-log.md'))} 行（提炼线 200）",
        f"- ACTIVE.md：{count_lines(os.path.join(MEM,'ACTIVE.md'))} 行（提炼线 120）｜最后改动 {datetime.fromtimestamp(os.path.getmtime(os.path.join(MEM,'ACTIVE.md'))).strftime('%m-%d %H:%M')}",
        f"- progress-*.md：{len(glob.glob(os.path.join(MEM,'progress-*.md')))} 档",
        f"- archive/ACTIVE.sessionend-*：{len(glob.glob(os.path.join(MEM,'archive','ACTIVE.sessionend-*')))} 档",
        *repo_lines, ""]
out += [f"## 未合并 se-inbox（{len(inbox)} 份）", ""]
for name, body in inbox:
    out += [f"### {name}", body, ""]
out += [f"## Sessions（{len(sessions)} 个）", ""]
for s in sessions:
    out.append(f"### {s['id']} {s['mtime']}｜{s['turns']} 轮｜{' '.join(s['cmds']) or '-'}｜{s['proj']}")
    out.append(f"任务：{s['title']}")
    out.append(f"result: {s['result'] or '（无 result 行）'}")
    if s["errors"]:
        out.append(f"报错 {len(s['errors'])} 种：")
        out += [f"  - {e}" for e in s["errors"][:6]]
    out.append("")

digest = os.path.join(OUT_DIR, f"digest-{today}.md")
open(digest, "w", encoding="utf-8").write("\n".join(out))
print(f"{digest}\nsessions={len(sessions)} inbox={len(inbox)} bytes={os.path.getsize(digest)}")
