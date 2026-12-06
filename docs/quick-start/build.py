"""Build the three-language quick-start guide as one HTML file (printed to PDF with Chrome).

    python3 build.py <folder with img/> <output html>

Each language gets two A4 pages with the same seven steps. Pictures are the real app drawn at double size.
"""
import sys
from pathlib import Path

OUT_DIR, OUT = Path(sys.argv[1]), Path(sys.argv[2])
VERSION = "1.0.8"

# One temple seen from the side, so the drawing does not claim which side the touch area is on.
def glasses(kind, label, note):
    mark = (
        '<circle cx="150" cy="34" r="5" fill="#0c7a36"/><circle cx="150" cy="34" r="11" fill="none" stroke="#0c7a36" stroke-width="1.6"/>'
        '<circle cx="150" cy="34" r="17" fill="none" stroke="#0c7a36" stroke-width="1" opacity=".55"/>'
        if kind == "press" else
        '<line x1="118" y1="14" x2="178" y2="14" stroke="#0c7a36" stroke-width="2.2" stroke-linecap="round"/>'
        '<polygon points="178,8.5 189,14 178,19.5" fill="#0c7a36"/><polygon points="118,8.5 107,14 118,19.5" fill="#0c7a36"/>'
        '<circle cx="148" cy="34" r="5" fill="#0c7a36"/>'
    )
    return f'''<figure class="gesture">
  <svg viewBox="0 0 260 78" role="img" aria-label="{label}">
    <rect x="14" y="20" width="50" height="40" rx="13" fill="none" stroke="#101613" stroke-width="3"/>
    <path d="M62 34 H212 Q232 34 240 56 L244 68" fill="none" stroke="#101613" stroke-width="7" stroke-linecap="round"/>
    <rect x="112" y="29" width="76" height="10" rx="5" fill="#bfe8cd"/>
    {mark}
  </svg>
  <figcaption><b>{label}</b><span>{note}</span></figcaption>
</figure>'''


