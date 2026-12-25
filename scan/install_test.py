"""Install the core into a throwaway HOME and run the real entry points: python scan/install_test.py"""
import json, os, re, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8')

CORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core')
home = tempfile.mkdtemp(prefix='sbhome_')
cl = os.path.join(home, '.claude')
for sub in ('skills', 'hooks', 'ops', 'agents', 'tools'):
    shutil.copytree(os.path.join(CORE, sub), os.path.join(cl, sub))
shutil.copytree(os.path.join(CORE, 'memory-template'), os.path.join(cl, 'memory'))
env = dict(os.environ, HOME=home, USERPROFILE=home, PYTHONUTF8='1')
for k in ('MEM_DIR', 'ACTIVE_PATH', 'HISTORY_PATH', 'CTB_PROJ_DIR', 'CTB_REPOS'):
    env.pop(k, None)


def run(cmd, stdin=None):
    r = subprocess.run(cmd, input=stdin or '', capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


py = sys.executable
PS = shutil.which('powershell') or shutil.which('pwsh')  # Windows PowerShell 5.1 or PowerShell 7
# Windows: Git only puts Git\cmd on PATH, so look where Claude Code looks; skip WSL's System32 bash
BASH = shutil.which('bash')
if sys.platform == 'win32':
    BASH = next((b for b in (os.path.join(os.environ.get(v, ''), *d, 'Git', 'bin', 'bash.exe')
                             for v, d in (('ProgramFiles', ()), ('LOCALAPPDATA', ('Programs',)))) if os.path.isfile(b)),
                None if 'system32' in (BASH or '').lower() else BASH)
print('platform:', sys.platform, '| powershell:', PS, '| bash:', BASH)
# 1 desk + claim
rc, out = run([py, os.path.join(cl, 'hooks', 'line.py'), 'desk'])
assert rc == 0 and 'lines' in out, out
rc, out = run([py, os.path.join(cl, 'hooks', 'line.py'), 'claim', 'demo'])
assert rc == 0 and out.startswith('[[claim:示例线]]'), out
rc, shown = run([py, os.path.join(cl, 'hooks', 'line.py'), 'show', 'demo'])
assert rc == 0 and '[[claim:' not in shown and shown.splitlines()[-1] == out.splitlines()[-1], shown
print('1 desk/claim/show OK')

# 1b put through a real pipe: right fingerprint writes; empty stdin and a stale fingerprint are refused, file untouched
demo = os.path.join(cl, 'memory', 'lines', '示例线.md')
put = lambda body, *a: run([py, os.path.join(cl, 'hooks', 'line.py'), 'put', 'demo', '待裁', *a], body)
old_fp = re.search(r'待裁=(\w{8})', out.splitlines()[-1]).group(1)
rc, out = put('- 新的待裁\n', '--fp', old_fp)
kept = open(demo, encoding='utf-8').read()
assert rc == 0 and '- 新的待裁' in kept, out
for body, a in (('', ()), ('- 拿旧指纹盖\n', ('--fp', old_fp))):
    rc, out = put(body, *a)
    assert rc != 0 and '拒写' in out and open(demo, encoding='utf-8').read() == kept, (body, rc, out)
print('1b put refuses empty/stale OK')

# 2 load-active emits valid SessionStart JSON containing the desk
rc, out = run([py, os.path.join(cl, 'hooks', 'load-active.py')])
j = json.loads(out)
ctx = j['hookSpecificOutput']['additionalContext']
assert '示例线' in ctx and '桌面' in ctx, ctx
print('2 load-active OK')

# 3 Stop hook auto-routes by alias, appends to the line's 未整理
sid = 'sandbox-0001-aaaa'
hist = os.path.join(cl, 'history.jsonl')
open(hist, 'w', encoding='utf-8').write(json.dumps({'display': '继续做 demo 的第二步', 'sessionId': sid}, ensure_ascii=False) + '\n')
rc, out = run([py, os.path.join(cl, 'hooks', 'line.py'), 'breakpoint'],
              json.dumps({'session_id': sid, 'transcript_path': os.path.join(home, 'none.jsonl'), 'hook_event_name': 'Stop'}))
assert rc == 0 and out.strip() == '{}', out
t = open(os.path.join(cl, 'memory', 'lines', '示例线.md'), encoding='utf-8').read()
assert f'<!-- sid:{sid} -->' in t and '用户说：「继续做 demo 的第二步」' in t, t
print('3 Stop hook auto-route OK')

# 3b a Desktop 'Code' session never writes history.jsonl: the prompt must come from the transcript
tp = os.path.join(home, 'desktop.jsonl')
open(tp, 'w', encoding='utf-8').write(json.dumps({'type': 'user', 'message': {'role': 'user', 'content': '桌面版继续做 demo'}}, ensure_ascii=False) + '\n')
rc, out = run([py, os.path.join(cl, 'hooks', 'line.py'), 'breakpoint'],
              json.dumps({'session_id': 'desktop-0002', 'transcript_path': tp, 'hook_event_name': 'Stop'}))
t = open(os.path.join(cl, 'memory', 'lines', '示例线.md'), encoding='utf-8').read()
assert rc == 0 and '桌面版继续做 demo' in t, (rc, out, t)
print('3b Desktop session auto-route OK')

# 3c the same Stop hook records tool errors; a week later a new chat gets the explain-first note, a resumed one does not
rc, out = run([py, os.path.join(cl, 'hooks', 'error_auto.py'), 'test'])
assert rc == 0 and 'selftest OK' in out, out
with open(tp, 'a', encoding='utf-8') as f:
    f.write(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': 'e1', 'name': 'Bash', 'input': {}}]}}) + '\n')
    f.write(json.dumps({'type': 'user', 'timestamp': '2026-01-02T00:00:00.000Z', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'e1', 'is_error': True, 'content': 'Exit code 127\nbash: foo: command not found'}]}}) + '\n')
