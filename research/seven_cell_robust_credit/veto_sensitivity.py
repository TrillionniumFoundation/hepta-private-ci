"""Reprice frozen actions and aggregate changes by original future row."""
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from circuit import digest
from evaluate import require
from veto import HERE, FILES


def count(losses,margin,strict=False):
    # Smallest number of original rows needed to move a margin to <=0
    # (strictly below zero if strict is True).
    for k,amount in enumerate([0,*sorted(losses,reverse=True)]):
        margin-=amount
        if (margin<0 if strict else margin<=0):
            return k
    return None


def main(root):
    io=json.loads((HERE/"veto_io.json").read_bytes())
    claims=json.loads((HERE/"veto_results.json").read_bytes())
    predictions={}
    for arm in ("combined","veto"):
        path=root/(arm+".out")
        require(digest(path)==io["arms"][arm]["sha256"][-1],"output pin")
        predictions[arm]=json.loads(path.read_bytes())
    source={}
    means=[]
    for_rows=[]
    for_equal=[]
    with np.load(root/"sealed.npz",allow_pickle=False) as answers, np.load(root/"visible.npz",allow_pickle=False) as visible:
        for i,(name,*_) in enumerate(FILES):
            panel=claims["panels"][name]
            p,q=[panel["raw"][a] for a in ("combined","veto")]
            value=q[2]-p[2]
            fee=p[1]-q[1]
            n=panel["rows"]
            base=answers[f"{i}_0"]
            classes=set(visible[f"{i}_0_y"].tolist())
            width=max(classes)+1
            require(classes==set(range(width)) and 64*len(base)==n,"class and row count")
            effects=np.zeros((len(base),width+1),dtype=np.int64)
            for seed,metric in np.ndindex(32,2):
                k=f"{i}_{seed}"
                require(np.array_equal(base,answers[k]),"label identity")
                require(np.array_equal(visible[f"{i}_0_y"],visible[k+"_y"]),"class identity")
                for arm,sign in (("combined",-1),("veto",1)):
                    row=predictions[arm][i*64+seed*2+metric]
                    require(row[:2]==[k,metric],"index")
                    effects[np.arange(len(base)),row[2]]+=sign
            current=effects[np.arange(len(base)),base]
            require(int(current.sum())==q[0]-p[0],"coupling")
            lower=np.minimum(current,effects[:,:width].min(1))
            losses=(16*(current-lower)).tolist()
            for_rows.extend(losses)
            for_equal.extend(Fraction(loss,n) for loss in losses)
            means.append(Fraction(value,n))
            require(fee>0,"no cancellations")
            source[name]=dict(net=value,delta_per_position=value/n,fee_threshold=str(Fraction(value-fee,-fee)),
                rows=len(base),nonzero_loss=sum(s>0 for s in losses),max_loss=max(losses),
                lose_positive=count(losses,value),breach_floor=count(losses,Fraction(value)+Fraction(n,50),True))
    total=sum(r["net"] for r in source.values())
    raw_min=count(for_rows,total)
    mean_min=count(for_equal,sum(means))
    need=max(0,sum(r["net"]>0 for r in source.values())-4)
    cost=sorted(r["lose_positive"] for r in source.values() if r["net"]>0 and r["lose_positive"] is not None)
    break_wins=sum(cost[:need]) if len(cost)>=need else None
    floors=[r["breach_floor"] for r in source.values() if r["breach_floor"] is not None]
    breaks=dict(raw=raw_min,equal=mean_min,wins=break_wins,floor=min(floors) if floors else None)
    q,p,z=[claims["result"][k]["total"] for k in ("veto","combined","never")]
    rate=sum(sum(s*d for s,d in zip(signs,means,strict=True))>=sum(means)
             for signs in product((-1,1),repeat=6))
    return dict(source=source, net=total, minimum_changed_labels=breaks,
        deleted_one_means=[float((sum(means)-d)/5) for d in means],
        min_fee=str(Fraction(16*(p[0]-q[0]),p[1]-q[1])),
        max_fee=str(Fraction(16*(q[0]-z[0]),q[1])), sign_tail=str(Fraction(rate,64)),
        maximum_loss_for_k={k:sum(sorted(for_rows,reverse=True)[:k]) for k in (1,2,3,4,5,10)})


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
