"""Two pruning thresholds based on comparison to a training-free prefix model."""
from itertools import product
from pathlib import Path
import sys
import numpy as np
from massive_panel import body,require
from utf8_route_search import load


def calculate(x,abstain,plan):
    n,g,full,fixed,p,a,t=x
    first,every,margin,weak,strong=plan
    age=np.broadcast_to(n[:,None],t.shape).copy()
    result=t.copy()
    active=np.ones(t.shape,dtype=bool)
    for k in range(first,33,every):
        j=k//2-1
        delta=p[j]-np.where(active,p[j],np.inf).min(axis=1,keepdims=True)
        # a[j] is partial loss plus suffix fallback cost. Subtracting
        # the full fallback gives the difference at this prefix only.
        inactive=a[j]-abstain>=margin
        drop=(delta>np.where(inactive,weak,strong))&active&(age>k)
        age[drop]=k
        result[drop]=a[j][drop]
        active &= ~drop
    m=result.min(axis=1)
    spill=m-np.log2(np.mean(np.exp2(m[:,None]-result),axis=1))-full
    cost=age.sum(axis=1)
    groups={key:[float(cost[i].sum()/den/10),float(spill[i].sum()/den)] for key,(i,den) in g.items()}
    z=np.array(list(groups.values()))
    worst=z.max(axis=0)
    require((cost>=n).all() and (cost<=10*n).all() and np.isfinite(z).all(),"path")
    return dict(plan=plan,worst=worst.tolist(),pooled=[float(cost.sum()/n.sum()/10),
        float(spill.sum()/n.sum())],fails=int(np.any(z>[.5,.02],axis=1).sum())),groups


def study(path):
    x=load(path)
    def get(part):
        with np.load(path/(part+".npz"),allow_pickle=False) as f:
            return f["data"][:,-1,0,None]
    abstain=np.concatenate([get(part) for part in ("test","dev","b")])
    schedules=product((4,6,8,10),(4,8,12),(0.,1.,1.75,1.95,1.99,1.999),
                      (0.,2.,4.,8.,12.),(20.,28.,40.,64.))
    candidates=[calculate(x,abstain,p)[0] for p in schedules]
    good=[q for q in candidates if not q["fails"]]
    pick={}
    for tag,rows,idx in (("joint",good,0),
                        ("budget",[q for q in candidates if q["worst"][0]<=.5],1),
                        ("error",[q for q in candidates if q["worst"][1]<=.02],0)):
        if rows:
            val=min(rows,key=lambda q:(q["worst"][idx],q["worst"][1-idx]))
            pick[tag]=dict(meta=val,groups=calculate(x,abstain,val["plan"])[1])
    frontier=[]
    for r in sorted(candidates,key=lambda a:a["worst"]):
        if not frontier or r["worst"][1]<frontier[-1]["worst"][1]:
            frontier.append(r)
    return dict(total=len(candidates),joint=len(good),selected=pick,frontier=frontier)


if __name__=="__main__":
    sys.stdout.buffer.write(body(study(Path(sys.argv[1])))+b"\n")