LANGS = [
    dict(
        code="en", name="English", title="Quick start", lead="Talk to your Rokid glasses, and the factory robots move.",
        gestures_title="Two gestures on the temple (the side arm)",
        press=("Press", "Tap the touch area once."), swipe=("Swipe", "Slide a finger along the temple."),
        steps=[
            ("Open the app", 'Put the glasses on. Say <b>"Hi Rokid"</b>, then <b>"Open Voice Factory"</b>. A green screen appears. <i>CONNECTED</i> at the top left means the robots are reachable.', "en-idle"),
            ("Pick your language", "The app starts in English. To change it, swipe along the temple: <b>EN → 中文 → 한국어</b>. The small box at the top left shows the current language. Keep swiping until it shows yours.", "zh-idle"),
            ("Start talking", "Press the temple once. <i>TALK</i> turns into <i>CONNECTING</i>, then <i>LISTENING</i> after about 5 seconds. You hear a short greeting.", "en-listening"),
            ("Tell the robot what to do", 'Just speak. The bottom lines show what the glasses heard (YOU) and the reply (AI). Try <b>"Start the order."</b>', "en-moving"),
            ("Stop by hand", 'While a robot is moving, the top-left box says <i>SWIPE = STOP</i>. Swipe along the temple and every robot stops at once, even in a loud room. Say <b>"Continue."</b> to carry on.', "en-stopped"),
            ("If a fire breaks out", 'The glasses warn you first and show <i>CONFIRM DISPATCH</i>. Say <b>"Yes, send it."</b> or press the temple once. The fire robot sets off.', "en-fire"),
            ("Finish", "Press the temple once more. <i>LISTENING</i> goes back to <i>TALK</i> and the conversation ends.", None),
        ],
        say_title="What to say",
        say=[("Ask how things are", "What's the status?"), ("Run an order (load at B, unload at C)", "Start the order."),
             ("Send the robot somewhere", "Send the robot to station B."), ("Stop", "Stop."), ("Carry on", "Continue."),
             ("Fire: send the fire robot", "Yes, send it.")],
        help_title="If something goes wrong",
        help=[('No reaction to "Hi Rokid"', "Check that the glasses are on and connected to the phone."),
              ("<i>SERVER OFFLINE</i> or <i>ROBOT OFFLINE</i> on screen", "The robot computer is not ready. Tell the operator."),
              ("It heard something else", "Look at the YOU line, then say it again or use the gesture."),
              ("<i>TALK FAILED</i>", "Press once more.")],
        setup_title="First-time setup (operator, once)",
        setup='In the Hi Rokid phone app: glasses settings → Developer → AIUI → <b>Update glasses resources</b>. Wait until the glasses show "Agent resource package downloaded successfully".',
        note="",
    ),
    dict(
        code="ko", name="한국어", title="처음 쓰는 사람을 위한 사용 방법", lead="Rokid 안경에 말하면 공장 로봇이 움직입니다.",
        gestures_title="안경 다리에서 쓰는 두 가지 손짓",
        press=("누르기", "터치 부분을 한 번 톡 누릅니다."), swipe=("쓸기", "안경 다리를 따라 손가락을 밉니다."),
        steps=[
            ("앱 열기", '안경을 쓰고 <b>"Hi Rokid"</b>라고 말한 뒤 <b>"Open Voice Factory"</b>라고 말합니다. 초록색 화면이 뜹니다. 왼쪽 위에 <i>CONNECTED</i>가 보이면 로봇과 연결된 것입니다.', "en-idle"),
            ("언어 고르기", "처음에는 영어입니다. 안경 다리를 쓸어 넘기면 <b>EN → 中文 → 한국어</b> 순서로 바뀝니다. 왼쪽 위 작은 칸에 <i>한국어</i>가 보일 때까지 쓸어 넘깁니다.", "ko-idle"),
            ("대화 켜기", "안경 다리를 한 번 누릅니다. 오른쪽 위가 <i>말하기</i>에서 <i>연결 중</i>을 거쳐 <i>듣는 중</i>으로 바뀝니다. 5초쯤 걸립니다. 인사말이 들립니다.", "ko-listening"),
            ("말로 시키기", '평소처럼 말하면 됩니다. 화면 아래에 안경이 들은 말(나)과 대답(AI)이 나옵니다. <b>"주문 시작해."</b>라고 해 보세요.', "ko-moving"),
            ("손으로 멈추기", '로봇이 움직이는 동안에는 왼쪽 위 칸이 <i>쓸면 정지</i>로 바뀝니다. 안경 다리를 쓸어 넘기면 모든 로봇이 바로 멈춥니다. 시끄러운 곳에서도 됩니다. 다시 가게 하려면 <b>"다시 가."</b>라고 말합니다.', "ko-stopped"),
            ("불이 났을 때", '안경이 먼저 알려 주고 <i>출동 승인 대기</i>를 띄웁니다. <b>"출동시켜."</b>라고 말하거나 안경 다리를 한 번 누르면 소방 로봇이 출동합니다.', "ko-fire"),
            ("끝내기", "안경 다리를 한 번 더 누릅니다. <i>듣는 중</i>이 <i>말하기</i>로 돌아가면 대화가 끝난 것입니다.", None),
        ],
        say_title="이렇게 말하세요",
        say=[("상황 묻기", "지금 공장 상황 어때?"), ("주문 실행 (B에서 싣고 C에 내림)", "주문 시작해."),
             ("한 곳으로 보내기", "로봇 B 스테이션으로 보내."), ("멈추기", "멈춰."), ("이어 가기", "다시 가."),
             ("불이 났을 때 출동", "출동시켜.")],
        help_title="잘 안 될 때",
        help=[('"Hi Rokid"에 반응이 없다', "안경이 켜져 있고 휴대폰과 연결돼 있는지 봅니다."),
              ("화면에 <i>서버 연결 끊김</i> 또는 <i>로봇 연결 끊김</i>", "로봇 컴퓨터가 준비되지 않았습니다. 운영자에게 알립니다."),
              ("다르게 알아들었다", '화면 아래 "나" 줄을 보고, 다시 말하거나 손짓을 씁니다.'),
              ("<i>말하기 실패</i>", "한 번 더 누릅니다.")],
        setup_title="처음 한 번 (운영자)",
        setup='휴대폰 Hi Rokid 앱에서 안경 설정 → Developer → AIUI → <b>Update glasses resources</b>를 누릅니다. 안경에 "Agent resource package downloaded successfully"가 뜰 때까지 기다립니다.',
        note="",
    ),
    dict(
        code="zh", name="中文", title="快速上手", lead="对着 Rokid 眼镜说话，工厂机器人就会行动。",
        gestures_title="镜腿上的两种手势",
        press=("按一下", "在触控区轻按一次。"), swipe=("滑动", "手指沿镜腿滑动。"),
        steps=[
            ("打开应用", '戴上眼镜，先说 <b>“Hi Rokid”</b>，再说 <b>“Open Voice Factory”</b>。出现绿色画面。左上角显示 <i>CONNECTED</i>，表示已连上机器人。', "en-idle"),
            ("选择语言", "应用默认是英文。沿镜腿滑动可切换：<b>EN → 中文 → 한국어</b>。一直滑到左上角的小框显示 <i>中文</i> 为止。", "zh-idle"),
            ("开始对话", "按一下镜腿。右上角从 <i>语音</i> 变成 <i>连接中</i>，约 5 秒后变成 <i>聆听中</i>，并听到一句问候。", "zh-listening"),
            ("下达指令", '正常说话即可。画面底部显示眼镜听到的内容（我）和回答（AI）。可以试试 <b>“开始订单。”</b>', "zh-moving"),
            ("用手势急停", '机器人移动时，左上角的小框显示 <i>滑动停止</i>。沿镜腿滑动，所有机器人立即停止，嘈杂环境中也有效。说 <b>“继续。”</b> 可恢复。', "zh-stopped"),
            ("发生火灾时", '眼镜会先提醒，并显示 <i>等待确认出动</i>。说 <b>“好，出动。”</b> 或按一下镜腿，消防机器人随即出动。', "zh-fire"),
            ("结束", "再按一下镜腿。<i>聆听中</i> 变回 <i>语音</i>，对话结束。", None),
        ],
        say_title="可以这样说",
        say=[("询问状态", "现在工厂情况怎么样？"), ("执行订单（B站装货，C站卸货）", "开始订单。"),
             ("派机器人去某一站", "把机器人送到B站。"), ("停止", "停。"), ("继续", "继续。"),
             ("火灾时派出消防机器人", "好，出动。")],
        help_title="遇到问题时",
        help=[('说 “Hi Rokid” 没有反应', "确认眼镜已开机，并已与手机连接。"),
              ("画面显示 <i>服务器离线</i> 或 <i>机器人离线</i>", "机器人电脑尚未就绪，请联系操作人员。"),
              ("眼镜听错了", "看底部“我”那一行，再说一遍，或改用手势。"),
              ("<i>语音失败</i>", "再按一次。")],
        setup_title="首次设置（操作人员，仅一次）",
        setup='在手机 Hi Rokid 应用中：眼镜设置 → Developer → AIUI → <b>Update glasses resources</b>。等待眼镜显示 “Agent resource package downloaded successfully”。',
        note="注：中文语音对话尚未在真机上测试。",
    ),
]

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: "Pretendard", "Apple SD Gothic Neo", "PingFang SC", -apple-system, sans-serif; color: #101613; font-size: 9.6pt; line-height: 1.5; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; padding: 13mm 15mm 12mm; page-break-after: always; position: relative; overflow: hidden; }
.top { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1.2pt solid #101613; padding-bottom: 2.4mm; }
.brand { font-weight: 700; font-size: 10pt; letter-spacing: .04em; }
.tabs { font-size: 8.4pt; color: #6b756f; }
.tabs b { color: #0c7a36; }
h1 { font-size: 21pt; line-height: 1.2; margin: 4mm 0 1mm; letter-spacing: -.01em; }
.lead { font-size: 10.6pt; color: #3b443f; margin: 0 0 3.5mm; }
.box { background: #f1f6f2; border-radius: 3mm; padding: 3.2mm 4.5mm 3.6mm; }
.box h3, h3 { font-size: 9.2pt; margin: 0 0 1.6mm; letter-spacing: .02em; color: #0c7a36; }
.gestures { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }
.gesture { margin: 0; display: flex; align-items: center; gap: 4mm; }
.gesture svg { width: 52mm; height: auto; flex: none; }
.gesture figcaption b { display: block; font-size: 10.6pt; }
.gesture figcaption span { color: #3b443f; font-size: 9pt; }
.steps { list-style: none; margin: 3mm 0 0; padding: 0; }
.step { display: grid; grid-template-columns: 1fr 62mm; gap: 7mm; align-items: center; padding: 2.5mm 0; border-top: .5pt solid #cfd8d2; }
.step:first-child { border-top: 0; }
.step h2 { font-size: 12pt; margin: 0 0 1.4mm; display: flex; align-items: center; gap: 2.6mm; }
.n { flex: none; width: 6.6mm; height: 6.6mm; border-radius: 50%; background: #0c7a36; color: #fff; font-size: 9.6pt; display: inline-flex; align-items: center; justify-content: center; }
.step p { margin: 0; padding-left: 9.2mm; }
.step img { width: 62mm; height: auto; display: block; border-radius: 2.4mm; }
[lang="ko"] { word-break: keep-all; }
i { font-style: normal; font-weight: 600; font-size: .93em; background: #e3efe7; border-radius: 1mm; padding: 0 1.2mm; white-space: nowrap; }
.say { width: 100%; border-collapse: collapse; }
.say td { padding: 1.5mm 0; border-top: .5pt solid #cfd8d2; vertical-align: top; }
.say tr:first-child td { border-top: 0; }
.say td:last-child { font-weight: 700; padding-left: 5mm; width: 52%; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; margin-top: 4.5mm; }
.help { margin: 0; padding: 0; list-style: none; }
.help li { padding: 1.3mm 0; border-top: .5pt solid #cfd8d2; }
.help li:first-child { border-top: 0; }
.help b { display: block; }
.help span { color: #3b443f; }
.setup { margin-top: 4.5mm; }
.setup p { margin: 0; }
.note { margin: 3mm 0 0; font-size: 8.4pt; color: #6b756f; }
.foot { position: absolute; left: 15mm; right: 15mm; bottom: 7mm; display: flex; justify-content: space-between; font-size: 7.6pt; color: #8a938d; }
"""


def step(n, title, text, image):
    picture = f'<img src="img/{image}.png" alt="">' if image else ""
    return f'<li class="step"><div><h2><span class="n">{n}</span>{title}</h2><p>{text}</p></div>{picture}</li>'


def top(lang):
    tabs = " · ".join(f"<b>{l['name']}</b>" if l is lang else l["name"] for l in LANGS)
    return f'<div class="top"><span class="brand">VOICE FACTORY</span><span class="tabs">{tabs}</span></div>'


def foot(lang, page):
    return f'<div class="foot"><span>Voice Factory for Rokid Glasses · app {VERSION} · 2026-12-06</span><span>{lang["name"]} {page}/2</span></div>'


def section(lang):
    s = lang["steps"]
    first = f'''<section class="page" lang="{'zh-CN' if lang['code'] == 'zh' else lang['code']}">
{top(lang)}
<h1>{lang["title"]}</h1>
<p class="lead">{lang["lead"]}</p>
<div class="box"><h3>{lang["gestures_title"]}</h3><div class="gestures">{glasses("press", *lang["press"])}{glasses("swipe", *lang["swipe"])}</div></div>
<ol class="steps">{"".join(step(i + 1, *s[i]) for i in range(4))}</ol>
{foot(lang, 1)}
</section>'''
    say = "".join(f"<tr><td>{a}</td><td>“{b}”</td></tr>" for a, b in lang["say"])
    helps = "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in lang["help"])
    note = f'<p class="note">{lang["note"]}</p>' if lang["note"] else ""
    second = f'''<section class="page" lang="{'zh-CN' if lang['code'] == 'zh' else lang['code']}">
{top(lang)}
<ol class="steps">{"".join(step(i + 1, *s[i]) for i in range(4, 7))}</ol>
<div class="two">
  <div class="box"><h3>{lang["say_title"]}</h3><table class="say">{say}</table></div>
  <div class="box"><h3>{lang["help_title"]}</h3><ul class="help">{helps}</ul></div>
</div>
<div class="box setup"><h3>{lang["setup_title"]}</h3><p>{lang["setup"]}</p></div>
{note}
{foot(lang, 2)}
</section>'''
    return first + second


html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Voice Factory Quick Start (English · 한국어 · 中文)</title>
<style>{CSS}</style></head><body>
{"".join(section(lang) for lang in LANGS)}
</body></html>'''
missing = [name for lang in LANGS for _, _, name in lang["steps"] if name and not (OUT_DIR / "img" / f"{name}.png").is_file()]
assert not missing, f"그림이 없다: {missing}"
OUT.write_text(html)
print(f"{OUT.name}: {len(LANGS)}개 언어, {len(LANGS) * 2}쪽")
