"""Replay the original projection failure in an isolated copy using synthetic tasks only."""
from pathlib import Path
import io,json,sys,os,tempfile,sqlite3
from collections import Counter
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pizza_panel_wire import load,unpack,consume,encode,sha,check
from pizza_panel_reader import runs
def original(b):
    rgb=np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))
    mask=rgb.min(axis=2)>155
    groups=[(lo,hi)for lo,hi in runs(mask.sum(axis=1)>260)if hi-lo>=24]
    return len(groups)==4 and all(34<=hi-lo<=48 for lo,hi in groups)
def replay(folder,retain=False):
    from pizza_panel import Panel,Reader,app
    data=load(ROOT/'pizza_panel_wire.json','d2f83c9bbf286a92a917866fe506760bc499b4c53c3aa289cf71ab03f284b84b')
    table=unpack(data)
    gui=app()
    read=Reader(folder)
    counts=Counter()
    chosen=set()
    try:
        for name,z in data['arms'].items():
            for i,row in enumerate(z['events']):
                intent,signals=consume(table,data['inputs'][i],row)
                if not intent:continue
                word=intent[1]
                epoch=str(z['epoch'])+'/'+z['lex']
                pane=Panel(folder,i,epoch,word,23+71*i)
                v=read.see(pane.png())
                check(v[:3]==['EMPTY','NONE','NONE'])
                pane.tap(v[3][intent[0]])
                s=pane.png()
                v=read.see(s)
                check(v[:3]==['STAGED']+intent)
                pane.tap(v[3]['SAVE'])
                pane.finish()
                p=Panel(folder,i,epoch,word,24+71*i)
                b=p.png();v=read.see(b)
                check(v[:3]==['DRAFT']+intent)
                ok=original(b)
                counts['reopened']+=1
                counts['legacy_projection_failed']+=int(not ok)
                counts['fixed_blind_match']+=1
                p.tap(v[3]['UNDO'])
                clear=p.png()
                check(read.see(clear)[:3]==['EMPTY','NONE','NONE'])
                p.finish()
                if retain and not ok and name not in chosen:
                    chosen.add(name)
                    for frame,buf in zip(['stage','reopen','cleared'],[s,b,clear]):
                        with (Path(retain)/('synthetic_'+name+'_'+frame+'.png')).open('xb')as f:f.write(buf)
    finally:read.close()
    return counts
if __name__=='__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='panel_diagnose_') as d:
        os.environ.update(HOME=d,XDG_RUNTIME_DIR=d)
        value=replay(d,sys.argv[1]if len(sys.argv)>1 else False)
        b=encode(dict(counts=value,implementation=sha(Path(__file__).read_bytes())))
        print(b.decode(),sha(b))
