#!/usr/bin/env python3
"""[T01] Rename the shipped skills to names you chose, everywhere they are referenced.

  python tools/rename.py            dry run: show what would change
  python tools/rename.py --apply    do it
  python tools/rename.py --selftest rename a copy forward and back, prove nothing else moved

Reads names.json (next to the skills/ folder). Keys are the factory names and never change;
"name" is the slash name you want (lowercase letters, digits, hyphens), "nicknames" are spoken
aliases added to the skill's trigger description. State of what is currently applied is kept in
.names-applied.json, so you can rename again later, or set a name back to its key to undo.
"""
import hashlib, json, os, re, shutil, sys, tempfile

NAME_OK = re.compile(r'^[a-z0-9][a-z0-9-]{0,40}$')
MARK = re.compile(r'【别名：[^】]*】')
EXTS = {'.md', '.json', '.py', '.ps1', '.txt'}


def root_dir():
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def scope_files(root, keys):
    out = []
    for sub in ('hooks', 'ops', 'agents'):
        for d, _, fs in os.walk(os.path.join(root, sub)):
            out += [os.path.join(d, f) for f in fs if os.path.splitext(f)[1] in EXTS]
    for f in ('CLAUDE.md', 'CLAUDE.snippet.md'):
        if os.path.isfile(os.path.join(root, f)):
            out.append(os.path.join(root, f))
    for k in keys:
        for d, _, fs in os.walk(os.path.join(root, 'skills', k)):
            out += [os.path.join(d, f) for f in fs if os.path.splitext(f)[1] in EXTS]
    return out


def sub_name(text, cur, new, key):
    e = re.escape(cur)
    pairs = [
        (r'(?<![\w/.~\-])/' + e + r'(?![\w\-./])', '/' + new),        # slash command
        (r'(skills[\\/]+)' + e + r'(?![\w\-])', r'\1' + new),          # skills/<name> paths
        (r'`' + e + r'`', '`' + new + '`'),                            # `name`
        (r"(?m)^name: " + e + r"(?=\r?$)", 'name: ' + new),                   # frontmatter
        (r"(?m)^CLAIM_SKILL = '" + e + r"'", "CLAIM_SKILL = '" + new + "'"),
    ]
    for rx, rep in pairs:
        text = re.sub(rx, rep, text)
    return text


def set_nicknames(text, nicks):
    crlf = '\r\n' in text  # a Windows checkout may have CRLF; keep whatever the file uses
    out = _set_nicknames(text.replace('\r\n', '\n'), nicks)
    return out.replace('\n', '\r\n') if crlf else out


def _set_nicknames(text, nicks):
    text = re.sub(r'\n  (?=\n)', '', MARK.sub('', text))  # drop the folded-description line the tag may leave empty
    if not nicks:
        return text
    tag = '【别名：' + '、'.join(nicks) + '】'
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if not m:
        return text
    fm = m.group(1)
    lines = fm.split('\n')
    for i, l in enumerate(lines):
        if l.startswith('description:'):
            if l.rstrip().endswith(('>-', '>', '|')) or l.strip() == 'description:':
                j = i + 1
                while j < len(lines) and (lines[j].startswith(' ') or not lines[j].strip()):
                    j += 1
                lines.insert(j, '  ' + tag)
            else:
                lines[i] = l.rstrip() + tag
            break
    return '---\n' + '\n'.join(lines) + '\n---\n' + text[m.end():]


def plan(root, names, applied):
    errs, todo = [], []
    keys = list(names)
    for k, v in names.items():
        new, cur = v.get('name', k), applied.get(k, {}).get('name', k)
        nick, cnick = v.get('nicknames', []), applied.get(k, {}).get('nicknames', [])
        if not NAME_OK.match(new):
            errs.append(f'{k}: 名字 {new!r} 不合规（只能小写字母、数字、连字符，字母数字开头）')
        if new != cur or nick != cnick:
            todo.append((k, cur, new, nick))
    newnames = [v.get('name', k) for k, v in names.items()]
    for n in set(newnames):
        if newnames.count(n) > 1:
            errs.append(f'重名：{n}')
    return keys, todo, errs


