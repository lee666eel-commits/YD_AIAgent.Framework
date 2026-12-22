#!/usr/bin/env python3
"""[H03] PreToolUse（Edit|Write）：往记忆／状态文件写「已完成」之类的字眼时，提醒先拿证据。

只提醒，不拦截。针对的毛病：凭印象把「待办」翻成「已完成」，之后每个对话都信了这条假记录。
管得到：~/.claude/memory/、~/.claude/projects/<项目>/memory/、MEMORY.md、HANDOFF-*.md。
管不到：经 hooks/line.py 写的线档（那是命令行写入，不经过 Edit/Write）。

  python memory-status-guard.py test   自检
可选部件，默认不接线；接线见 settings.optional.json。
"""
import json, re, sys

STATUS_PATH = re.compile(r'/\.claude/(projects/[^/]+/)?memory/|(^|/)MEMORY\.md$|(^|/)HANDOFF-[^/]*\.md$', re.I)
DONE = re.compile(r'已完成|已处理|已解决|已迁移|已清理|完成 ?✅|✅ ?已|status\W{0,3}done\b', re.I)
MSG = ('[状态守卫 H03] 你正往状态文件写「完成标记」。依据要是本对话里工具实测的结果（跑了什么、看到什么），'
       '不是用户的回忆，也不是你的印象。没有证据就改写成「待验证」，先跑验证再回来改。')


def check(d):
    ti = d.get('tool_input') or {}
    path = str(ti.get('file_path') or '').replace('\\', '/')
    new = str(ti.get('new_string') or '') + str(ti.get('content') or '')
    if not (STATUS_PATH.search(path) and DONE.search(new)):
        return None
    return {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'additionalContext': MSG}}


def selftest():
    c = lambda p, **k: check({'tool_input': dict(file_path=p, **k)})
    assert c('C:\\Users\\<you>\\.claude\\memory\\error-log.md', new_string='状态：已完成')
    assert c('/home/u/.claude/projects/-home-u/memory/project_x.md', content='✅ 已上线')
    assert not c('/home/u/.claude/memory/error-log.md', new_string='待验证')
    assert not c('/home/u/work/report.md', content='已完成')
    assert not check({})
    print('memory-status-guard selftest OK')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['test']:
        selftest()
    else:
        try:  # 守卫自己坏了，不该拦住工具
            out = check(json.loads(sys.stdin.buffer.read().decode('utf-8-sig')))
            if out:
                print(json.dumps(out, ensure_ascii=False))
        except Exception:
            pass
