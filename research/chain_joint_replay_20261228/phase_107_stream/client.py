"""Replay the six content requests without reference weights or expected labels."""
from pathlib import Path
import argparse,hashlib,json,runpy
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'peer.py'))
need,h,receive,put,parse,loads,infer,select,active=(lib[n]for n in ('need','h','response','put','manifest','loads','infer','select','active'))
data=json.loads((D/'window.json').read_bytes())
roots=[bytes.fromhex(x) for x in data['roots']]
cases=data['cases']
need(len(cases)==271 and len(roots)==len(set(roots))==2,'population')
def get(d,i,part,key):
    obj=json.loads((D/f's107{part}{i}.json').read_bytes())
    host=['desktop','rog'][i^int(part=='l')]
    need(obj['host']==host and obj['code']==0,'provider')
    [(a,b)]=obj['frames']
    q,r=map(bytes.fromhex,(a,b))
    need(q==b'GET1'+key,'request')
    content=receive(q,r)
    put(d,content)
    return content,len(q)+len(r)
def decision(model):
    y=[infer(model,t)for t in cases]
    return bytes(255 if v is None else v for v in y)
def prefix(d,i):
    root=roots[i]
    m,a=get(d,i,'m',root)
    key,other=parse(m)[5:]
    hi,b=get(d,i,'h',key)
    need(not(d/other.hex()).exists(),'first step without suffix')
    partial=decision(loads(root,m,hi))
    need(partial[:4].count(255)==0 and partial[4]==255,'first four then miss')
    return dict(root=root.hex(),resolved=271-partial.count(255),unresolved=partial.count(255),
        prefix_decisions=h(partial).hex(),first_needed=partial.index(255),next_request=(b'GET1'+other).hex(),framed=a+b)
def active_state(d):
    root,mdl=active(d)
    y=decision(mdl)
    need(255 not in y,'complete')
    return dict(root=root.hex(),decision=h(y).hex(),weight=parse((d/root.hex()).read_bytes())[4].hex())
def finish(d,i):
    root=roots[i]
    m=(d/root.hex()).read_bytes()
    need(h(m)==root,'fixed version')
    first,other=parse(m)[5:]
    hi=(d/first.hex()).read_bytes()
    lo,cost=get(d,i,'l',other)
    partial=decision(loads(root,m,hi))
    exact=decision(loads(root,m,hi,lo))
    need(all(y==255 or y==t for y,t in zip(partial,exact))and 255 not in exact,'exact winner')
    old=active_state(d) if (d/'CURRENT').exists()else None
    snap=select(d,root)
    new=active_state(d)
    need(h(exact).hex()==new['decision'] and decision(snap)==exact,'readback')
    return dict(before=old,after=new,supplement=cost)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('method',choices=['prefix','finish','reopen','rollback'])
    p.add_argument('index',type=int,choices=[0,1])
    a=p.parse_args()
    d=a.directory
    d.mkdir(mode=0o700,exist_ok=True)
    need(not d.is_symlink(),'local directory')
    if a.method=='prefix':result=prefix(d,a.index)
    elif a.method=='finish':result=finish(d,a.index)
    else:
        if a.method=='rollback':select(d,roots[a.index])
        result=active_state(d)
        need(result['root']==roots[a.index].hex(),'restart')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
