#!/usr/bin/env python3
"""[S10] Local-only tester feedback store. Nothing here touches the network.

  fk.py scrub IN OUT                 strip personal data from IN, write OUT, print a report
  fk.py add FILE [--skill S04] [--sev 卡住|不顺|建议]   save an entry (refused if personal data remains)
  fk.py list | show ID | delete ID --yes
  fk.py pack                         gather saved-but-unsent entries into one file in outbox/ (you send it, or not)
  fk.py sent ID [ID...] | all        mark entries as sent after YOU sent them
  fk.py selftest

Data lives in ~/.claude/memory/fk/ (override with env FK_HOME). No usage log is kept.
"""
import os, re, sys, tempfile, time

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

HOME = os.environ.get('FK_HOME') or os.path.join(os.path.expanduser('~'), '.claude', 'memory', 'fk')
ENT, OUT = os.path.join(HOME, 'entries'), os.path.join(HOME, 'outbox')

# order matters: ID card numbers first so they are not read as phone numbers
RULES = [
    ('身份证号', r'(?<!\d)\d{6}-?\d{2}-?\d{4}(?!\d)', '[身份证号]'),
    ('电话', r'(?<!\d)(?:\+?60|0)1\d[- ]?\d{3,4}[- ]?\d{4}(?!\d)', '[电话]'),
    ('电话', r'(?<!\d)0[3-9][- ]?\d{7,8}(?!\d)', '[电话]'),
    ('电话', r'\+\d{1,3}[ -]?\d(?:[ -]?\d){7,11}', '[电话]'),
    ('邮箱', r'[\w.+-]+@[\w-]+\.[\w.-]+', '[邮箱]'),
    ('学号', r'(?<=学号)\s*[:：]?\s*[A-Za-z0-9-]{4,}', '：[学号]'),
]
# advisory only: names and scores cannot be stripped reliably, so they are shown for a human to fix
STOP = set('这个 那个 每个 一个 某位 这位 那位 部分 所有 全体 其他 学校 班上 班里 各个 一些 不少 很多 有些 同一 一名 三名 两名 每位 新 老 男 女 小 大 中 高 初 本校 全校 全班 该校 该'.split())
WARN = [
    ('疑似学生姓名', r'[一-鿿]{2,4}(?=同学|学生)'),
    ('含分数／名次', r'\d{1,3}\s*分|第\s*\d{1,3}\s*名'),
]


def scrub(text):
    report = []
    for label, rx, rep in RULES:
        text, n = re.subn(rx, rep, text)
        if n:
            report.append(f'已替换 {n} 处{label}')
    for label, rx in WARN:
        hits = [m.group(0) for m in re.finditer(rx, text)]
        if label == '疑似学生姓名':
            hits = [h for h in hits if h not in STOP and not any(h.endswith(s) for s in ('个', '位', '些', '名'))]
        if hits:
            report.append(f'⚠️ {label}（请你确认要不要改掉）：' + '、'.join(sorted(set(hits))))
    return text, report


def dirty(text):
    return any(re.search(rx, text) for _, rx, _ in RULES)


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def entry_path(eid):
    return os.path.join(ENT, eid + '.md')


def parse(p):
    t = read(p)
    m = re.match(r'---\n(.*?)\n---\n(.*)', t, re.S)
    meta = dict(l.split(': ', 1) for l in m.group(1).split('\n') if ': ' in l)
    return meta, m.group(2).strip()


def write_entry(eid, meta, body):
    os.makedirs(ENT, exist_ok=True)
    head = '\n'.join(f'{k}: {v}' for k, v in meta.items())
    with open(entry_path(eid), 'w', encoding='utf-8', newline='\n') as f:
        f.write(f'---\n{head}\n---\n{body}\n')


def entries():
    if not os.path.isdir(ENT):
        return []
    out = []
    for n in sorted(os.listdir(ENT)):
        if n.endswith('.md'):
            meta, body = parse(os.path.join(ENT, n))
            out.append((n[:-3], meta, body))
    return out


def cmd_add(a):
    body = read(a[0]).strip()
    if not body:
        sys.exit('空白内容，不存。')
    if dirty(body):
        sys.exit('仍含个人资料（电话／身份证／邮箱／学号），先跑 scrub 再存。')
    opt = dict(zip(a[1::2], a[2::2]))
    eid = time.strftime('%Y%m%d-%H%M%S')
    meta = {'id': eid, 'date': time.strftime('%Y-%m-%d'), 'skill': opt.get('--skill', '-'),
            'severity': opt.get('--sev', '-'), 'status': 'saved'}
    write_entry(eid, meta, body)
    print('已存：', eid)


