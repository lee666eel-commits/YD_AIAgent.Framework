#!/usr/bin/env python3
"""[H06] Stop：自动收拾 Claude Code 留下的 git worktree（<仓>/.claude/worktrees/*）。

⚠️ 这一支会删目录，而且不逐次问你。出厂时什么仓都不管，你把仓写进配置，才等于同意。
只有「worktree 越积越多」的人才需要它。

配置：~/.claude/worktree-tidy.json，一份仓的清单（没有这个文件就什么都不做）
  ["~/code/my-project"]

只清一种：登记在册、干净、分支内容已经全在 main 里的 worktree。删目录用的是 git 自己的 `worktree remove`，不加 --force；
git 不肯删的，这里绝不自己动手删。目录清掉后，如果分支叫 worktree-*，再用 `git branch -d` 删分支（没并入的 git 会拒绝）。
其余一律保留：有未提交改动或新档；有没并入 main 的提交；有被 .gitignore 忽略、又不能重新生成的文件（例如 .env）；
有子模块；里面另有一个 git 仓（连 node_modules、venv 里面也查）；有链接目录；有 skip-worktree／assume-unchanged 标记（那种改动
git status 看不到）；合并、rebase、bisect 等进行到一半；有这个 worktree 专属的设定或 refs；detached HEAD；上了锁；本对话正在用；
6 小时内有文件（能重新生成的夹里的不算）或 git 记录动过；任何一条 git 命令失败。不合并、不推送、不碰没有登记的残留目录。
会跟着消失、找不回的：能重新生成的夹（见 REGENERABLE，你手放进去的单个文件也算在内）、这个 worktree 和它的 worktree-* 分支的 reflog、
以及检查完到删除之间那一瞬间才写进去的「被忽略的文件」。
只认主分支叫 main、而且主目录正停在 main 的仓。每小时最多跑一次；清了什么、为什么没清，下一轮结束时告诉你，同一件事不重复说。

  python worktree-tidy.py              hook 模式（stdin＝Stop hook 的 JSON）
  python worktree-tidy.py now [N]      立刻照配置跑一次；N＝闲置小时数（默认 6，0＝不看闲置）。会真的删
  python worktree-tidy.py test         用一次性仓库自检，不碰你的仓
可选部件，默认不接线；接线见 settings.optional.json。
"""
import json, os, re, shutil, stat, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
STAMP, REPORT, SEEN = (os.path.join(HERE, '.worktree-tidy.' + x) for x in ('stamp', 'report', 'seen'))
CONFIG = os.path.join(os.path.expanduser('~'), '.claude', 'worktree-tidy.json')
REGENERABLE = {'node_modules', '__pycache__', '.venv', 'venv', '.pytest_cache', '.mypy_cache'}
HALFWAY = ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'BISECT_LOG', 'rebase-merge', 'rebase-apply', 'sequencer', 'config.worktree')
IDLE_H = 6


class GitError(Exception):
    pass


def git(cwd, *args):
    """-> stdout；失败就抛。showUntrackedFiles 写死：有人在 git 设定里关掉它，新档就看不见了。"""
    r = subprocess.run(['git', '-c', 'status.showUntrackedFiles=all', '-c', 'core.quotepath=off', *args], cwd=cwd,
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))  # 不带这个旗标，Windows 上会弹终端窗口
    if r.returncode:
        raise GitError((r.stderr.strip().splitlines() or ['git 失败'])[-1])
    return r.stdout


def P(p):
    return os.path.normcase(os.path.realpath(p))


def inside(child, parent):
    return P(child) == P(parent) or P(child).startswith(P(parent) + os.sep)


def is_link(p):
    st = os.lstat(p)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & 0x400)  # 0x400＝Windows 的目录联接


def look(path):
    """-> (最近一次改动的时间, 不能清的理由或 None)。能重新生成的夹只查有没有链接和别的仓，不看时间。"""
    newest, why = os.path.getmtime(path), None

    def fail(e):  # 读不到的目录＝不知道里面有什么
        raise e
    for d, ds, fs in os.walk(path, onerror=fail):
        regen = bool(REGENERABLE & set(os.path.relpath(d, path).split(os.sep)))
        if d != path and '.git' in ds + fs:
            why = why or f'里面另有一个 git 仓（{os.path.relpath(d, path)}）'
        for n in ds if regen else ds + fs:
            p = os.path.join(d, n)
            newest = newest if regen else max(newest, os.lstat(p).st_mtime)
        links = [n for n in ds if is_link(os.path.join(d, n))]
        if links:
            why = why or f'里面有链接目录（{os.path.relpath(os.path.join(d, links[0]), path)}）'
        ds[:] = [n for n in ds if n not in links]
    return newest, why


