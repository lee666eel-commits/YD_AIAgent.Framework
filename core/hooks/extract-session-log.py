#!/usr/bin/env python3
"""[H04] Stop：每轮结束，把本对话里助手说的话存成一份可读的 Markdown。

位置：~/.claude/session-logs/<开始日期>-<对话编号前 8 位>.md（想换地方，设环境变量 SESSION_LOG_DIR）。
一个对话一份，每轮从对话原始记录重新生成，所以不会重复，也不用记「上次写到哪」。时间用你电脑的时区。
只收助手的文字，不收你的话、工具输出和子代理。存的是明文：对话里提过的私事会留在里面，
别把这个夹放进会公开或会分享的仓库。不会自动清理，不要了自己删。

  python extract-session-log.py test   自检
可选部件，默认不接线；接线见 settings.optional.json。
"""
import datetime, json, os, sys, tempfile

# ponytail: 每轮重读整份记录，特别长的对话会慢；真慢了再改成记住读到第几字节
OUT = os.environ.get('SESSION_LOG_DIR') or os.path.join(os.path.expanduser('~'), '.claude', 'session-logs')


def texts(path):
    """-> [(本地时间, 文字)]"""
    res = []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                e = json.loads(line)
                if e.get('type') != 'assistant' or e.get('isSidechain'):
                    continue
                c = e['message']['content']
                t = c if isinstance(c, str) else ''.join(b.get('text', '') for b in c if b.get('type') == 'text')
                when = datetime.datetime.fromisoformat(e['timestamp'].replace('Z', '+00:00')).astimezone()
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # 半截的行、没有时间的行
            if t.strip():
                res.append((when, t.strip()))
    return res


def save(d, out=OUT):
    sid, path = d.get('session_id'), d.get('transcript_path')
    if not sid or not path or not os.path.isfile(path):
        return None
    items = texts(path)
    last = str(d.get('last_assistant_message') or '').strip()
    if last and (not items or items[-1][1] != last):  # 原始记录是异步写的，最后一句可能还没落盘
        items.append((datetime.datetime.now().astimezone(), last))
    if not items:
        return None
    os.makedirs(out, exist_ok=True)
    dest = os.path.join(out, f'{items[0][0]:%Y-%m-%d}-{sid[:8]}.md')
    body = f'# 对话记录 {sid}\n\n' + '\n'.join(f'## {w:%Y-%m-%d %H:%M}\n\n{t}\n\n---\n' for w, t in items)
    fd, tmp = tempfile.mkstemp(dir=out, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    os.replace(tmp, dest)
    return dest


def selftest():
    with tempfile.TemporaryDirectory() as t:
        tp, out = os.path.join(t, 's.jsonl'), os.path.join(t, 'logs')
        row = lambda typ, text, **k: json.dumps({'type': typ, 'timestamp': '2026-01-02T03:04:05.000Z', 'message': {
            'content': [{'type': 'text', 'text': text}]}, **k}, ensure_ascii=False) + '\n'
        with open(tp, 'w', encoding='utf-8') as f:
            f.write(row('user', '我的话') + row('assistant', '第一句') + row('assistant', '子代理的话', isSidechain=True) + '{半截')
        d = {'session_id': 'abcdefgh-1', 'transcript_path': tp, 'last_assistant_message': '还没落盘的一句'}
        p = save(d, out)
        assert save(d, out) == p and os.listdir(out) == [os.path.basename(p)], '重跑应写回同一份'
        s = open(p, encoding='utf-8').read()
        assert s.count('第一句') == 1 and s.count('还没落盘的一句') == 1, s
        assert '我的话' not in s and '子代理' not in s, s
        assert save({'session_id': 'x', 'transcript_path': os.path.join(t, 'none')}, out) is None
    print('extract-session-log selftest OK')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['test']:
        selftest()
    else:
        try:  # 存不成日志，不该影响对话
            save(json.loads(sys.stdin.buffer.read().decode('utf-8-sig')))
        except Exception:
            pass
