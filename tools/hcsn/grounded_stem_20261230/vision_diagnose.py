"""Diagnostics on the four count-sides smoke frames only."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import vision_browser as b
import vision_pixels as vp
import numpy as np
def diag(raw):
    rgb=np.frombuffer(raw,dtype=np.uint8).reshape(160,160,3)
    r,g,bb=np.moveaxis(rgb.astype(np.int16),-1,0)
    blue=(bb-r>55)&(g-r>20)&(bb-g>25)&(r>55)&(r<190)
    ink=(255-rgb[:105].mean(axis=2))/255
    y,x=np.nonzero(ink>0)
    w=ink[y,x]
    z=dict(sha=b.digest(raw),blue=int(blue.sum()),ink=round(float(w.sum()),3),
           votes=vp.read(rgb),bbox=None if not len(x) else list(map(int,[x.min(),y.min(),x.max(),y.max()])),
           mass=np.round(ink.sum(axis=1),1).tolist())
    if len(x):
        dx=x-np.average(x,weights=w)
        dy=y-np.average(y,weights=w)
        i=np.floor(np.arctan2(dy,dx)*(16/np.pi)+16).astype(int)%32
        z["angular"]=np.round(np.bincount(i,weights=w,minlength=32),2).tolist()
    return z
root=Path(sys.argv[1])
allowed=b.validate(root)
report=[]
with b.sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ["CHROMIUM"],headless=True,args=["--disable-gpu","--disable-background-networking"])
    try:
        for seed in range(11,15):
            ctx=browser.new_context(viewport=b.VIEW,device_scale_factor=1,offline=True,accept_downloads=False,service_workers="block")
            ctx.route("**/*",lambda r:r.continue_() if r.request.url in allowed else r.abort())
            page=ctx.new_page()
            page.goto((root/"miniwob/count-sides.html").as_uri())
            page.evaluate(b.BEGIN,seed)
            report.append(diag(b.acquire(page)))
            ctx.close()
    finally:
        browser.close()
print(json.dumps(report,sort_keys=True,separators=(",",":")))