def why_keep(repo, w, idle_h, cwd):
    """-> None（可以清）｜''（保留，不必说）｜一句理由。"""
    path = w['path']
    if w['locked'] or not os.path.isdir(path) or (cwd and inside(cwd, path)):
        return ''
    newest, why = look(path)
    adm = git(path, 'rev-parse', '--absolute-git-dir').strip()
    for p in (adm, os.path.join(adm, 'logs', 'HEAD'), os.path.join(adm, 'index')):
        newest = max(newest, os.path.getmtime(p) if os.path.exists(p) else 0)
    if (time.time() - newest) / 3600 < idle_h:
        return ''
    if not w['branch']:
        return '没有挂在任何分支上（detached HEAD）'
    if why:
        return why
    if any(os.path.exists(os.path.join(adm, x)) for x in HALFWAY) or git(path, 'for-each-ref', 'refs/worktree', 'refs/bisect', 'refs/rewritten'):
        return '有进行到一半的 git 操作，或这个 worktree 专属的设定／refs'
    index = git(path, 'ls-files', '-s', '-v').splitlines()
    if any(l.split()[1] == '160000' for l in index):
        return '有子模块'
    if any(l[0] == 'S' or l[0].islower() for l in index):
        return '有 skip-worktree／assume-unchanged 标记的文件'
    st = git(path, 'status', '--porcelain', '--ignored', '--ignore-submodules=none').splitlines()
    if any(not l.startswith('!! ') for l in st):
        return '有未提交的改动或新档'
    ign = [l[3:] for l in st if not REGENERABLE & set(l[3:].strip('"').rstrip('/').split('/'))]
    if ign:
        return f'有被忽略的文件（{ign[0]} 等 {len(ign)} 项）'
    n = int(git(repo, 'rev-list', '--count', f"main..refs/heads/{w['branch']}"))
    return f'有 {n} 个提交还没并入 main' if n else None


def registered(repo):
    for block in re.split(r'\r?\n\r?\n', git(repo, 'worktree', 'list', '--porcelain')):
        m = re.search(r'^worktree (.+)$', block, re.M)
        if m:
            b = re.search(r'^branch refs/heads/(.+)$', block, re.M)
            yield {'path': m.group(1).strip(), 'branch': b.group(1).strip() if b else None,
                   'locked': bool(re.search(r'^locked', block, re.M))}


def tidy(repo, idle_h, cwd):
    msgs, root = [], os.path.join(repo, '.claude', 'worktrees')
    if git(repo, 'rev-parse', '--abbrev-ref', 'HEAD').strip() != 'main':
        return msgs
    for w in list(registered(repo)):
        if P(w['path']) == P(root) or not inside(w['path'], root):
            continue
        name = f"{os.path.basename(repo)}/{os.path.basename(w['path'])}"
        try:
            why = why_keep(repo, w, idle_h, cwd)
            if why is None:
                git(repo, 'worktree', 'remove', w['path'])
        except (GitError, OSError) as e:
            why = f'git 或系统不肯：{e}'
        if why is None or why.startswith('git 或系统不肯'):  # 动过手：照磁盘上的实况说
            listed = P(w['path']) in {P(x['path']) for x in registered(repo)}
            if not listed and os.path.isdir(w['path']):
                msgs.append(f'⚠️ {name}：只清了一半（多半有程序正开着这个目录）。内容都在 main，剩下的目录请你看过再删')
                continue
        if why:
            msgs.append(f'👀 {name}：{why}，保留')
        if why is not None:
            continue
        msgs.append(f'🧹 {name}：已清理（内容都在 main）')
        if w['branch'].startswith('worktree-'):
            try:
                git(repo, 'branch', '-d', w['branch'])
            except GitError:
                pass  # 例如远端同名分支还落后：留着分支，无害
    return msgs


