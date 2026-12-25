"""Independent tensor valuation, fixed panel reference and full numeric response checks."""
from pathlib import Path
import os
import math
import json
import torch
import numpy as np

from owner_panels import N,draw,model,prepare,read,digest,check,exclusive,numbers
from late_eval import apply
from origin_surface import Market
from owner_protocol import STEPS
from owner_predict import run
from owner_evaluate import score


@torch.no_grad()
def values():
    p,net,s=model(prepare(),draw())
    pay=apply(read("origin-plans.json"),s,"plans")[0][0]["optional"][1][5,s.r[2]]
    y=[]
    for hidden in (True,False):
        net.blind=hidden
        y.append(net.price(p,True,"on")[0][1].numpy())
    fine=np.where(pay[:,None],y[1],y[0])
    for active in (0,1):
        for i in range(5):
            idx=np.arange(i*N,(i+1)*N)
            features=p.features[p.tree.groups[-1][idx]].numpy()
            market=Market(features,np.full(N,1./N))
            r=(fine if active else y[0])[idx].copy()
            for high in range(1 if not i else 2):
                if high:
                    r[:,2:]-=active
                ce=market.scalar(r,np.full(N,bool(active)))
                yield (i,active,high),(ce,int(sum(pay[idx]))*active)


def profile(folder,refs):
    max_gap=0.
    max_units=0
    counts=[]
    for schedule in (0,1):
        for action,act in enumerate(("abstain","read")):
            root=folder/("tensor-%s-%s"%(schedule,action))
            root.mkdir(mode=0o700)
            exclusive(root/"schedule",str(schedule).encode())
            for index,step in enumerate((0,2,4,5,7)):
                high=0 if index==0 else int((index>=3)^bool(schedule))
                name=STEPS[step]
                sha=run(root,name,act)
                raw=score(root,name,act,sha)
                receipt,meta,ce,label,sent=read(root/(name+".score"))
                ref,n=refs[index,action,high]
                check([index,act,high*256]==meta and label==raw and sha==receipt and sent==n,"cases")
                max_gap=max(max_gap,abs(ref-ce))
                max_units=max(max_units,abs(raw-round((.5+math.atan(ref)/math.pi)*2**32)))
                counts.append((index,action,high,sha,ce,raw))
                if index in (2,4):
                    check(run(root,name,act,True)==sha and score(root,name,act,sha,True)==raw,"replay")
    check(max_gap<1.e-6 and max_units<1400,"tensor comparison")
    print(len(counts),max_gap,max_units)
    exclusive(folder/"tensor-reference.json",numbers(dict(n=len(counts),ce_gap=max_gap,
                                                   integer_gap=max_units,results=counts)))


if __name__=="__main__":
    import sys
    os.umask(0o077)
    profile(Path(sys.argv[1]),dict(values()))
