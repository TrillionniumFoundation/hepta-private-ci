"""Reassemble evidence and verify standalone replay. All outputs remain in memory."""
import json,sys,tempfile,hashlib,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from domain import need,h,pack,pf,inputs,prior,NAMES,sha
from consume import load,infer
def split(data):
    trial=data.copy()
    paths=trial.pop('paths').copy()
    return {'PRIMARY':paths.pop('primary'),'CONTROLS':paths,'ORDERS':trial.pop('orders'),
             'DEPLOY':trial.pop('deployed'),'HISTORY':trial.pop('prior'),'SOURCES':trial}

def stored():
    read=lambda name:json.loads((D/(name+'.json')).read_bytes())
    ret=read('SOURCES')
    ret.update(paths=dict(primary=read('PRIMARY'),**read('CONTROLS')),orders=read('ORDERS'),
               deployed=read('DEPLOY'),prior=read('HISTORY'))
    return ret
def static():
    seen=set()
    for line in (D/'SHA256SUMS').read_text().splitlines():
        s,n=line.split('  ')
        need(Path(n).name==n and n not in seen and sha((D/n).read_bytes())==s)
        seen.add(n)
    need(seen=={p.name for p in D.iterdir() if p.suffix in ('.md','.json','.py')})
    need(sha((D/'PLAN_ZH.md').read_bytes())=='7e2edbb20a7618cd9ec260456af195b63f06d0ab1a12a000c7d197c73c28a240')
    from edit import Session
    image=prior()['final'][0]
    s=Session(image)
    flow=stored()['paths']['primary']
    for k in flow['rounds']:
        if k['decision']=='same':continue
        a=k['edit']
        r,t=s.push(s.ticket(),tuple(a['slot']),pf.OPS.index(a['next']))
        need(a==t)
        if k['decision']=='revert':s.pop(r)
    need(load().tobytes()==s.export())
    return len(seen)
def verify(root):
    n=static()
    d=stored()
    if root is None:return dict(files=n,full=False)
    execution=json.loads(subprocess.check_output([sys.executable,'-IB',str(D/'cycle.py'),str(root)]))
    need(execution==d)
    review=json.loads(subprocess.check_output([sys.executable,'-IB',str(D/'check.py'),str(root)]))
    need(review==json.loads((D/'CHECK.json').read_bytes()))
    _,_,views=inputs(root)
    counts={}
    for name,raw in views.items():
        out=infer(raw,root/'deps')
        expected=d['scored_images'][d['paths']['primary']['final']][name]
        need(h(pack(out))==expected)
        counts[name]=len(out)
    return dict(files=n,full=True,sources=counts,verified_images=len(execution['scored_images']),
                operators=review['candidates'],all_subsets=review['subsets']['vertices'])
if __name__=='__main__':
    need(__debug__ and len(sys.argv) in (1,2))
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)==2 else None),sort_keys=True))