run([py, os.path.join(cl, 'hooks', 'line.py'), 'breakpoint'], json.dumps({'session_id': 'desktop-0002', 'transcript_path': tp, 'hook_event_name': 'Stop'}))
assert 'foo: command not found' in open(os.path.join(cl, 'memory', 'error-auto.md'), encoding='utf-8').read()
env.pop('CLAUDE_CODE_ENTRYPOINT', None)
opening = lambda src: json.loads(run([py, os.path.join(cl, 'hooks', 'load-active.py')], json.dumps({'source': src}))[1])['hookSpecificOutput']['additionalContext']
assert '[每周报错判断' not in opening('startup')
st = os.path.join(cl, 'memory', '.error-auto.json')
open(st, 'w').write(json.dumps({'since': '2026-01-01T00:00:00Z'}))
assert '[每周报错判断' not in opening('resume')
o = opening('startup')
assert '第一次' in o and '没选就不要跑' in o and '示例线' in o, o
assert '[每周报错判断' not in opening('startup'), 'asked twice'
p = subprocess.Popen([py, os.path.join(cl, 'hooks', 'load-active.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
assert '示例线' in json.loads(p.stdout.read())['hookSpecificOutput']['additionalContext'], 'a stdin left open must not block the desk'
p.wait(10); p.stdin.close()
print('3c auto error record + weekly note OK')

# 4 harvest.py finds a session under the HOME-derived project dir
proj = os.path.join(cl, 'projects', re.sub(r'[^A-Za-z0-9]', '-', home))
os.makedirs(proj)
with open(os.path.join(proj, 'abcd1234.jsonl'), 'w', encoding='utf-8') as f:
    f.write(json.dumps({'type': 'user', 'message': {'role': 'user', 'content': '帮我写周报'}}, ensure_ascii=False) + '\n')
    f.write(json.dumps({'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': 'result: 周报写好了'}]}}, ensure_ascii=False) + '\n')
rc, out = run([py, os.path.join(cl, 'skills', 's04', 'harvest.py')])
assert rc == 0 and 'sessions=1' in out, out
digest = [l for l in out.splitlines() if l.endswith('.md')][0]
d = open(digest, encoding='utf-8').read()
assert 'result: 周报写好了' in d and '帮我写周报' in d, d
print('4 harvest OK')

