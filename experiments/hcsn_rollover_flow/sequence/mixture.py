"""Sharp finite-mixture sensitivity of archived paired per-file byte losses."""
import csv
from fractions import Fraction as Q
import io
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

HERE=Path(__file__).resolve().parent
RUNS=(("transfer","tune_hx",6),("quote","quote",6),("intervene","quote",6),("root","implicit",4))
ZERO=Q(0)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def stress(v,p,radius):
    """Maximize expected v using TV <= radius. Positive mass goes to an argmax."""
    rank=sorted(range(len(v)),key=v.__getitem__)
    j=rank[-1]
    q=list(p)
    for i in rank:
        if i==j or v[i]==v[j] or radius==0:
            break
        t=min(radius,q[i])
        q[i]-=t
        q[j]+=t
        radius-=t
    assert sum(q)==1 and min(q)>=0
    return dot(q,v)


def nearest(v,p):
    # Smallest TV radius that can erase a strictly negative advantage.
    gap=-dot(p,v)
    assert gap>=0
    if gap==0:
        return ZERO
    if max(v)<0:
        return None
    tv=ZERO
    for x,mass in sorted(zip(v,p,strict=True)):
        per=max(v)-x
        if per==0:
            break
        if mass*per>=gap:
            tv+=gap/per
            assert stress(v,p,tv)==0
            return tv
        gap-=mass*per
        tv+=mass
    raise AssertionError("feasible but missing reversal")


def independent(v,p,tv):
    # A different LP implementation from the constructive rational proof.
    n=len(p)
    a=np.asarray(v,dtype=float)
    weights=np.asarray(p,dtype=float)
    eye=np.eye(n)
    costs=np.r_[np.zeros(n),np.full(n,.5)]
    le=np.vstack((np.c_[eye,-eye],np.c_[-eye,-eye],np.r_[-a,np.zeros(n)]))
    result=linprog(costs,A_ub=le,b_ub=np.r_[weights,-weights,0.],
                   A_eq=[np.r_[np.ones(n),np.zeros(n)]],b_eq=[1.],method="highs")
    if tv is None:
        assert result.status==2 and max(v)<0
    else:
        assert result.success and abs(result.fun-float(tv))<1.e-8


def loss(rows,mode):
    return {r["seed"]:r["files"] for r in rows if "seed" in r and r["mode"]==mode}


def run():
    out=io.StringIO()
    csvout=csv.writer(out,lineterminator="\n")
    csvout.writerow("run,reference,other,seeds,weight,ref_bpb,other_bpb,difference,minus_10pct,plus_10pct,tv_tie,seed_wins,range_low,range_high,delete_min,delete_max".split(","))
    fmt=lambda x:f"{float(x):.9f}" if x is not None else "unattainable"
    baseline=None
    for stem,ref,count in RUNS:
        rows=[json.loads(s,parse_float=Q) for s in (HERE/(stem+".jsonl")).read_text().splitlines()]
        data=rows[0]["data"][2:]
        if baseline is None:
            baseline=data
        assert data==baseline and len(data)==17
        blocks=[n//24 for n,_ in data]
        assert sum(blocks)*24==5832 and min(blocks)>0
        values={r["mode"] for r in rows if "seed" in r}
        assert sum("seed" in r for r in rows)==len(values)*count
        a=loss(rows,ref)
        for model in sorted(values-{ref}):
            b=loss(rows,model)
            assert len(a)==count and a.keys()==b.keys()
            avg=lambda scores: [sum(col)/count for col in zip(*scores.values(),strict=True)]
            left,right=avg(a),avg(b)
            gap=[x-y for x,y in zip(left,right,strict=True)]
            assert len(gap)==17
            for name,p in (("file",[Q(1,17)]*17),("byte",[Q(k,sum(blocks)) for k in blocks])):
                d=dot(p,gap)
                v=gap if d<=0 else [-z for z in gap]
                tv=nearest(v,p)
                independent(v,p,tv)
                low=-stress([-z for z in gap],p,Q(1,10))
                high=stress(gap,p,Q(1,10))
                assert low<=d<=high
                assert (low<=0<=high)==(tv is not None and tv<=Q(1,10))
                deletion=[(d-z*m)/(1-m) for z,m in zip(gap,p,strict=True)]
                wins=sum(dot(p,a[k])<dot(p,b[k]) for k in a)
                csvout.writerow([stem,ref,model,count,name,*map(fmt,[dot(p,left),dot(p,right),d,low,high,tv]),
                                 wins,*map(fmt,[min(gap),max(gap),min(deletion),max(deletion)])])
    return out.getvalue()


if __name__=="__main__":
    assert __debug__
    data=run()
    f=HERE/"mixture.csv"
    if "--write" in sys.argv:
        f.write_text(data)
    assert f.read_text()==data and len(data.splitlines())==29
    print("Checked 28 paired finite-mixture TV radii against independent LPs.")
