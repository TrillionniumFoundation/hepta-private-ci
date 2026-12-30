"""Build a static page from the seven independent synthetic QWidget renders."""
from pathlib import Path
from base64 import b64encode
from hashlib import sha256
import sys,json

PANELS=[
 ('initial','初始盘面','取像后可见青色块在最左侧。'),
 ('preview1','第一次拖动','图形应用收到按下、移动和释放。虚线框是尚未生效的落点。'),
 ('applied1','第一次提交','青色块已上移四格，成为新的最高块。下一条指令只写了最高块。'),
 ('preview2','第二次拖动','模型从更新像素重新定位最高块，向右暂存三格。'),
 ('applied2','第二次提交','点击确认后，画面中的青色块出现在第二个终点。'),
 ('undo1','撤销第二次移动','恢复第一次提交后的画面，版号继续增加。'),
 ('undo2','撤销第一次移动','恢复最初位置，版号和待执行队列不回退。')]
def build(sample,receipt,target):
    r=json.loads(receipt.read_bytes())
    doc="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>积木应用 · 两次移动与撤销</title>
<style>body{margin:0 auto;padding:28px 4%;max-width:1080px;font:17px/1.55 system-ui;background:#f3f3ec;color:#193942}
p{max-width:46em;color:#466169}h1{line-height:1.24}figure{padding:1.1rem;margin:1.4rem 0;background:white;border-radius:18px}
img{max-width:100%;height:auto;display:block;border:1px solid #eee;margin:auto}
figcaption{padding-bottom:1rem}b{display:block;color:#0d5e59;font-size:1.18em}</style>
<h1>积木应用的两次移动与撤销</h1>
<p>以下是一个自建合成场景的七次应用内绘制。Qt 离屏控件接收测试事件，未访问任何已有窗口。按键由测试程序点击，仅展示界面流程。左侧画布供模型读像，右侧按钮由独立应用维护。</p>"""
    for i,(key,title,detail)in enumerate(PANELS):
        raw=(sample/(key+'.png')).read_bytes()
        assert sha256(raw).hexdigest()==r['frames'][key]
        doc+=f'<figure><figcaption><b>{i+1:02d}　{title}</b>{detail}</figcaption><img width="844" height="632" alt="{title}" src="data:image/png;base64,{b64encode(raw).decode()}"></figure>'
    with target.open('x',encoding='utf8')as f:f.write(doc+'</html>')
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
