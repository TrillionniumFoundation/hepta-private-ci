"""Isolate the gain after conversion by retaining the identical converted eight-file head."""
from collections import Counter
from pathlib import Path
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import get,need
from .score import HERE,summarize
from .fit import digest,bp,pack,SEEDS
from .stream import init,insert,rows,history


def distribution(delta):
    single=Counter(map(int,delta))
    acc=Counter({0:1})
    for _ in range(len(delta)):
        other=Counter()
        for a,n in acc.items():
            for b,m in single.items():
                other[a+b]+=n*m
        acc=other
    total=len(delta)**len(delta)
    need(sum(acc.values())==total and sum(v*n for v,n in acc.items())==sum(delta)*total)
    return dict(total=total,negative=sum(n for v,n in acc.items() if v<0),equal=acc[0],
                positive=sum(n for v,n in acc.items() if v>0),min=min(acc),max=max(acc))


def compute(out):
    for split,name in [("train","train"),("test","holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes())==
             json.loads((HERE/(name+".json")).read_bytes()))
    earlier=json.loads((HERE/"stream.json").read_bytes())
    blocks=pack(out,0)
    known=set(k for j in range(8) for k in get(out,j)["keys"])
    panels={}
    for i in range(8,16):
        v=get(out,i)
        panels[i]=history([v],known)
        known.update(v["keys"])
    test=history([get(out,i) for i in range(16,20)],known)
    report={}
    for seed in SEEDS:
        prev=earlier[str(seed)]
        base=bp(blocks[:8],seed)
        state,static=init(base[0],blocks,range(8))
        current=static
        totals=[]
        by_part=[]
        for i in range(8,16):
            one=[]
            for k,p in [("still",base),("converted",static),("head",current)]:
                raw,unique=rows(p,panels[i])
                if k!="converted":
                    need(dict(raw=summarize(raw),unique=summarize(unique),digest=digest(p))==
                         prev["arrival"][str(i)][k])
                one.append(unique)
            totals.append(np.stack(one))
            by_part.append([summarize(a) for a in one])
            current=insert(state,i,blocks[i])
        for value,p in [(8,static),(16,current)]:
            a,b=rows(p,test)
            need(dict(raw=summarize(a),unique=summarize(b),digest=digest(p))==
                 prev["prefix"][str(value)]["head"])
        a,b,c=np.concatenate(totals,axis=1)
        def contrast(j,k):
            out={}
            for col,name in [(0,"complete"),(3,"api_correct"),(1,"correct"),(5,"false_calls")]:
                parts=[int((x[k,:,col]-x[j,:,col]).sum()) for x in totals]
                out[name]=dict(by_part=parts,net=sum(parts),reweighted=distribution(parts))
            return out
        report[seed]=dict(initial=summarize(a),converted=summarize(b),updated=summarize(c),
            offline=contrast(0,1),online=contrast(1,2),ordered=by_part,
            rescued=int(((b[:,0]==0)&(c[:,0]==1)).sum()),lost=int(((b[:,0]==1)&(c[:,0]==0)).sum()))
    return report


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(compute(Path(sys.argv[1])),indent=2,sort_keys=True))