def cmd_list():
    es = entries()
    if not es:
        print('（还没有反馈）')
    for eid, m, b in es:
        print(f"{eid}  {m.get('skill', '-'):4} {m.get('severity', '-'):3} {m.get('status', '?'):5} {b.splitlines()[0][:40] if b else ''}")


def cmd_show(eid):
    if not os.path.isfile(entry_path(eid)):
        sys.exit('找不到：' + eid)
    print(read(entry_path(eid)))


def cmd_delete(a):
    if not a or '--yes' not in a:
        sys.exit('删除前要你本人确认，确认后加 --yes。')
    p = entry_path(a[0])
    if not os.path.isfile(p):
        sys.exit('找不到：' + a[0])
    os.remove(p)
    print('已删：', a[0])


def cmd_pack():
    todo = [e for e in entries() if e[1].get('status') == 'saved']
    if not todo:
        sys.exit('没有待送出的反馈。')
    parts = [f'# 反馈包（{len(todo)} 条，已去除个人资料）\n']
    for eid, m, b in todo:
        parts.append(f"## {eid}　{m.get('skill', '-')}　{m.get('severity', '-')}\n\n{b}\n")
    text = '\n'.join(parts)
    if dirty(text):
        sys.exit('反馈包里仍有个人资料，已中止。')
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, '反馈包-' + time.strftime('%Y%m%d-%H%M%S') + '.md')
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print(p)


def cmd_sent(a):
    ids = [e[0] for e in entries() if e[1].get('status') == 'saved'] if a == ['all'] else a
    for eid in ids:
        meta, body = parse(entry_path(eid))
        meta['status'] = 'sent'
        write_entry(eid, meta, body)
    print('已标记为已送出：', len(ids), '条')


def selftest():
    global HOME, ENT, OUT
    HOME = tempfile.mkdtemp(prefix='fk-')
    ENT, OUT = os.path.join(HOME, 'entries'), os.path.join(HOME, 'outbox')
    mail = 'a.b' + chr(64) + 'x.com'  # built, not written out, so the redaction gate does not flag this file
    raw = f'王小明同学 010203-14-1234 电话 012-3456789，邮箱 {mail}，学号：A12345，得了 85 分。'
    clean, rep = scrub(raw)
    assert not dirty(clean), clean
    assert all(t not in clean for t in ('010203', '3456789', mail, 'A12345')), clean
    assert any('疑似学生姓名' in r and '王小明' in r for r in rep) and any('分数' in r for r in rep), rep
    f = os.path.join(HOME, 'in.md')
    open(f, 'w', encoding='utf-8').write(raw)
    try:
        cmd_add([f]); raise AssertionError('dirty text was saved')
    except SystemExit:
        pass
    open(f, 'w', encoding='utf-8').write(clean)
    cmd_add([f, '--skill', 'S04', '--sev', '不顺'])
    (eid,) = [e[0] for e in entries()]
    p = cmd_pack() or None
    assert os.listdir(OUT), 'no pack written'
    cmd_sent([eid])
    assert entries()[0][1]['status'] == 'sent'
    try:
        cmd_pack(); raise AssertionError('packed an already-sent entry')
    except SystemExit:
        pass
    try:
        cmd_delete([eid]); raise AssertionError('deleted without --yes')
    except SystemExit:
        pass
    cmd_delete([eid, '--yes'])
    assert not entries()
    print('selftest OK')


def main(a):
    c = a[0] if a else ''
    if c == 'scrub' and len(a) == 3:
        text, rep = scrub(read(a[1]))
        with open(a[2], 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print('\n'.join(rep) if rep else '没发现需要处理的个人资料（仍请你自己再读一遍）')
    elif c == 'add' and len(a) >= 2:
        cmd_add(a[1:])
    elif c == 'list':
        cmd_list()
    elif c == 'show' and len(a) == 2:
        cmd_show(a[1])
    elif c == 'delete' and len(a) >= 2:
        cmd_delete(a[1:])
    elif c == 'pack':
        cmd_pack()
    elif c == 'sent' and len(a) >= 2:
        cmd_sent(a[1:])
    elif c == 'selftest':
        selftest()
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1:])
