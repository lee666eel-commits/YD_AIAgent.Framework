#!/usr/bin/env python3
"""[H01] Work-line memory. Line files in memory/lines/ are the source of truth;
ACTIVE.md is a disposable desk generated from them.

  line.py desk [out]              regenerate desk (default: memory/ACTIVE.md)
  line.py claim <line>            claim a line for this session; prints marker + line file
  line.py show <line>             same output without the marker (reads a line, does not claim it)
  line.py put <line> <section> [--fp X]   replace a section's body with stdin (e.g. 现况 / 待裁);
                                  empty stdin -> refuse; --fp = that section's fingerprint printed by
                                  claim; mismatch (another window wrote it since) -> refuse
  line.py tidy <line> <breakpoint> [status]   archive 未整理, set breakpoint/status/updated
  line.py breakpoint              hook mode (Stop/PreCompact/SessionEnd): stdin JSON from Claude Code

Many people run every task as a background job and never /clear or close it, so
SessionEnd almost never fires for real work. Stop (end of every turn) is the main trigger now;
one entry per session is upserted. No /s01 needed: unclaimed sessions are routed by matching
their first prompts against each line's name + `aliases` frontmatter; no unique hit -> _未认领.
  line.py test                    self-check against a temp dir

Background sessions cannot Edit files in ~/.claude, so every write goes through this script.
"""
import datetime as dt, glob, hashlib, json, os, re, sys, tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

MEM = os.environ.get('MEM_DIR') or os.path.join(os.path.expanduser('~'), '.claude', 'memory')
HISTORY = os.environ.get('HISTORY_PATH') or os.path.join(os.path.expanduser('~'), '.claude', 'history.jsonl')
DESK_CAP = 6000   # chars; SessionStart truncates injected context near 10140
KEEP = 5          # entries kept in a line's 未整理 section; older ones move to archive
UNSORTED = '未整理'
CLAIM_RE = re.compile(r'^\[\[claim:([^\]\n]+)\]\]\s*$', re.M)  # alone on its line, the way `claim` prints it
REMINDER_RE = re.compile(r'<system-reminder>.*?</system-reminder>', re.S)
CLAIM_SKILL = 's01'  # the claim skill's name; tools/rename.py rewrites this line when the skill is renamed
CMD_RE = re.compile(r'<command-name>/' + re.escape(CLAIM_SKILL) + r'</command-name>\s*<command-args>([^<]+)</command-args>')


def lines_dir():
    return os.path.join(MEM, 'lines')


def read(p):
    with open(p, encoding='utf-8-sig') as f:
        return f.read()


def write(p, text):
    """Atomic write: parallel windows must never see a half-written file."""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    os.replace(tmp, p)