# 5 recover/sessions.ps1 lists that session with default (HOME-derived) ProjectDir
if PS:
    rc, out = run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(cl, 'skills', 's05', 'sessions.ps1'), '-Count', '5'])
    assert rc == 0 and 'abcd1234' in out and '帮我写周报' in out, out
    print('5 recover list OK')
else:
    print('5 SKIPPED (no PowerShell)')

# 5b a session started in another folder, whose first prompt sits behind a system-reminder: both S04 and S05 must find it
proj2 = os.path.join(cl, 'projects', 'D--work-demo')
os.makedirs(proj2)
with open(os.path.join(proj2, 'beef5678.jsonl'), 'w', encoding='utf-8') as f:
    for r in ({'type': 'user', 'isCompactSummary': True, 'message': {'role': 'user', 'content': 'This session is being continued from a previous conversation'}},
              {'type': 'user', 'cwd': 'D:\\work\\demo', 'message': {'role': 'user', 'content': '<system-reminder>\nx\n</system-reminder>\n整理清单'}},
              {'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': '理好了'}]}}):
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
rc, out = run([py, os.path.join(cl, 'skills', 's04', 'harvest.py')])
d = open(digest, encoding='utf-8').read()
assert rc == 0 and 'sessions=2' in out and '任务：整理清单' in d and 'D--work-demo' in d, (out, d)
env['CTB_PROJ_DIR'] = os.pathsep.join([proj, proj2])
rc, out = run([py, os.path.join(cl, 'skills', 's04', 'harvest.py')])
assert 'sessions=2' in out, out
env['CTB_PROJ_DIR'] = proj
rc, out = run([py, os.path.join(cl, 'skills', 's04', 'harvest.py')])
assert 'sessions=1' in out, out
del env['CTB_PROJ_DIR']
if PS:
    s05 = [PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(cl, 'skills', 's05', 'sessions.ps1')]
    rc, out = run(s05 + ['-Count', '5'])
    assert rc == 0 and 'beef5678' not in out, out
    rc, out = run(s05 + ['-Count', '5', '-AllProjects'])
    assert rc == 0 and 'abcd1234' in out and '整理清单' in out and "Set-Location -LiteralPath 'D:\\work\\demo'; claude --resume beef5678" in out, out
    md = os.path.join(home, 'export.md')
    rc, out = run(s05 + ['-AllProjects', '-Export', 'beef', '-OutFile', md])
    t = open(md, encoding='utf-8-sig').read()
    assert rc == 0 and '整理清单' in t and 'being continued' not in t, (out, t)
print('5b other project folders OK')

# 6 fb-audit.ps1 on a temp memory dir
m = os.path.join(home, 'automem')
os.makedirs(m)
open(os.path.join(m, 'MEMORY.md'), 'w', encoding='utf-8').write('# idx\n')
open(os.path.join(m, 'feedback_orphan.md'), 'w', encoding='utf-8').write('x\n')
if PS:
    rc, out = run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(cl, 'skills', 's04', 'fb-audit.ps1'), '-m', m])
    assert rc == 0 and 'feedback_orphan' in out, out
    print('6 fb-audit OK')
else:
    print('6 SKIPPED (no PowerShell)')
# 7 the hook wiring snippet is valid JSON, wires all four events to our scripts
snip = json.load(open(os.path.join(CORE, 'settings.snippet.json'), encoding='utf-8'))
assert set(snip['hooks']) == {'SessionStart', 'PreCompact', 'SessionEnd', 'Stop'}, snip.keys()
assert '_说明' not in snip and 'line.py' in json.dumps(snip) and 'load-active.py' in json.dumps(snip)
print('7 settings snippet OK')
# 7b run the snippet's real commands through a shell, the way Claude Code does
if BASH:
    cmds = {e: g['hooks'][0]['command'] for e, groups in snip['hooks'].items() for g in groups[-1:]}
    stop_cmd = snip['hooks']['Stop'][0]['hooks'][0]['command']
    rc, out = run([BASH, '-c', stop_cmd], json.dumps({'session_id': sid, 'transcript_path': os.path.join(home, 'none.jsonl'), 'hook_event_name': 'Stop'}))
    assert rc == 0 and out.strip() == '{}', ('Stop command', rc, out)
    start_cmd = snip['hooks']['SessionStart'][0]['hooks'][1]['command']
    rc, out = run([BASH, '-c', start_cmd])
    assert rc == 0 and '示例线' in json.loads(out)['hookSpecificOutput']['additionalContext'], ('SessionStart command', rc, out)
    print('7b snippet commands run in bash OK')
