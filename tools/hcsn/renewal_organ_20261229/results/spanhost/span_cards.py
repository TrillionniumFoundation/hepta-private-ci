"""Render only the Swing controls drawn to this private synthetic canvas."""
from pathlib import Path
import json,hashlib,base64,html
R=Path(__file__).resolve().parent
def render():
    d=json.loads((R/'span_desktop.json').read_bytes())
    m=json.loads((R/'span_phone.json').read_bytes())
    steps=d['components']['sequence']
    panes=[]
    for op,title,caption in [('init','当前一步','最后一句只有等待，缺少直接位置证据。'),('select','启用记忆','时钟走到第 16 步，读出仍为抽屉。'),('undo','撤回切换','恢复当前步读出，地点重新显示为未确认。')]:
        row=next(x for x in d['tests'] if x['operation']==op and x['generation']>=0)
        assert any(q['operation']==op and q['receipt_digest']==row['receipt'] for q in m['readback'])
        data=(R/('span_'+op+'.png')).read_bytes()
        src='data:image/png;base64,'+base64.b64encode(data).decode()
        panes.append(f'<section><h2>{title}</h2><p>{caption}</p><img alt="{html.escape(row["display"])}" src="{src}"><small>两端收据 SHA256</small><code>{row["receipt"]}</code></section>')
    timeline=''.join(f'<div class="s{i}"><small>{n:02}</small><b>{["未知","抽屉","托盘"][i]}</b></div>'for n,i in enumerate(steps,1))
    return """<!doctype html><html lang="zh"><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>钥匙在哪里？</title>
<style>
body{background:#f6f6f2;color:#152e38;font:16px/1.5 system-ui,sans-serif;max-width:1550px;margin:3em auto;padding:0 2%}
h1{font-size:clamp(2rem,4vw,4rem);line-height:1.15;margin:.32em 0} h2{font-size:1.4em;margin:.3em 0}
p{margin:.8em 0 1.4em} aside,main{display:grid;gap:1rem}
aside{grid-template-columns:repeat(15,1fr);gap:4px;margin:1.8em 0}
aside div{color:#2b4348;background:#e6e8e5;padding:.5em 0;text-align:center;border-radius:8px}
aside b{display:block;font-size:.92em}.s1{color:#fff;background:#116654}.s2{color:white;background:#435591}
main{grid-template-columns:repeat(3,minmax(0,1fr))}
img{display:block;width:100%;margin-bottom:1em;border:1px solid #dde2df}
section{padding:1rem;border:1px solid #dee1e0;background:white;border-radius:14px}
code{display:block;font-size:.76em;color:#34575c;overflow-wrap:anywhere}
header{font-size:.9em;font-weight:bold;letter-spacing:.1em;color:#116654}footer{margin-top:1.8em}
@media(max-width:940px){main{grid-template-columns:1fr}aside{grid-template-columns:repeat(5,1fr)}}
</style>
<header>HCSN · 双位置时序读出</header>
<h1>钥匙在哪里？</h1>
<p>合成事件按顺序写入两列 Q38 状态。等待 16 步仍保留位置，17 步后转为未知。下方编号表示事件次序，间隔由每句首部的数字指定。</p>
<aside>"""+timeline+"""</aside><main>"""+''.join(panes)+"""</main>
<footer>图像来自测试程序自己的 Swing 离屏画布。Android 专用模拟器独立调用同一 HIA 目标文件，核对控件文本与计算收据。无真实手机或桌面操作。</footer></html>"""
if __name__=='__main__':
    with (R/'span_cards.html').open('x',encoding='utf8')as h:h.write(render())