def run(root, apply):
    names = json.load(open(os.path.join(root, 'names.json'), encoding='utf-8'))['skills']
    sp = os.path.join(root, '.names-applied.json')
    applied = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
    keys, todo, errs = plan(root, names, applied)
    if not errs:  # a new name must not already mean something else (e.g. line.py's subcommands `tidy`, `put`, `desk`)
        cd = [applied.get(k, {}).get('name', k) for k in keys]
        blob = '\n'.join(open(f, encoding='utf-8').read() for f in scope_files(root, cd))
        for k, cur, new, nick in todo:
            if new not in (cur, k) and (re.search(r'(?<![\w/.~\-])/' + re.escape(new) + r'(?![\w\-./])', blob) or '`' + new + '`' in blob):
                errs.append(f'{k}: 名字 {new!r} 已被别处占用（如 line.py 的子命令），换一个')
    if errs:
        print('不能执行：\n  ' + '\n  '.join(errs))
        return 1
    if not todo:
        print('没有要改的（names.json 与已应用状态一致）')
        return 0
    # skill dir currently carrying each key's content
    curdir = {k: applied.get(k, {}).get('name', k) for k in keys}
    for k, cur, new, nick in todo:
        print(f'{k}: {cur} → {new}' + (f'  别名 {nick}' if nick else ''))
    if not apply:
        print('（只是预览；确认后加 --apply）')
        return 0
    # 1. text first (while dirs still carry the current names), 2. then dirs
    for k, cur, new, nick in todo:
        if cur != new:
            for f in scope_files(root, [curdir[x] for x in keys]):
                t = open(f, encoding='utf-8', newline='').read()
                t2 = sub_name(t, cur, new, k)
                if t2 != t:
                    open(f, 'w', encoding='utf-8', newline='').write(t2)
    for k, cur, new, nick in todo:
        if cur != new:
            src, dst = os.path.join(root, 'skills', cur), os.path.join(root, 'skills', new)
            if os.path.isdir(src):
                os.rename(src, dst)
            else:
                print(f'  ! 找不到 skills/{cur}，只改了引用')
        curdir[k] = new
        sm = os.path.join(root, 'skills', new, 'SKILL.md')
        if os.path.isfile(sm):
            t = open(sm, encoding='utf-8', newline='').read()
            t2 = set_nicknames(t, nick)
            if t2 != t:
                open(sm, 'w', encoding='utf-8', newline='').write(t2)
        applied[k] = {'name': new, 'nicknames': nick}
    json.dump(applied, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('完成。新开一个对话让改动生效；改名只影响名字，原功能不变。')
    return 0


def digest(root):
    h = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            if f == '.names-applied.json' or '__pycache__' in d:
                continue
            rel = os.path.relpath(p, root)
            h[rel] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    return h


def copy_core(src, dst):
    """Copy only the framework's own parts: in an installed ~/.claude the rest is private (projects/ holds every conversation)."""
    keys = json.load(open(os.path.join(src, 'names.json'), encoding='utf-8'))['skills']
    os.makedirs(dst)
    for rel in ['hooks', 'ops', 'agents', 'tools'] + [os.path.join('skills', k) for k in keys]:
        if os.path.isdir(os.path.join(src, rel)):
            shutil.copytree(os.path.join(src, rel), os.path.join(dst, rel), ignore=shutil.ignore_patterns('__pycache__', 'outdate'),
                            copy_function=shutil.copyfile)  # copyfile drops the read-only bit, so cleanup always works
    for f in ('names.json', 'CLAUDE.snippet.md'):  # not CLAUDE.md: the user's own words there can trip the checks
        if os.path.isfile(os.path.join(src, f)):
            shutil.copyfile(os.path.join(src, f), os.path.join(dst, f))


def selftest():
    if os.path.exists(os.path.join(root_dir(), '.names-applied.json')):
        raise SystemExit('这一份已经改过名，自检不适用。请到下载解压出来的 core/ 里跑：python tools/rename.py --selftest')
    selftest_once(False)
    selftest_once(True)  # a Windows git checkout turns every text file into CRLF
    print('rename.py selftest OK')


def selftest_once(crlf):
    tmp = tempfile.mkdtemp()
    try:
        selftest_in(os.path.join(tmp, 'c'), crlf)
    finally:  # a failed run must not leave a copy behind
        shutil.rmtree(tmp, ignore_errors=True)


def selftest_in(root, crlf):
    import subprocess
    copy_core(root_dir(), root)
    if crlf:
        for d, _, fs in os.walk(root):
            for f in fs:
                if os.path.splitext(f)[1] in EXTS:
                    fp = os.path.join(d, f)
                    b = open(fp, 'rb').read()
                    open(fp, 'wb').write(b.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
    before = digest(root)
    skills = ['s%02d' % i for i in range(1, 13)]
    names = json.load(open(os.path.join(root, 'names.json'), encoding='utf-8'))
    assert list(names['skills']) == skills, 'names.json keys must be the factory numbers'

    def save():
        json.dump(names, open(os.path.join(root, 'names.json'), 'w', encoding='utf-8'), ensure_ascii=False)

    def rd(*parts):
        return open(os.path.join(root, *parts), encoding='utf-8').read()

    names['skills']['s01'] = {'name': 'go', 'nicknames': ['进线', '开工']}
    names['skills']['s02'] = {'name': 'tidy', 'nicknames': []}  # taken: line.py has a `tidy` subcommand
    names['skills']['s06'] = {'name': 'audit', 'nicknames': []}
    names['skills']['s08'] = {'name': 's08', 'nicknames': ['交两版']}  # folded (>-) description
    names['skills']['s09'] = {'name': 'name-it', 'nicknames': []}
    save()
    assert run(root, True) == 1, 'a name already used elsewhere must be rejected'
    names['skills']['s02']['name'] = 'wrap'
    save()
    assert run(root, True) == 0
    for d in ('go', 'wrap', 'audit', 'name-it', 'fk'):  # fk = S10's factory preset, applied in the same run
        assert os.path.isdir(os.path.join(root, 'skills', d)), d
    for d in ('s01', 's02', 's06', 's09', 's10'):
        assert not os.path.exists(os.path.join(root, 'skills', d)), d
    cur = ['go', 'wrap', 's03', 's04', 's05', 'audit', 's07', 's08', 'name-it', 'fk', 's11', 's12']
    allt = '\n'.join(open(f, encoding='utf-8').read() for f in scope_files(root, cur))
    assert not re.search(r'(?<![\w/.~\-])/(s01|s02|s06|s09|s10)(?![\w\-./])', allt), 'stale slash command'
    assert "CLAIM_SKILL = 'go'" in allt and 'name: go\n' in rd('skills', 'go', 'SKILL.md')
    assert '【别名：进线、开工】' in rd('skills', 'go', 'SKILL.md')
    assert '【别名：交两版】' in rd('skills', 's08', 'SKILL.md')
    assert '/name-it' in rd('skills', 'wrap', 'SKILL.md'), 'the naming-ask block must follow a renamed onboard'
    for ident, d in (('S01', 'go'), ('S02', 'wrap'), ('S06', 'audit'), ('S09', 'name-it'), ('S10', 'fk')):
        assert '编号 ' + ident in rd('skills', d, 'SKILL.md'), 'factory number must survive renaming: ' + ident
    assert '~/.claude/skills' in allt or '$HOME' in allt  # generic paths untouched
    env = dict(os.environ, PYTHONUTF8='1')
    r = subprocess.run([sys.executable, os.path.join(root, 'hooks', 'line.py'), 'test'], capture_output=True, text=True, encoding='utf-8', env=env)
    assert 'self-check OK' in r.stdout, r.stdout + r.stderr
    assert run(root, True) == 0  # idempotent: nothing left to do
    # round trip: set everything back to factory numbers, every byte must be as shipped
    for k in names['skills']:
        names['skills'][k] = {'name': k, 'nicknames': []}
    save()
    assert run(root, True) == 0
    after = digest(root)
    changed = [k for k in before if before[k] != after.get(k) and k != 'names.json']
    assert not changed and set(after) == set(before), f'round trip drifted: {changed}'
    assert run_bad(root), 'invalid name must be rejected'


def run_bad(root):
    names = json.load(open(os.path.join(root, 'names.json'), encoding='utf-8'))
    names['skills']['s01'] = {'name': 'Bad Name', 'nicknames': []}
    json.dump(names, open(os.path.join(root, 'names.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return run(root, True) == 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--selftest' in sys.argv:
        selftest()
    else:
        sys.exit(run(root_dir(), '--apply' in sys.argv))
