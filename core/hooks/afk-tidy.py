#!/usr/bin/env python3
"""[H05] UserPromptSubmit：你说「我先走了」「晚点回来看」之类的话时，请助手做完手上的事就跑 /s02 整理线档。

靠关键词，不是真的听懂，所以宁可漏、不乱触发：只看 300 字以内的短消息，用词也收得窄。
偶尔还是会认错（例如「他说收工了，这句翻成英文」），后果只是多整理一次线档。
想加自己的说法，改 AWAY。/clear 没有任何 hook 能代按，这里也做不到。

  python afk-tidy.py test   自检
可选部件，默认不接线；接线见 settings.optional.json。
"""
import json, re, sys

AWAY = re.compile(r'我(先|得|要)?走了|收工了|我.{0,6}不在(电脑|键盘)前|晚点(再)?回来|回来再看|'
                  r'我.{0,8}(无法|不能|没法|没空|不方便)(及时)?(回应|回复|回你)(?![这那他她])|我.{0,8}(无法|不能|没法|没空|不方便)看(手机|电脑|消息|讯息)|(?<![a-z])(afk|brb)(?![a-z])', re.I)
MSG = ('[离开信号 H05] 用户这句话像是要离开一阵子。手上的任务自然做完后，直接调用 /s02 整理线档，不必等用户确认；'
       '要删除、覆盖、对外发布、花钱的事仍然要等用户回来点名。')


def check(d):
    p = str(d.get('prompt') or '')
    if len(p) > 300 or not AWAY.search(p):
        return None
    return {'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': MSG}}


def selftest():
    for s in ('我先走了，你把剩下的做完', '晚点回来看', '等下开会，我可能没空回复', '我不方便看手机，你继续', '我没空看消息了', '我暂时不能看手机', '我没法看电脑，你自己弄', 'brb'):
        assert check({'prompt': s}), s
    for s in ('把这一段删掉，先这样', '他走了以后故事怎么发展', '帮我改这份通告', '我不能看到这张图片怎么办', '我没空看这篇文章，帮我摘要', '这段太长我没空看，帮我缩短', '我没法回复这封邮件，帮我写', 'abrbx', '我先走了' + '长' * 300, ''):
        assert not check({'prompt': s}), s
    print('afk-tidy selftest OK')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['test']:
        selftest()
    else:
        try:
            out = check(json.loads(sys.stdin.buffer.read().decode('utf-8-sig')))
            if out:
                print(json.dumps(out, ensure_ascii=False))
        except Exception:
            pass
