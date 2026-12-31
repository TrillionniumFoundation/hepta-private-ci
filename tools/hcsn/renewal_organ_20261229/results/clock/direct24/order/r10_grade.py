"""Lift sparse codes to a common refinement, grade arbitrary checked generations."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_recover import a,c,j,f,edge,original,live,m,need,sha
from r9_shift import TEST,source,LOCK
from r9_rule import shift,PANEL
ALL=f.TRIALS+TEST
def next_table(table,changes):
    out=[]
    for n,before,touched in zip(f.NAMES,table,changes,strict=True):
        need(type(touched)is list and touched==sorted(set(touched)),'sorted')
        for i in touched:f.key(n,i)
        out.append(sorted(set(before)^set(touched)))
    need(sum(map(len,out))<=live.CAPACITY,'capacity')
    return out
def lift(law,blocks,tables):
    idx=f.NAMES.index(law[1])
    sets=[set(t[idx])for t in tables]
    picks=sorted(set.union(*sets))
    D,A,B,_,keys=j.refine(law,blocks,picks)
    return D,A,B,[[b^(k in t) for b,k in zip(B,keys)]for t in sets]
def event(z,law,ppm):
    q=m.evaluate(z,law,ppm)
    return dict(net=z['net'],old=z['old'],damage=z['damage'],repair=z['repair'],
                conditional=z['conditional'],net_floor=q['net'],harm_limit=q['conditional'],
                old_floor=q['old'],loss_ceiling=q['damage'],orders=q['orders'])
def trial(changes,ppm=192,only=None):
    start=source()['picks']
    nxt=next_table(start,changes)
    old=live.install(f.origin()[-1],start)
    new=live.install(f.origin()[-1],nxt)
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    result={}
    for k,law in enumerate(ALL):
        name,t,*_=law
        if only is not None and t!=only:continue
        D,A,B,(X,Y)=lift(law,blocks,[start,nxt])
        prior=event(original(D,X),law,ppm)
        base=event(original(D,Y),law,ppm)
        step=event(edge(D,X,Y),law,ppm)
        total=event(edge(D,A,Y),law,ppm)
        print(name,*[q for v in (prior,base,step,total)for q in [v['net_floor'],v['harm_limit']]],flush=True)
        result[name]=dict(previous=step,original=base,total=total)
    print('after',sha(new),'size',len(c.edits(old,new)),'count',list(map(len,nxt)),flush=True)
    return result