def run(idle_h, cwd):
    if not os.path.isfile(CONFIG):
        return []
    try:
        with open(CONFIG, encoding='utf-8-sig') as f:
            repos = json.load(f)
        assert isinstance(repos, list) and all(isinstance(r, str) for r in repos), '要写成 ["仓路径", …]'
    except Exception as e:
        return [f'⚠️ worktree-tidy.json 读不懂，这次什么都没做（{e}）']
    msgs = []
    for r in repos:
        repo = os.path.normpath(os.path.expanduser(r))
        try:
            msgs += tidy(repo, idle_h, cwd)
        except (GitError, OSError) as e:
            msgs.append(f'⚠️ {repo}：跳过（{e}）')
    return msgs


def hook():
    try:
        cwd = json.loads(sys.stdin.buffer.read().decode('utf-8-sig')).get('cwd') or os.getcwd()
    except Exception:
        cwd = os.getcwd()
    if os.path.exists(REPORT):  # 上一次后台整理的汇报，这一轮带出来
        with open(REPORT, encoding='utf-8') as f:
            txt = f.read().strip()
        os.remove(REPORT)
        if txt:
            print(json.dumps({'systemMessage': 'worktree-tidy（H06）：' + txt}, ensure_ascii=False))
    if not os.path.isfile(CONFIG) or (os.path.exists(STAMP) and time.time() - os.path.getmtime(STAMP) < 3600):
        return
    open(STAMP, 'w').close()
    # 大目录可能要跑一阵子，分离到后台，不拖住对话
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    subprocess.Popen([sys.executable, os.path.abspath(__file__), 'bg', cwd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=flags, start_new_session=os.name != 'nt')


def background(cwd):
    msgs = run(IDLE_H, cwd)
    seen = open(SEEN, encoding='utf-8').read().splitlines() if os.path.exists(SEEN) else []
    with open(SEEN, 'w', encoding='utf-8') as f:
        f.write('\n'.join(msgs))
    fresh = [m for m in msgs if m not in seen]
    if fresh:
        with open(REPORT, 'a', encoding='utf-8') as f:
            f.write('；'.join(fresh) + '\n')


def selftest():
    global CONFIG, why_keep
    tmp = tempfile.mkdtemp()
    R, S = os.path.join(tmp, 'R'), os.path.join(tmp, 'S')
    wt = lambda n: os.path.join(R, '.claude', 'worktrees', n)

    def put(d, name, text='x'):
        os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
        with open(os.path.join(d, name), 'w') as f:
            f.write(text)

    def init(d):
        os.makedirs(d)
        git(d, 'init', '-q', '-b', 'main')
        git(d, 'config', 'user.email', 'test'); git(d, 'config', 'user.name', 'test')
        put(d, 'base.txt'); put(d, '.gitignore', '.env\nnode_modules/\n.claude/\n')
        git(d, 'add', '-A'); git(d, 'commit', '-qm', 'base')
    init(S); init(R)
    git(R, 'branch', 'old'); git(R, 'commit', '-q', '--allow-empty', '-m', 'two')
    mk = lambda n, *a: git(R, 'worktree', 'add', '-q', *(a or ('-b', 'worktree-' + n)), wt(n))
    for n in ('clean', 'regen', 'mine', 'dirty', 'hiddenuntracked', 'env', 'ahead', 'skip', 'assume', 'locked', 'sub', 'link', 'nested', 'merging', 'refs', 'race', 'orphan'):
        mk(n)
    mk('up'); git(R, 'branch', '-q', '-u', 'old', 'worktree-up')  # 上游落后：-d 会拒绝，-D 不会
    outer = os.path.join(tmp, 'outer'); git(R, 'worktree', 'add', '-q', '-b', 'worktree-outer', outer)
    mk('named', '-b', 'feature/x'); mk('detached', '--detach')
    put(wt('regen'), 'node_modules/x.js')
    put(wt('dirty'), 'base.txt', 'changed'); put(wt('hiddenuntracked'), 'new.txt'); put(wt('env'), '.env')
    git(R, 'config', 'status.showUntrackedFiles', 'no')
    put(wt('ahead'), 'a.txt'); git(wt('ahead'), 'add', '-A'); git(wt('ahead'), 'commit', '-qm', 'a')
    for n, flag in (('skip', '--skip-worktree'), ('assume', '--assume-unchanged')):
        git(wt(n), 'update-index', flag, 'base.txt'); put(wt(n), 'base.txt', 'local edit')
    git(R, 'worktree', 'lock', wt('locked'))
    git(wt('sub'), '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', S, 'sm')
    git(wt('sub'), 'commit', '-qm', 'sm'); git(R, 'merge', '-q', '--ff-only', 'worktree-sub'); put(os.path.join(wt('sub'), 'sm'), '.env')
    put(tmp, 'outside/keep.txt')
    dst, src = os.path.join(wt('link'), 'node_modules', 'scope', 'pkg'), os.path.join(tmp, 'outside')
    os.makedirs(os.path.dirname(dst))
    if os.name == 'nt':
        subprocess.run(['cmd', '/c', 'mklink', '/J', dst, src], check=True, capture_output=True)
    else:
        os.symlink(src, dst)
    git(R, 'clone', '-q', S, os.path.join(wt('nested'), 'node_modules', 'mylib'))
    git(wt('merging'), 'merge', '-q', '-s', 'ours', '--no-commit', 'worktree-ahead'); git(wt('refs'), 'update-ref', 'refs/worktree/x', 'HEAD')
    away = os.path.join(tmp, 'away'); git(R, 'worktree', 'add', '-q', '--detach', away); os.rename(away, away + '2')  # 像拔掉的外接盘
    shutil.rmtree(os.path.join(R, '.git', 'worktrees', 'orphan'))
    git(wt('.'), 'clone', '-q', S, wt('clone'))
    CONFIG = os.path.join(tmp, 'c.json')
    assert run(0, '') == [], '没有配置就什么都不做'
    put(tmp, 'c.json', '{bad'); assert '什么都没做' in run(0, '')[0]
    put(tmp, 'c.json', json.dumps([R]))
    before = set(os.listdir(wt('.')))
    run(6, ''); assert set(os.listdir(wt('.'))) == before, '6 小时内动过的不得清'
    os.rename(os.path.join(R, '.git', 'HEAD'), os.path.join(R, '.git', 'HEAD.x'))
    assert '跳过' in run(0, '')[0] and set(os.listdir(wt('.'))) == before, 'git 失败要保留'
    os.rename(os.path.join(R, '.git', 'HEAD.x'), os.path.join(R, '.git', 'HEAD'))
    git(R, 'checkout', '-q', '-b', 'side'); run(0, ''); git(R, 'checkout', '-q', 'main')
    assert set(os.listdir(wt('.'))) == before, '主目录不在 main 就不动'
    real = why_keep

    def late(repo, w, *a):  # 检查刚过、还没删，就有新档写进来
        r = real(repo, w, *a)
        if r is None and w['path'].endswith('race'):
            put(w['path'], 'late.txt')
        return r
    why_keep = late
    msgs = run(0, wt('mine'))
    why_keep = real
    gone = before - set(os.listdir(wt('.')))
    assert gone == {'clean', 'regen', 'named', 'up'}, (gone, msgs)
    names = git(R, 'branch', '--format=%(refname:short)').split()
    assert 'feature/x' in names and 'worktree-clean' not in names and {'worktree-ahead', 'worktree-up'} <= set(names), names
    left = {os.path.basename(w['path']) for w in registered(R)}
    assert os.path.isdir(outer) and os.path.isfile(os.path.join(wt('race'), 'late.txt')), '根目录以外的、删前才写入的，都不得动'
    assert before - gone - {'orphan', 'clone'} <= left, ('保留的登记也要在', left)
    assert os.path.isfile(os.path.join(tmp, 'outside', 'keep.txt')) and 'away' in git(R, 'worktree', 'list'), '外面的内容与登记不得动'
    assert git(R, 'status', '--porcelain') == '' and len(msgs) == 4 + 13, msgs

    def fix(fn, p, *_):
        os.chmod(p, stat.S_IWRITE); fn(p)
    os.rmdir(dst) if os.name == 'nt' else os.remove(dst)
    shutil.rmtree(tmp, **({'onexc': fix} if sys.version_info >= (3, 12) else {'onerror': fix}))
    print('worktree-tidy selftest OK')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a == ['test']:
        selftest()
    elif a[:1] == ['bg'] and len(a) == 2:
        background(a[1])
    elif a[:1] == ['now']:
        print('\n'.join(run(float(a[1]) if len(a) > 1 else IDLE_H, os.getcwd())) or '（没有要整理的）')
    else:
        try:
            hook()
        except Exception:  # hook 自己坏了，不该影响对话
            pass
