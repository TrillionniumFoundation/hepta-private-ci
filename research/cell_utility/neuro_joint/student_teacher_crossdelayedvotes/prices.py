"""Common nonnegative prices against all smaller-source challengers in either order."""
from fractions import Fraction as F
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import resource
import zlib
import numpy as np
from scipy.optimize import linprog
from .score import HERE,QUOTAS,STUDENTS,RULES,check

AXES=("labels","feedback_bytes","binding_bytes","counter_updates","state_writes","persistent_bytes","common_wire")
COLUMNS=6


def panel():
    scores=json.loads((HERE/"scores.json").read_bytes())
    actions=(HERE/"actions.json").read_bytes()
    check(scores["source"]==sha256(actions).hexdigest())
    charges=json.loads(actions)["conditions"]
    order=["forward","reverse"]
    for domain in sorted({k.split("/")[0] for k in charges}):
        arrays=[]
        for d in order:
            key=domain+"/"+d
            record=charges[key]
            rows=zlib.decompress(b64decode(record["meters"],validate=True))
            digest,packed=scores["conditions"][key]
            gains=zlib.decompress(b64decode(packed,validate=True))
            check(sha256(gains).hexdigest()==digest and sha256(rows).hexdigest()==record["invoice_hash"])
            raw=np.frombuffer(gains,dtype="<i4").reshape(-1,12,4)
            fees=np.frombuffer(rows,dtype="<u4").reshape(-1,16)
            sheet=[]
            for (i,q),values,fee in zip(enumerate(QUOTAS),raw,fees,strict=True):
                active,labels,wire,unique,linked,n,extra,*_=map(int,fee)
                check(labels==sum(q)*active and extra==2*n)
                for tag,(net,loss,alerts,hits) in enumerate(values):
                    k=tag//2
                    update=(0,unique,linked,linked,unique+linked,unique+2*linked)[k]
                    writes=unique+(n if k>=2 else 0) if k else 0
                    sheet.append([net,loss,labels,wire,extra if k>=2 else 0,update,writes,fee[k+10]])
            sheet.append([0]*8)
            arrays.append(sheet)
        yield domain,np.asarray(arrays,dtype=np.int64)


def pareto(layer,opponents):
    keep=[]
    for j in sorted(opponents,key=lambda i:(-layer[i,0],layer[i,2:].sum(),i)):
        if not any(np.all(layer[h,2:]<=layer[j,2:]) for h in keep):
            keep.append(j)
    return keep


def solve_basis(rows,values):
    if not rows:
        return None
    equations=[[F(int(x)) for x in row]+[F(int(b))] for row,b in zip(rows,values)]
    n=len(rows[0])
    for c in range(n):
        pivot=next((i for i in range(c,len(equations)) if equations[i][c]),None)
        if pivot is None:
            return None
        equations[pivot],equations[c]=equations[c],equations[pivot]
        equations[c]=[x/equations[c][c] for x in equations[c]]
        for i,row in enumerate(equations):
            if i!=c and row[c]:
                equations[i]=[a-row[c]*b for a,b in zip(row,equations[c])]
    if any(row[-1] for row in equations[n:]):
        return None
    return [row[-1] for row in equations[:n]]