else:
    print('7b SKIPPED (no bash)')
rc, out = run([py, os.path.join(CORE, 'tools', 'rename.py'), '--selftest'])
assert rc == 0 and 'selftest OK' in out, out
# 8b run from an installed ~/.claude: private folders are never copied, and a failing run leaves no copy behind
shutil.copy(os.path.join(CORE, 'names.json'), cl)
shutil.copytree(os.path.join(cl, 'skills', 's01'), os.path.join(cl, 'skills', 'my-own'))
tmpd = os.path.join(home, 'tmp8')
os.makedirs(tmpd)
probe = ("import sys, os; sys.path.insert(0, sys.argv[1]); import rename; rename.copy_core(sys.argv[2], sys.argv[3]); "
         "print(sorted(os.listdir(sys.argv[3])), sorted(os.listdir(os.path.join(sys.argv[3], 'skills'))))")
rc, out = run([py, '-c', probe, os.path.join(cl, 'tools'), cl, os.path.join(tmpd, 'probe')])
assert rc == 0 and 'names.json' in out and "'projects'" not in out and "'memory'" not in out and 'my-own' not in out, out
shutil.rmtree(os.path.join(tmpd, 'probe'))
env.update(TMPDIR=tmpd, TEMP=tmpd, TMP=tmpd)
left = lambda: [d for d in os.listdir(tmpd) if os.path.isdir(os.path.join(tmpd, d, 'c'))]
rc, out = run([py, os.path.join(cl, 'tools', 'rename.py'), '--selftest'])
assert rc == 0 and 'selftest OK' in out and not left(), (out, left())
os.rename(os.path.join(cl, 'hooks', 'line.py'), os.path.join(cl, 'hooks', 'line.off'))  # make the selftest fail midway
rc, out = run([py, os.path.join(cl, 'tools', 'rename.py'), '--selftest'])
assert rc != 0 and not left(), (rc, out, left())
os.rename(os.path.join(cl, 'hooks', 'line.off'), os.path.join(cl, 'hooks', 'line.py'))
open(os.path.join(cl, '.names-applied.json'), 'w').write('{}')
rc, out = run([py, os.path.join(cl, 'tools', 'rename.py'), '--selftest'])
assert rc != 0 and 'core' in out and not left(), (rc, out)
os.remove(os.path.join(cl, '.names-applied.json'))
for k in ('TMPDIR', 'TEMP', 'TMP'):
    env.pop(k)
    if k in os.environ:
        env[k] = os.environ[k]
print('8 rename tool OK')
# 9 numbering: every skill dir is a factory number, carries its own number line, and (except the naming tool) the naming-ask block
names = json.load(open(os.path.join(CORE, 'names.json'), encoding='utf-8'))['skills']
dirs = sorted(d for d in os.listdir(os.path.join(CORE, 'skills')))
assert dirs == sorted(names) and all(re.fullmatch(r's\d\d', d) for d in dirs), (dirs, list(names))
for d in dirs:
    body = open(os.path.join(CORE, 'skills', d, 'SKILL.md'), encoding='utf-8').read()
    ident = 'S' + d[1:]
    assert f'编号 {ident}' in body, d
    assert d == 's09' or '命名询问' in body, f'{d} lacks the naming-ask block'
