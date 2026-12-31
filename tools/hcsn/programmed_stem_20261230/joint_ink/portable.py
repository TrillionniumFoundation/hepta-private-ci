"""Make a stand-alone offline file from the verified optical + progression page and the Q12 edit."""
import json
from base64 import b64encode
from source import HERE,need,digest
from matrix import physical
from build import build


def pagefile(page,w):
    html=build(page)
    need(digest(html.encode())=='765bb1c67ea72d3926556e5f34e1789e9b56d5b4c5af154e129827f99e949074')
    packet=dict(pin=digest(w.tobytes()),data=b64encode(w.tobytes()).decode())
    code=(HERE/'geometry.js').read_text()+'\nconst extra='+json.dumps(packet,separators=(',',':'))+'\n'
    code+='let strokes=[],weights\n'
    def sub(a,b):
        nonlocal html
        need(html.count(a)==1)
        html=html.replace(a,b)
    sub('const el=id=>',code+'const el=id=>')
    sub('function wipe(){','function wipe(){\n  strokes=[]')
    sub("pointer=ev.pointerId;pad.setPointerCapture(pointer)","strokes.push([]);pointer=ev.pointerId;pad.setPointerCapture(pointer)")
    sub('if(!point)point=[x,y]','strokes.at(-1).push([x,y])\n  if(!point)point=[x,y]')
    sub("const hit=reader.read(sample())","const hit=edited(reader,weights,strokes)")
    sub('reader=openReader(pen)',"""const aux=await unpack(extra)
    const view=new DataView(aux.buffer)
    need(aux.length===8976)
    weights=Int16Array.from({length:4488},(_,i)=>view.getInt16(2*i,true))
    reader=openReader(pen)""")
    sub('看不清这个数字，请重写。','可能没写完，请重写一位完整数字。')
    sub('纸上计划 · 五天备料','纸上计划 · 手写复核')
    sub('离线试算','离线 · 复核版')
    sub('无法核对字模','无法核对权重')
    sub('</main>',"""</main>
<details style="margin:8px auto 28px;max-width:425px;padding:0 18px;color:#36554e;font-size:12px">
<summary>识别说明与数据来源</summary>
<p>候选可能读错，核对后再记。只处理一位手写数字，笔迹不离开页面。</p>
<p>闭式系数由 E. Alpaydin 和 F. Alimoglu (1996) 的 Pen-Based Recognition of Handwritten Digits
 训练部分及其截短变体计算。UCI，doi.org/10.24432/C5MG6K。数据及衍生系数按 CC BY 4.0 使用，
 creativecommons.org/licenses/by/4.0/。</p></details>""")
    return html