def parse(text):
    """-> (meta dict, frontmatter raw, body). Missing frontmatter -> empty meta."""
    m = re.match(r'---\n(.*?)\n---\n?', text, re.S)
    if not m:
        return {}, '', text
    meta = {}
    for l in m.group(1).splitlines():
        if ':' in l:
            k, v = l.split(':', 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(0), text[m.end():]


def render(meta, body):
    return '---\n' + '\n'.join(f'{k}: {v}' for k, v in meta.items()) + '\n---\n' + body


def section_span(body, name):
    """(start, end) of a '## name…' section's content (after heading line), or None."""
    m = re.search(r'^## ' + re.escape(name) + r'[^\n]*\n', body, re.M)
    if not m:
        return None
    nxt = re.search(r'^## ', body[m.end():], re.M)
    return m.end(), (m.end() + nxt.start()) if nxt else len(body)


def fp(sec):
    return hashlib.sha1(sec.strip().encode('utf-8')).hexdigest()[:8]


def fps(body):
    """'现况=ab12cd34 待裁=…' for every section except 未整理 (the hook appends there every turn)."""
    names = [n for n in re.findall(r'^## ([^\n]+)', body, re.M) if not n.startswith(UNSORTED)]
    short = [re.split(r'[\s（(]', n)[0] for n in names]
    label = [k if short.count(k) == 1 else n for k, n in zip(short, names)]  # 同名前缀（如三个 10-23）用全标题
    return ' | '.join(f'{k}={fp(body[slice(*section_span(body, n))])}' for k, n in zip(label, names))


def line_files():
    return sorted(p for p in glob.glob(os.path.join(lines_dir(), '*.md'))
                  if not os.path.basename(p).startswith('_'))


def resolve(name):
    """Exact, then substring either way. Returns path or None."""
    name = name.strip().strip('"\'')
    files = line_files()
    base = lambda p: os.path.splitext(os.path.basename(p))[0]
    for p in files:
        if base(p) == name:
            return p
    hits = [p for p in files if name and (name in base(p) or base(p) in name)]
    for p in files:  # aliases: frontmatter field, comma separated
        al = [a.strip() for a in parse(read(p))[0].get('aliases', '').split(',') if a.strip()]
        if any(a in name or name in a for a in al):
            hits.append(p)
    hits = sorted(set(hits))
    return hits[0] if len(hits) == 1 else None


def entries(sec):
    return [e for e in re.split(r'(?=^<!-- sid:)', sec, flags=re.M) if e.startswith('<!-- sid:')]


# ---------------- desk ----------------
def build_desk():
    rows, problems = [], []
    for p in line_files():
        meta, _, body = parse(read(p))
        name = os.path.splitext(os.path.basename(p))[0]
        if not (meta.get('status') and meta.get('breakpoint')):
            problems.append(f'{name}: frontmatter缺status/breakpoint')
        span = section_span(body, UNSORTED)
        n = len(entries(body[span[0]:span[1]])) if span else 0
        flag = f'（未整理{n}条）' if n else ''
        rows.append(f"| {meta.get('status', '?')} | [[lines/{name}]] | {meta.get('updated', '?')} | {meta.get('breakpoint', '')}{flag} |")
    un = os.path.join(lines_dir(), '_未认领.md')
    n_un = len(entries(read(un))) if os.path.exists(un) else 0
    pend_p = os.path.join(lines_dir(), '_等点名.md')
    pend = read(pend_p).strip() if os.path.exists(pend_p) else ''
    out = '\n'.join([
        '# 桌面（hooks/line.py 由 memory/lines/ 自动生成；本档会被覆写，勿手改）', '',
        '进一条线＝调用 Skill `s01`（或 `python "$HOME/.claude/hooks/line.py" claim <线名>`）；只写自己认领的线档。'
        '系统状态／挂账／铁律 → [[lines/_常驻]]' + (f'｜⚠️ 未认领断点{n_un}条 → [[lines/_未认领]]' if n_un else ''), '',
        '| 灯 | 线 | 更新 | 断点 |', '|---|---|---|---|', *rows, '',
        pend, '',
        '**铁律**：删除/覆盖预先存在内容、对外发布、花钱 → 先点名确认对象。环境坑动手前读 `ops/TRAPS.md`。', ''])
    return out, rows, problems


def cmd_desk(out=None, quiet=False):
    text, rows, problems = build_desk()
    if problems:
        raise SystemExit('desk: ' + '；'.join(problems))
    if len(text) > DESK_CAP:
        raise SystemExit(f'desk {len(text)} chars > cap {DESK_CAP}: trim _等点名 or breakpoints')
    dest = out or os.path.join(MEM, 'ACTIVE.md')
    write(dest, text)
    if not quiet:
        print(f'{len(rows)} lines, {len(text)} chars -> {dest}')


# ---------------- claim / put / tidy ----------------
def cmd_claim(name, mark=True):
    p = resolve(name)
    if not p:
        print('找不到唯一匹配的线。现有：' + '、'.join(os.path.splitext(os.path.basename(x))[0] for x in line_files()))
        raise SystemExit(1)
    line = os.path.splitext(os.path.basename(p))[0]
    if mark:
        print(f'[[claim:{line}]]')
    text = read(p)
    print(text)
    print('fp: ' + fps(parse(text)[2]))  # pass it to put as --fp <that section's value>


def cmd_put(name, section, expect=None):
    p = resolve(name)
    if not p:
        raise SystemExit(f'no line: {name}')
    new = sys.stdin.read().lstrip('\ufeff').strip('\n')
    if not new.strip():  # a failed pipe upstream arrives as empty stdin and used to wipe the section
        raise SystemExit(f'拒写：没有收到内容，## {section} 保持原样。真要清空，就写一行「（无）」。')
    if new.isascii() and '?' in new:  # PowerShell 5.1 pipes Chinese to native programs as '?' by default
        raise SystemExit(f'拒写：内容里只有英文和问号，多半是中文传坏了，## {section} 保持原样。PowerShell 先跑 $OutputEncoding = [Text.UTF8Encoding]::new($false)，再管道进来。'
                         '本来就是全英文的话，随便加一个中文字就会放行。')
    new += '\n\n'
    meta, _, body = parse(read(p))
    span = section_span(body, section)
    if expect is not None and not span:
        raise SystemExit(f'拒写：找不到 ## {section}，可能被别的窗口改名或删掉了。先重读线档；真要新建这一节，就不带 --fp。')
    # ponytail: read-check-write is unlocked; hook and put in the same ms can still race. Add a lock file if that ever shows up.
    if expect is not None and fp(body[span[0]:span[1]]) != expect:
        print(body[span[0]:span[1]].strip())
        raise SystemExit(f'拒写：## {section} 在你读过之后被改过（指纹 {expect} → {fp(body[span[0]:span[1]])}）。'
                         '上面是现在的内容，合并后用新指纹重 put。')
    if span:
        body = body[:span[0]] + new + body[span[1]:]
    else:  # new section goes before 未整理
        u = re.search(r'^## ' + UNSORTED, body, re.M)
        at = u.start() if u else len(body)
        body = body[:at] + f'## {section}\n{new}' + body[at:]
    meta['updated'] = dt.date.today().isoformat()
    write(p, render(meta, body))
    print(f'put {os.path.basename(p)} ## {section}  fp={fp(new)}')


def put_args(rest):
    """[] or ['--fp', X]; anything else (--fp=X, a missing value) is refused, never silently ignored."""
    if rest and (len(rest) != 2 or rest[0] != '--fp'):
        raise SystemExit('拒写：看不懂的参数 ' + ' '.join(rest) + '。写法是 put <线> <节> [--fp <指纹>]，中间用空格。')
    return rest[1] if rest else None


def cmd_tidy(name, breakpoint, status=None):
    p = resolve(name)
    if not p:
        raise SystemExit(f'no line: {name}')
    meta, _, body = parse(read(p))
    span = section_span(body, UNSORTED)
    if span and body[span[0]:span[1]].strip():
        arch = os.path.join(MEM, 'archive', 'lines', os.path.basename(p))
        prev = read(arch) if os.path.exists(arch) else ''
        write(arch, prev + body[span[0]:span[1]].strip() + '\n\n')
        body = body[:span[0]] + '\n' + body[span[1]:]
    meta['updated'] = dt.date.today().isoformat()
    meta['breakpoint'] = breakpoint
    if status:
        meta['status'] = status
    write(p, render(meta, body))
    print(f'tidy {os.path.basename(p)}: breakpoint set, 未整理 archived')
    try:
        cmd_desk()
    except SystemExit as e:
        print(f'desk not regenerated: {e}')


# ---------------- hook: breakpoint ----------------
def text_of(content):
    if isinstance(content, list):
        return '\n'.join(b.get('text') or '' for b in content if isinstance(b, dict) and b.get('type') == 'text')
    return content if isinstance(content, str) else ''


def claimed_line(transcript):
    """Last claim that names an existing line. Counts: the marker in tool output, the claim skill's args,
    the claim slash command. Example markers in prose or docs never displace a real claim."""
    base = lambda p: os.path.splitext(os.path.basename(p))[0]
    names, last = {base(p) for p in line_files()}, None

    def by_name(s):
        p = resolve(s)
        return base(p) if p else last
    try:
        with open(transcript, encoding='utf-8', errors='ignore') as f:
            for raw in f:
                if '[[claim:' not in raw and CLAIM_SKILL not in raw:
                    continue
                try:
                    msg = json.loads(raw).get('message') or {}
                    c = msg.get('content')
                except (ValueError, AttributeError):  # broken line, or JSON that is not a message record
                    continue
                for b in c if isinstance(c, list) else [{'type': 'text', 'text': c}]:
                    if not isinstance(b, dict):
                        continue
                    if b.get('type') == 'tool_result':
                        for m in CLAIM_RE.finditer(text_of(b.get('content'))):
                            if m.group(1) in names:
                                last = m.group(1)
                    elif b.get('type') == 'tool_use' and isinstance(b.get('input'), dict) and b['input'].get('skill') == CLAIM_SKILL:
                        last = by_name(str(b['input'].get('args') or ''))
                    elif b.get('type') == 'text' and msg.get('role') == 'user':
                        for m in CMD_RE.finditer(b.get('text') or ''):
                            last = by_name(m.group(1))
    except OSError:
        pass
    return last


def last_assistant_text(transcript, limit=600):
    text = ''
    try:
        with open(transcript, encoding='utf-8', errors='ignore') as f:
            for raw in f:
                if '"assistant"' not in raw:
                    continue
                try:
                    msg = json.loads(raw).get('message') or {}
                except ValueError:
                    continue
                for c in msg.get('content') or []:
                    if isinstance(c, dict) and c.get('type') == 'text' and len(c.get('text', '')) > 80:
                        text = c['text']
    except OSError:
        pass
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:limit] + ('…' if len(text) > limit else '')