print('9 numbering OK')
# 10 S10 feedback: its own selftest, then the factory preset name 'fk' really takes effect after rename --apply
rc, out = run([py, os.path.join(CORE, 'skills', 's10', 'fk.py'), 'selftest'])
assert rc == 0 and 'selftest OK' in out, out
c2 = os.path.join(home, 'core2')
shutil.copytree(CORE, c2)
rc, out = run([py, os.path.join(c2, 'tools', 'rename.py'), '--apply'])
assert rc == 0, out
fkmd = os.path.join(c2, 'skills', 'fk', 'SKILL.md')
assert os.path.isfile(fkmd) and not os.path.isdir(os.path.join(c2, 'skills', 's10')), 'rename --apply did not turn s10 into fk'
assert re.search(r'(?m)^name: fk\r?$', open(fkmd, encoding='utf-8').read()), 'frontmatter name not fk'
rc, out = run([py, os.path.join(c2, 'skills', 'fk', 'fk.py'), 'selftest'])
assert rc == 0 and 'selftest OK' in out, out
print('10 fk selftest + preset name OK')
# 10b S12 talk: selftest only (never opens a window)
rc, out = run([py, os.path.join(cl, 'skills', 's12', 'talk.py'), '--test'])
assert rc == 0 and 'selftest OK' in out, out
print('10b talk selftest OK')
# 11 optional parts: selftests, then the shipped wiring for real (one input that must fire, one that must not)
opt = json.load(open(os.path.join(CORE, 'settings.optional.json'), encoding='utf-8'))
assert set(opt) == {'hooks', 'statusLine'} and set(opt['hooks']) == {'PreToolUse', 'UserPromptSubmit', 'Stop'}, opt.keys()
assert 'worktree-tidy' not in json.dumps(snip) and 'statusLine' not in snip, 'optional parts must stay out of the default wiring'
for rel in ('hooks/memory-status-guard.py', 'hooks/extract-session-log.py', 'hooks/afk-tidy.py', 'hooks/worktree-tidy.py', 'tools/statusline.py'):
    rc, out = run([py, os.path.join(cl, *rel.split('/')), 'test'])
    assert rc == 0 and 'selftest OK' in out, (rel, out)
print('11 optional parts selftest OK')
if BASH:
    cmd = lambda ev, i=0: opt['hooks'][ev][i]['hooks'][0]['command']
    fire = lambda c, d: run([BASH, '-c', c], json.dumps(d, ensure_ascii=False))
    edit = lambda text: {'tool_name': 'Edit', 'tool_input': {'file_path': os.path.join(cl, 'memory', 'error-log.md'), 'new_string': text}}
    for c, yes, no in ((cmd('PreToolUse'), edit('状态：已完成'), edit('待验证')),
                       (cmd('UserPromptSubmit'), {'prompt': '我先走了'}, {'prompt': '帮我改通告'})):
        rc, out = fire(c, yes)
        assert rc == 0 and json.loads(out)['hookSpecificOutput']['additionalContext'], (c, rc, out)
        rc, out = fire(c, no)
        assert rc == 0 and out.strip() == '', (c, rc, out)
    tp2 = os.path.join(home, 'log.jsonl')
    open(tp2, 'w', encoding='utf-8').write(json.dumps({'type': 'assistant', 'timestamp': '2026-01-02T03:04:05Z', 'message': {'content': [{'type': 'text', 'text': '写好了'}]}}, ensure_ascii=False) + '\n')
    rc, out = fire(cmd('Stop'), {'session_id': 'log-0003', 'transcript_path': tp2})
    logs = os.listdir(os.path.join(cl, 'session-logs'))
    assert rc == 0 and len(logs) == 1 and '写好了' in open(os.path.join(cl, 'session-logs', logs[0]), encoding='utf-8').read(), (rc, out, logs)
    rc, out = fire(cmd('Stop', 1), {'cwd': home})  # no worktree-tidy.json: must stay inert
    assert rc == 0 and out.strip() == '' and not os.path.exists(os.path.join(cl, 'hooks', '.worktree-tidy.stamp')), (rc, out)
    rc, out = fire(opt['statusLine']['command'], {'model': {'display_name': '测试'}})
    assert rc == 0 and out.strip() == '🤖 测试', (rc, out)
    print('11b optional wiring runs in bash OK')
else:
    print('11b SKIPPED (no bash)')
shutil.rmtree(home, ignore_errors=True)
if sys.platform == 'win32' and not BASH:
    sys.exit('NOT OK: 找不到 Git Bash，hook 在 Windows 上不会生效。请先装 Git for Windows。')
print('ALL OK')
