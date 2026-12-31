"""Separate the direct source, shared filter and class filter. Do not use hold0 or hold1."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from grid_catalog import Catalog
from grid_sound import sound
from grid_isolate import isolate,report
from grid_linear_reader import build,predict
from grid_envelope import field
from grid_speech_ablate import measure
from grid_vocoder import edited,encode

def sentence(src):
    records=[]
    tab=Catalog(src,'dev',False)
    try:
        for (who,p,y),flag,info in tab.cases():
            if not info:continue
            q=tab.read(info)
            if q is None:continue
            x,a,b=q
            records.append((who,p,y,b-a,sound(x,a,b)))
    finally:tab.close()
    return dict(speaker=np.array([x[0]for x in records]),mode=np.array([x[1]=='l'for x in records]),
     y=np.array([x[2]for x in records]),duration=np.array([x[3]for x in records]),A=np.stack([x[4]for x in records]))
def write(out,n,obj,flat=False):
    data=(json.dumps(obj,separators=(',',':'))if flat else json.dumps(obj,sort_keys=True,indent=1))+'\n'
    (out/n).write_text(data)
    print(n,hashlib.sha256(data.encode()).hexdigest(),flush=True)
def readers(src,out):
    heads={}
    for n,method in [('sentence',sentence),('isolated',isolate)]:
        heads[n],result=report(method(src))
        write(out,n+'.json',result)
    w,counts=field(src)
    write(out,'filter.json',{'dev4':counts,'shape':w.shape,'coefficients':w.tolist()},True)
    write(out,'ablation.json',measure(w,heads))
    return w,heads
def confirm(src,out,w):
    r,n,counts=build(src)
    write(out,'linear.json',{'reader':r.tolist(),'fit':n,'development':counts})
    def s(x):return encode(np.rint(np.clip(x,-32767,32767)).astype('<i2'))
    def panel(items):
        p=[predict(r,s(x))for x in items]
        return dict(correct=sum(t==j%4 for j,t in enumerate(p)),pred=p)
    old=[edited(w,i,j,mix=0.)for j in range(4)for i in range(4)]
    new=[edited(w,i,j)for j in range(4)for i in range(4)]
    flat=[edited(w,i,j,strength=0.)for j in range(4)for i in range(4)]
    trials={'manual':panel(old),'shared':panel(flat),'edited':panel(new),
        'reverse':panel([x[::-1]for x in new]),'quiet':panel([x*0 for x in new]),
        'constant':panel([new[0]]*16),'wrong':panel(new[1:]+new[:1])}
    for db in [25,15,5]:
        rng=np.random.Generator(np.random.PCG64(713461))
        trials[str(db)+'dB']=panel([x+rng.normal(size=len(x))*np.sqrt(np.mean(x.astype(float)**2))*10**(-db/20)for _ in range(5)for x in new])
    write(out,'confirm.json',trials)
    print({k:[v['correct'],len(v['pred'])]for k,v in trials.items()})
    print('natural',n,counts)
    return r
if __name__=='__main__':
    src=Path(sys.argv[1])
    out=Path(sys.argv[2]);out.mkdir(mode=0o700)
    w,heads=readers(src,out)
    confirm(src,out,w)
    write(out,'wave_heads.json',{k:v.tolist()for k,v in heads.items()})