def optimize(cost,gain,locations):
    c=np.zeros(7)
    c[-1]=-1
    raw=linprog(c,np.column_stack([cost,np.ones(len(gain))]),gain,
                bounds=[(0,None)]*6+[(None,None)],method="highs-ds",
                options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
    check(raw.success)
    # Solve the numerically suggested active equations over rationals.
    tight=np.flatnonzero(raw.ineqlin.residual<1e-7)
    active=np.flatnonzero(raw.x[:6]>1e-12)
    rows=[list(cost[i,active])+[1] for i in tight]
    point=solve_basis(rows,gain[tight])
    if point is None or min(point[:-1],default=F(0))<0:
        rates=[F(float(max(x,0))).limit_denominator(10**10) for x in raw.x[:6]]
    else:
        rates=[F(0)]*6
        for j,x in zip(active,point[:-1]):
            rates[j]=x
    lower=min(int(y)-sum(int(x)*p for x,p in zip(r,rates)) for r,y in zip(cost,gain))
    # Only nonnegative weights of sum one with a nonnegative weighted slope are usable.
    nz=np.flatnonzero(-raw.ineqlin.marginals>1e-13)
    slopes=cost[nz].T@(-raw.ineqlin.marginals[nz])
    equal=np.flatnonzero(abs(slopes)<1e-7)
    equations=[[1]*len(nz),*cost[nz][:,equal].T.tolist()]
    weights=solve_basis(equations,[1]+[0]*len(equal))
    if weights is None:
        weights=[F(float(-raw.ineqlin.marginals[i])).limit_denominator(10**10) for i in nz]
    if (not weights or min(weights)<0 or sum(weights)!=1 or
        any(sum(int(cost[i,j])*w for i,w in zip(nz,weights))<0 for j in range(6))):
        # Silence is always a valid upper bound, even if recovery fails.
        s=next(i for i,(d,w) in enumerate(locations) if w==SILENCE)
        nz=[s]
        weights=[F(1)]
    proof=[[*locations[i],str(w)] for i,w in zip(nz,weights) if w>0]
    upper=sum(int(gain[i])*w for i,w in zip(nz,weights))
    check(lower<=upper)
    return lower,rates,upper,proof


SILENCE=len(QUOTAS)*12


def interval(a,b):
    # a*t < b, t nonnegative. Report the excluded upper and zero membership.
    lo=F(0)
    hi=None
    zero=True
    for x,y in zip(a,b):
        x=int(x)
        y=int(y)
        if y<=0:
            zero=False
        if x==0:
            if y<=0:
                return None
        elif x>0:
            x=F(y,x)
            hi=x if hi is None or x<hi else hi
        elif y<=0:
            lo=max(lo,F(y,x))
    if hi is not None and lo>=hi:
        return None
    return lo,hi,zero


def unite(parts):
    merged=[]
    for low,high,zero in sorted(parts,key=lambda triple:triple[0]):
        if not merged or (merged[-1][1] is not None and low>=merged[-1][1]):
            merged.append([low,high,zero])
        else:
            was=merged[-1]
            was[2]|=zero
            was[1]=None if was[1] is None or high is None else max(was[1],high)
    return [[str(a),str(b) if b is not None else None,z] for a,b,z in merged]


def search(values,exact,protected,focus):
    options=[i for i in range(SILENCE)
             if (not exact or sum(QUOTAS[i//12])==12) and
                (not protected or not values[:,i,1].any())]
    rivals=[i for i in options if not min(QUOTAS[i//12])]+[SILENCE]
    selected=[i for i in options if min(QUOTAS[i//12]) and (not focus or i%12==11)]
    if not selected:
        return dict(candidates=0,rivals=len(rivals))
    labels=[(d,k) for d in range(2) for k in pareto(values[d],rivals)]
    lane,indices=map(np.asarray,zip(*labels))
    peers=values[lane,indices]
    advantage=values[:,:,0]-values[:,rivals,0].max(axis=1,keepdims=True)
    free=advantage.min(axis=0)
    winner=max(selected,key=lambda j:free[j])
    zero=int(free[winner])
    best=F(zero)
    rates=[F(0)]*COLUMNS
    limits=[]
    prices=[]
    direct=0
    segments=[[] for _ in AXES]
    for i in selected:
        a=values[lane,i,2:]-peers[:,2:]
        b=values[lane,i,0]-peers[:,0]
        dominated=int(b[(a>=0).all(axis=1)].min())
        if dominated>0:
            for k,slope in enumerate([*a.T,a[:,1]+a[:,2]]):
                clause=interval(slope,b)
                if clause:
                    segments[k].append(clause)
        if dominated<=best:
            direct+=1
            limits.append(F(dominated))
            continue
        lower,p,limit,proof=optimize(a,b,labels)
        if lower>best:
            best,rates,winner=lower,p,i
        prices.append([i,proof])
        limits.append(limit)
    check(best<=max(limits))
    return dict(candidates=len(selected),rivals=len(rivals),zero=zero,lower=str(best),upper=str(max(limits)),
                winner=[winner,QUOTAS[winner//12],STUDENTS[(winner%12)//2],RULES[winner%2]],
                rates=list(map(str,rates)),direct=direct,duals=prices,slices=list(map(unite,segments)))


def main(out):
    start,cpu=perf_counter_ns(),process_time_ns()
    results={}
    for intent,values in panel():
        for budget in ("exact","upto"):
            for mode in ("free","safe"):
                for restriction in ("primary","all"):
                    key="/".join((intent,budget,mode,restriction))
                    record=search(values,budget=="exact",mode=="safe",restriction=="primary")
                    results[key]=record
                    print(key,record.get("zero"),record.get("lower"),record.get("upper"),len(record.get("duals",[])),flush=True)
    with (out/"prices.json").open("x") as f:
        print(json.dumps(dict(axes=AXES,results=results),sort_keys=True,separators=(",",":")),file=f)
    with (out/"prices_runtime.json").open("x") as f:
        print(json.dumps(dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    import sys
    main(Path(sys.argv[2]))
