"""A single allowed coordinate set for all archived heads. Directions remain version-specific."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,linprog,milp

from . import fit

g,r,m,c,d,p,check=fit.g,fit.r,fit.m,fit.c,fit.d,fit.prior,fit.check
MAX_TRIALS=2048
EVEN=int("01"*85,2)


def unsigned(tag):
    return (tag|(tag>>1))&EVEN


def initial(a,h,bases,saved,mode,individual):
    signed=fit.setup(a,h,bases,saved,mode)
    whole={int(unsigned(mask)) for lists in signed for mask in lists}
    for terms in individual["cuts"]:
        tag,eligible=p.cuts(terms,a,h,bases)
        check(eligible)
        whole.add(unsigned(tag))
    check(0 not in whole)
    return whole


def dual(a,h,model,selected,template):
    # This is an equality on the selected columns: either direction must be ruled out.
    n=a.shape[1]
    lhs=np.c_[a[:,selected].T,np.zeros((len(selected),n))]
    rhs=np.zeros(len(template))
    rhs[-1]=1
    gap=h-a@model
    result=linprog(np.r_[-gap,np.zeros(n)],A_ub=template,b_ub=rhs,
                   A_eq=lhs,b_eq=np.zeros(len(lhs)),method="highs")
    if not result.success or result.fun>=-1e-8:
        return None
    weights=d.eq.integerize(result.x[:len(a)])
    terms=[[i,w] for i,w in enumerate(weights) if w]
    if not terms or any(w<1 for _,w in terms):
        return None
    tag,eligible=p.cuts(terms,a,h,model[None])
    if not eligible or any(unsigned(tag)>>(2*j)&1 for j in selected):
        return None
    return terms


def proposal(a,h,model,ids):
    n=len(ids)
    if not n:
        return model.copy() if (a@model>=h).all() else None
    lhs=np.c_[a[:,ids],-a[:,ids]]
    rhs=h-a@model
    bounds=np.r_[g.CAP-model[ids],g.CAP+model[ids]]
    result=linprog(np.ones(2*n),A_ub=-lhs,b_ub=-rhs,bounds=np.c_[np.zeros(2*n),bounds],method="highs")
    if not result.success:
        return None
    for index in range(2):
        if index:
            result=milp(np.ones(2*n),integrality=1,bounds=Bounds(0,bounds),
                        constraints=LinearConstraint(lhs,rhs,np.inf),options={"node_limit":512})
            if result.x is None:
                return None
        out=model.copy()
        out[ids]+=np.rint(result.x[:n]-result.x[n:]).astype(np.int64)
        if abs(out).max()<=g.CAP and (a@out>=h).all():
            return out
    return None


def search(proc,a,h,bases,groups,known,earlier,limit=MAX_TRIALS):
    costs=Counter()
    pre=d.template(a)
    mask=np.flatnonzero((known!=bases).any(axis=0)).tolist()
    ceiling=len(mask)
    best=known.copy()
    floor=max(earlier)
    candidates=sorted(range(len(bases)),key=lambda j:(-earlier[j],j))
    added=[]
    reason="exact"
    while floor<ceiling:
        status,answer,calls=fit.native.choose(proc,groups,floor)
        costs["nodes"]+=calls
        if status<0:
            reason="cap"
            break
        if status==0:
            floor+=1
            continue
        if len(added)>=limit:
            reason="iterations"
            break
        ids=fit.native.fields(answer)
        check(len(ids)<=floor and all(0<=j<85 for j in ids))
        proposed=np.empty_like(known)
        for k,i in enumerate(candidates):
            base=bases[i]
            costs["primal"]+=1
            out=proposal(a,h,base,ids)
            if out is not None:
                proposed[i]=out
                continue
            costs["dual"]+=1
            proof=dual(a,h,base,ids,pre)
            if proof is None:
                reason="unknown"
                break
            tag,eligible=p.cuts(proof,a,h,base[None])
            key=unsigned(tag)
            check(eligible and not key&answer and key not in groups)
            added.append([i,proof])
            groups.add(key)
            # Failing bases move to the front to avoid repeating successful LPs.
            candidates.insert(0,candidates.pop(k))
            break
        else:
            best=proposed
            mask=ids
            ceiling=len(ids)
            check(ceiling==floor)
            break
        if reason=="unknown":
            break
    check(ceiling>=floor and np.isin(np.flatnonzero((best!=bases).any(axis=0)),mask).all())
    check(abs(best).max()<=g.CAP and (best@a.T>=h).all())
    return best,dict(positions=mask,lower=floor,upper=ceiling,cuts=added,reason=reason,cost=dict(costs))


def run(repo,reference,archive):
    stamp=c.tick()
    hashes,saved=fit.inputs()
    raw=(fit.native.HERE/"all.json").read_bytes()
    prior=json.loads(raw)
    check(prior["files"]==hashes)
    q=r.inputs(reference)
    bases,rev=np.unique(q,axis=0,return_inverse=True)
    cases=g.source.b.groups(repo)
    costs=dict(prepare=c.time_since(stamp))
    tick=c.tick()
    proc=fit.native.build()
    costs["build"]=c.time_since(tick)
    result={}
    with archive.open("xb") as out:
        for mode in m.MODES:
            tick=c.tick()
            d=r.direction(mode)
            a,h,_=g.table(r.keys_for(cases,mode),d)
            data=prior["results"][mode]
            groups=initial(a,h,bases,saved,mode,data)
            earlier=[entry[0] for entry in data["records"]]
            aux=saved["rank.json"]["results"][mode]
            name="last_pivot" if mode=="prefix" else "last_flat"
            u=np.array(aux["proposals"][name]["direction"],np.int64)
            pivots,form=fit.eq.eliminate(a[aux["forced"]],reversed(range(85)))
            known,_=fit.eq.update(bases,a,h,d,u,pivots,form)
            setup=c.time_since(tick)
            tick=c.tick()
            selected,info=search(proc,a,h,bases,groups,known,earlier)
            solve=c.time_since(tick)
            tick=c.tick()
            stream=selected[rev.ravel()]
            info["profile"]=g.description(q,stream,a,h)
            out.write(stream.astype("<i4").tobytes())
            result[mode]=info
            costs[mode]=dict(setup=setup,solve=solve,validate_write=c.time_since(tick))
    digest=sha256(archive.read_bytes()).hexdigest()
    costs["total"]=c.time_since(stamp)
    return dict(prior=sha256(raw).hexdigest(),digest=digest,results=result,limit=MAX_TRIALS),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
