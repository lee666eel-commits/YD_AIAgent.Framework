#!/usr/bin/env python3
"""[H02] SessionStart: regenerate the desk from memory/lines/ and inject it.
Must never fail: any error falls back to injecting the existing ACTIVE.md verbatim."""
import json, os, sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

HOME = os.path.expanduser('~')
MEM = os.environ.get('MEM_DIR') or os.path.join(HOME, '.claude', 'memory')
active_path = os.environ.get('ACTIVE_PATH') or os.path.join(MEM, 'ACTIVE.md')

RULES = (
    '[Session 启动] 下方是桌面：由 memory/lines/ 各线档自动生成，ACTIVE.md 只是它的副本（会被覆写，勿手改）。\n'
    '1. 摘要桌面：各线灯号／断点／等点名；标了「未整理」或「未认领」的提一句。\n'
    '2. 用户说要做哪条线（线名、「接着做X」「切到X」「来做X」）→ 调用 Skill `s01`。临时急单直接做，不必认领。\n'
    '3. 查 ~/.claude/memory/error-log.md 有无「❌ 未修复」，有则先问是否先处理。这份档不会自动长出来：做事中途踩到坑、多花了一轮才绕过去的，当场追加一条，不等 /s02 或 /s04。\n'
    '4. 写线档一律 `python "$HOME/.claude/hooks/line.py" …`（put／tidy），不 Edit ACTIVE.md。断点由 hook 在每轮回答结束时自动记，并按用户前几句话的关键词自动认线（认不出进 _未认领），不必用户喊 /s01 或 /s02。\n'
    '5. 完成＝产出存在＋对应验证跑过＋报告里写明验证方式与结果；没验证就如实写「未验证」。\n'
    '6. 删除／覆盖预先存在的内容、对外发布、花钱 → 先向用户点名确认对象，泛化授权不算数。\n'
)


def main():
    note = ''
    try:
        if not os.path.isdir(os.path.join(MEM, 'lines')):
            raise RuntimeError('lines/ 不存在（尚未建立）')
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import line
        line.MEM = MEM
        line.cmd_desk(active_path, quiet=True)
    except BaseException as e:  # SystemExit from desk checks included
        note = f'⚠️ 桌面生成失败（{e}），下面是旧 ACTIVE.md 原文。\n'
    try:
        with open(active_path, encoding='utf-8-sig') as f:
            desk = f.read()
    except OSError:
        desk = '(ACTIVE.md 不存在)'
    print(json.dumps({
        'systemMessage': '[记忆] 桌面已加载。' + (note.strip() if note else ''),
        'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': RULES + note + '\n' + desk},
    }, ensure_ascii=True))


if __name__ == '__main__':
    try:
        main()
    except BaseException:
        print('{}')
