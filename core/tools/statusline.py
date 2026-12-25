#!/usr/bin/env python3
"""[T02] 状态行：一行看完 模型｜5 小时与每周用量（附多久后重置）｜花钱速度｜上下文大小｜缓存。

数字全部来自 Claude Code 自己传进来的 JSON，不联网。没有的栏位就不显示：
（只写一个小档 ~/.claude/rate_limits.json，存用量百分比与重置时间，给 H07 判断「这周的用量重置了没」。）
用量百分比只有订阅方案才有，而且要等第一次回答之后；花费是按标价估算，不是账单。

  python statusline.py test   自检
可选部件，默认不接线；接线见 settings.optional.json 里的 statusLine。
"""
import json, os, sys, time

WARN_TOKENS = 200_000  # 上下文超过这个数就变黄，提醒开新对话；按你的模型与习惯改


def left(ts):
    m = max(0, int((ts - time.time()) // 60))
    d, h, mm = m // 1440, m % 1440 // 60, m % 60
    return f'{d}d{h}h' if d else f'{h}h{mm}m' if h else f'{mm}m'


def window(label, w):
    if not w or w.get('used_percentage') is None:
        return None
    return f"{label} {w['used_percentage']:.0f}%" + (f" ↻{left(w['resets_at'])}" if w.get('resets_at') else '')


def line(d):
    effort = (d.get('effort') or {}).get('level')
    out = [f"🤖 {(d.get('model') or {}).get('display_name', '?')}" + (f' ({effort})' if effort else '')]
    rl = d.get('rate_limits') or {}
    out += [window('5h', rl.get('five_hour')), window('周', rl.get('seven_day'))]

    cost = d.get('cost') or {}
    ms = cost.get('total_duration_ms') or 0
    if ms > 60_000:  # 整个对话的平均值；开头一分钟数字会乱跳，不显示
        out.append(f"🔥 ${(cost.get('total_cost_usd') or 0) / ms * 3.6e6:.2f}/hr")

    cw = d.get('context_window') or {}
    u = cw.get('current_usage') or {}
    tok = sum(u.get(k) or 0 for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))
    if tok:
        seg = f"🧠 {tok:,} ({cw.get('used_percentage') or 0:.0f}%)"
        out.append(f'\033[33m{seg} ⚠开新对话\033[0m' if tok > WARN_TOKENS else seg)

    pc = d.get('prompt_cache') or {}
    if pc.get('caching_observed'):
        out.append((f"⚡ {left(pc['expires_at'])}" if pc.get('warm') and pc.get('expires_at') else '❄ 缓存已冷')
                   + (f" 断{pc['misses']}" if pc.get('misses') else ''))
    return ' | '.join(x for x in out if x)


def selftest():
    assert line({}) == '🤖 ?'
    now = time.time()
    s = line({'model': {'display_name': 'M'}, 'effort': {'level': 'high'},
              'rate_limits': {'five_hour': {'used_percentage': 12.4, 'resets_at': now + 7230}},  # 没有 seven_day
              'cost': {'total_cost_usd': 1, 'total_duration_ms': 3_600_000},
              'context_window': {'used_percentage': None, 'current_usage': {'input_tokens': 5, 'cache_read_input_tokens': 250_000}},
              'prompt_cache': {'caching_observed': True, 'warm': False, 'expires_at': None, 'misses': 2}})
    for want in ('M (high)', '5h 12% ↻2h0m', '$1.00/hr', '250,005', '开新对话', '已冷 断2'):
        assert want in s, (want, s)
    assert '周' not in s and '\033' not in line({'context_window': {'current_usage': {'input_tokens': 9}}})
    assert line({'context_window': {'current_usage': None}, 'cost': None, 'rate_limits': None}) == '🤖 ?'
    print('statusline selftest OK')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['test']:
        selftest()
    else:
        try:
            d = json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
            print(line(d))
            if d.get('rate_limits'):
                p = os.path.join(os.path.expanduser('~'), '.claude', 'rate_limits.json')
                tmp = f'{p}.{os.getpid()}'
                try:  # 写不进就算了，下一次刷新再写；不能影响状态行
                    with open(tmp, 'w', encoding='utf-8') as f:
                        json.dump(d['rate_limits'], f)
                    os.replace(tmp, p)
                except OSError:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
        except Exception as e:  # 状态行坏了就说一声，别整行空白
            print(f'状态行 T02 出错：{type(e).__name__}')