def user_prompts(session_id, limit=200):
    out = []
    try:
        with open(HISTORY, encoding='utf-8', errors='ignore') as f:
            for raw in f:
                if session_id not in raw:
                    continue
                try:
                    r = json.loads(raw)
                except ValueError:
                    continue
                if r.get('sessionId') == session_id:
                    d = re.sub(r'\s+', ' ', r.get('display') or '').strip()
                    if d:
                        out.append(d[:limit])
    except OSError:
        pass
    return out


def transcript_prompts(tp, limit=200):
    """Fallback when history.jsonl has nothing (Claude Desktop 'Code' sessions never write it):
    real user prompts from the session jsonl. Skips tool results, sidechains, injected <tags>,
    compaction summaries; a system-reminder glued to a prompt is cut out and the prompt kept."""
    out = []
    try:
        with open(tp, encoding='utf-8', errors='ignore') as f:
            for raw in f:
                if '"user"' not in raw:
                    continue
                try:
                    o = json.loads(raw)
                except ValueError:
                    continue
                if o.get('type') != 'user' or o.get('isSidechain') or o.get('isMeta') or o.get('isCompactSummary'):
                    continue
                c = (o.get('message') or {}).get('content')
                if isinstance(c, list):
                    c = ' '.join(b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text')
                if not isinstance(c, str):
                    continue
                c = REMINDER_RE.sub('', c)
                m = re.search(r'<command-name>\s*(/?\S+?)\s*</command-name>', c)
                if m:
                    a = re.search(r'<command-args>(.*?)</command-args>', c, re.S)
                    c = m.group(1) + (' ' + a.group(1) if a else '')
                d = re.sub(r'\s+', ' ', c).strip()
                if d and not d.startswith(('<', '[Request interrupted', 'Caveat:', 'This session is being continued from a previous conversation')):
                    out.append(d[:limit])
    except OSError:
        pass
    return out


def guess_line(prompts):
    """Unique best keyword hit among line names + aliases, else None."""
    text = ' '.join(prompts).lower()
    best, top, tie = None, 0, False
    for p in line_files():
        kws = [os.path.splitext(os.path.basename(p))[0]]
        kws += [a.strip() for a in parse(read(p))[0].get('aliases', '').split(',') if a.strip()]
        # distinct keywords hit (an email domain repeated 6x must not outvote 3 topic words);
        # a slash command that opens a prompt (/deploy, /report) counts triple
        n = sum(1 for k in kws if k.lower() in text)
        n += sum(2 for k in kws if k.startswith('/') and any(q.lower().startswith(k.lower()) for q in prompts))
        if n > top:
            best, top, tie = p, n, False
        elif n and n == top:
            tie = True
    return None if tie else best


def upsert(path, sid, entry, title):
    """Replace this session's entry (PreCompact then SessionEnd both fire) and cap at KEEP."""
    text = read(path) if os.path.exists(path) else f'# {title}\n\n## {UNSORTED}\n'
    meta, fm, body = parse(text)
    span = section_span(body, UNSORTED)
    if not span:
        body = body.rstrip('\n') + f'\n\n## {UNSORTED}\n'
        span = (len(body), len(body))
    es = [e for e in entries(body[span[0]:span[1]]) if not e.startswith(f'<!-- sid:{sid} -->')]
    es.append(entry)
    overflow, es = es[:-KEEP], es[-KEEP:]
    if overflow:
        arch = os.path.join(MEM, 'archive', 'lines', os.path.basename(path))
        write(arch, (read(arch) if os.path.exists(arch) else '') + ''.join(overflow))
    body = body[:span[0]] + ''.join(es) + body[span[1]:]
    write(path, (fm + body) if fm else body)


def cmd_breakpoint():
    d = json.loads(sys.stdin.read() or '{}')
    sid = (d.get('session_id') or '')
    tp = d.get('transcript_path') or ''
    ev = d.get('hook_event_name') or '?'
    why = d.get('reason') or d.get('trigger') or ''
    outcome = breakpoint_write(sid, tp, ev, why)
    try:  # [H07] same trigger, separate file; a failure there must never cost the breakpoint
        import error_auto
        error_auto.MEM = MEM
        error_auto.record(sid, tp)
    except Exception as e:
        outcome += f' ERROR[H07] {type(e).__name__}'
    log = os.path.join(lines_dir(), '.hooklog')
    try:  # one line per fire: which session, where it went (or why it was skipped)
        prev = read(log).splitlines()[-300:] if os.path.exists(log) else []
        write(log, '\n'.join(prev + [f'{dt.datetime.now():%m-%d %H:%M} {ev} {why} sid={sid[:8]} -> {outcome}']) + '\n')
    except Exception:
        pass


def breakpoint_write(sid, tp, ev, why):
    if not sid or not os.path.isdir(lines_dir()):
        return 'skip: no sid/lines dir'
    allp = user_prompts(sid)
    src = ''
    if not allp and tp:  # Desktop Code sessions: no history.jsonl record -> read the transcript
        allp, src = transcript_prompts(tp), '+tp'
    if not allp:
        return 'skip: no prompts in history'  # empty session: nothing worth keeping
    claim = claimed_line(tp) if tp else None
    path = resolve(claim) if claim else None
    how = 'claim'
    if not path:
        path, how = guess_line(allp[:5]), 'auto'
    title = None
    if not path:
        path, how = os.path.join(lines_dir(), '_未认领.md'), 'unrouted'
        title = '未认领断点（关键词认不出是哪条线；认得出就搬过去，并把关键词补进该线 aliases）'
    said = '／'.join(f'「{p}」' for p in allp[-3:])
    tail = last_assistant_text(tp) if tp else ''
    tag = '（自动认线）' if how == 'auto' else ''
    entry = (f'<!-- sid:{sid} -->\n- **{dt.datetime.now():%m-%d %H:%M}** [{ev}{":" + why if why else ""}]{tag} '
             f'用户说：{said}' + (f'\n  助手末段：「{tail}」' if tail else '') + '\n')
    upsert(path, sid, entry, title)
    try:
        cmd_desk(quiet=True)
    except SystemExit:
        pass
    return f'{how}:{os.path.splitext(os.path.basename(path))[0]}{src}'


# ---------------- self-check ----------------
def cmd_test():
    global MEM, HISTORY
    root = tempfile.mkdtemp()
    MEM, HISTORY = os.path.join(root, 'memory'), os.path.join(root, 'history.jsonl')
    L = os.path.join(MEM, 'lines')
    write(os.path.join(L, '示例线.md'), '---\nline: 示例线\nstatus: 🟡\nupdated: 2026-09-28\nbreakpoint: 待裁\naliases: demo,示例\n---\n# 示例线\n\n## 现况\n旧\n\n## 未整理\n')
    write(os.path.join(L, '_等点名.md'), '## 等点名\n- x\n')
    tr = os.path.join(root, 't.jsonl')
    write(tr, json.dumps({'message': {'role': 'assistant', 'content': [{'type': 'tool_use', 'name': 'Skill', 'input': {'skill': CLAIM_SKILL, 'args': 'demo'}}]}}, ensure_ascii=False) + '\n'
          + json.dumps({'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': '示例脚本改完了，等用户看结果。' * 8}]}}, ensure_ascii=False) + '\n')
    write(HISTORY, ''.join(json.dumps({'display': f'第{i}句', 'sessionId': 'abcdef1234'}, ensure_ascii=False) + '\n' for i in range(5)))

    def hook(payload):
        sys.stdin = __import__('io').StringIO(json.dumps(payload))
        cmd_breakpoint()

    # 1 claimed via Skill args alias -> line file; PreCompact then SessionEnd = one entry
    hook({'session_id': 'abcdef1234', 'transcript_path': tr, 'hook_event_name': 'PreCompact', 'trigger': 'auto'})
    hook({'session_id': 'abcdef1234', 'transcript_path': tr, 'hook_event_name': 'SessionEnd', 'reason': 'clear'})
    t = read(os.path.join(L, '示例线.md'))
    assert t.count('<!-- sid:abcdef1234 -->') == 1 and '第4句' in t and '第1句' not in t and 'SessionEnd:clear' in t, t
    assert '示例脚本改完了' in t
    # 2 unclaimed -> _未认领, capped at KEEP
    write(HISTORY, ''.join(json.dumps({'display': 'hi', 'sessionId': f's{i:09d}'}) + '\n' for i in range(8)))
    for i in range(8):
        hook({'session_id': f's{i:09d}', 'transcript_path': os.path.join(root, 'missing.jsonl'), 'hook_event_name': 'SessionEnd'})
    u = read(os.path.join(L, '_未认领.md'))
    assert len(entries(u[u.index('## 未整理'):])) == KEEP, u
    assert os.path.exists(os.path.join(MEM, 'archive', 'lines', '_未认领.md'))
    # 3 missing transcript / empty payload must not raise
    hook({'hook_event_name': 'SessionEnd'})
    hook({'session_id': 'nohistory', 'hook_event_name': 'SessionEnd'})
    # 4 desk generated with unsorted counts; broken frontmatter -> desk refuses loudly
    a = read(os.path.join(MEM, 'ACTIVE.md'))
    assert '未整理1条' in a and '未认领断点5条' in a, a
    write(os.path.join(L, '坏档.md'), '# no frontmatter\n')
    try:
        cmd_desk(); raise AssertionError('desk accepted broken frontmatter')
    except SystemExit as e:
        assert '坏档' in str(e)
    os.remove(os.path.join(L, '坏档.md'))
    # 6 unclaimed but prompt names a line keyword -> routed there, tagged 自动认线; Stop repeats upsert
    write(HISTORY, json.dumps({'display': '帮我改一下示例第三页', 'sessionId': 'autoroute1'}, ensure_ascii=False) + '\n')
    for _ in range(2):
        hook({'session_id': 'autoroute1', 'transcript_path': os.path.join(root, 'missing.jsonl'), 'hook_event_name': 'Stop'})
    t = read(os.path.join(L, '示例线.md'))
    assert t.count('<!-- sid:autoroute1 -->') == 1 and '自动认线' in t, t
    assert 'sid=autorout -> auto:示例线' in read(os.path.join(L, '.hooklog'))
    # 7 Desktop session: history has no record -> transcript prompts used (tool_result/sidechain/meta ignored)
    td = os.path.join(root, 'desk.jsonl')
    recs = [{'type': 'user', 'message': {'role': 'user', 'content': '帮我改示例封面'}},
            {'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'x'}]}},
            {'type': 'user', 'isMeta': True, 'message': {'role': 'user', 'content': 'Base directory for this skill'}},
            {'type': 'user', 'isSidechain': True, 'message': {'role': 'user', 'content': '子代理的话'}}]
    write(td, ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in recs))
    assert transcript_prompts(td) == ['帮我改示例封面'], transcript_prompts(td)
    hook({'session_id': 'desktop001', 'transcript_path': td, 'hook_event_name': 'Stop'})
    assert 'sid=desktop0 -> auto:示例线+tp' in read(os.path.join(L, '.hooklog'))
    # 7b Desktop glues a system-reminder in front of the first prompt: strip it, keep the prompt; compaction summaries are not the user
    recs = [{'type': 'user', 'message': {'role': 'user', 'content': '<system-reminder>\n注入\n</system-reminder>\n示例封面换颜色'}},
            {'type': 'user', 'isCompactSummary': True, 'message': {'role': 'user', 'content': 'This session is being continued from a previous conversation that ran out of context.'}},
            {'type': 'user', 'message': {'role': 'user', 'content': '继续'}}]
    write(td, ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in recs))
    assert transcript_prompts(td) == ['示例封面换颜色', '继续'], transcript_prompts(td)
    # 7c only a real claim counts: example markers in prose, in file dumps, or naming no existing line must not displace it
    write(os.path.join(L, '另一线.md'), '---\nline: 另一线\nstatus: 🟡\nupdated: 2026-09-28\nbreakpoint: x\n---\n## 现况\n')
    res = lambda s: {'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': s}]}}
    recs = [res([{'type': 'text', 'text': '<persisted-output>\nPreview:\n[[claim:示例线]]\n---\nline: 示例线'}]),
            {'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': '[[claim:另一线]]'}]}},
            {'type': 'user', 'message': {'role': 'user', 'content': '文档里写着 [[claim:另一线]]'}},
            ['[[claim:x]]'], {'message': '[[claim:x]]'}, res([{'type': 'text', 'text': None}, {'type': 'text', 'text': '[[claim:无]]'}]),
            res("12\tassert out.startswith('[[claim:另一线]]')"), res('[[claim:某条线]]'),
            {'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'tool_use', 'name': 'Skill', 'input': {'skill': CLAIM_SKILL, 'args': '没有这条线'}}]}}]
    write(td, ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in recs))
    assert claimed_line(td) == '示例线', claimed_line(td)
    write(td, ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in recs + [res('[[claim:另一线]]\n---')]))
    assert claimed_line(td) == '另一线', claimed_line(td)  # a later real claim still wins
    os.remove(os.path.join(L, '另一线.md'))
    # 5 tidy archives 未整理; put replaces section
    cmd_tidy('示例线', '新断点', '🟢')
    t = read(os.path.join(L, '示例线.md'))
    assert 'breakpoint: 新断点' in t and 'status: 🟢' in t and 'sid:abcdef1234' not in t
    sys.stdin = __import__('io').StringIO('新现况\n')
    cmd_put('示例', '现况')
    t = read(os.path.join(L, '示例线.md'))
    assert '新现况' in t and '\n旧\n' not in t, t
    # 6 fingerprint: right fp writes; stale fp refused, file byte-identical; claim-side fps match
    good = fp('新现况')
    sys.stdin = __import__('io').StringIO('别的窗口写的\n')
    cmd_put('示例', '现况', good)
    before = read(os.path.join(L, '示例线.md'))
    sys.stdin = __import__('io').StringIO('拿旧指纹盖\n')
    try:
        cmd_put('示例', '现况', good); raise AssertionError('stale fp accepted')
    except SystemExit as e:
        assert '拒写' in str(e)
    assert read(os.path.join(L, '示例线.md')) == before
    assert fps(parse(before)[2]) == f'现况={fp("别的窗口写的")}', fps(parse(before)[2])
    # 7 empty stdin (blank, or only a BOM) or Chinese mangled to '?' is refused and the file stays byte-identical
    before = read(os.path.join(L, '示例线.md'))
    for blank in ('', ' \n\n', '\ufeff\n', '- ??????\n', '- ? a.py ? b.py\n'):
        sys.stdin = __import__('io').StringIO(blank)
        try:
            cmd_put('示例', '现况')
        except SystemExit as e:
            assert '拒写' in str(e)
        else:
            raise AssertionError(f'bad stdin accepted: {blank!r}')
        assert read(os.path.join(L, '示例线.md')) == before
    # 8 --fp on a section that is gone, --fp=X and a missing value are refused too
    sys.stdin = __import__('io').StringIO('新内容\n')
    for bad in (lambda: cmd_put('示例', '没有这一节', 'deadbeef'), lambda: put_args(['--fp=deadbeef']), lambda: put_args(['--fp'])):
        try:
            bad()
        except SystemExit as e:
            assert '拒写' in str(e)
        else:
            raise AssertionError('bad --fp accepted')
    assert read(os.path.join(L, '示例线.md')) == before and put_args([]) is None and put_args(['--fp', 'x']) == 'x'
    print('line.py self-check OK', root)


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'breakpoint':  # hook mode: never fail the session
        try:
            cmd_breakpoint()
        except Exception as e:
            try:
                log = os.path.join(lines_dir(), '.hooklog')
                write(log, (read(log) if os.path.exists(log) else '') + f'ERROR[H01] {type(e).__name__}: {e}\n')
            except Exception:
                pass
        print('{}')
        return
    {'desk': lambda: cmd_desk(argv[2] if len(argv) > 2 else None),
     'claim': lambda: cmd_claim(argv[2]),
     'show': lambda: cmd_claim(argv[2], mark=False),
     'put': lambda: cmd_put(argv[2], argv[3], put_args(argv[4:])),
     'tidy': lambda: cmd_tidy(argv[2], argv[3], argv[4] if len(argv) > 4 else None),
     'test': cmd_test}.get(cmd, lambda: print(__doc__))()


if __name__ == '__main__':
    main(sys.argv)
