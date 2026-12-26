"""Independent checker. Reconstruct cuts on original rows and test the predecessor budget."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import fit

r,m,c,g,p,check=fit.r,fit.m,fit.c,fit.g,fit.prior,fit.check


def load_rows(a,h,models,database,mode):
    clauses=[set() for _ in range(len(models))]
    for raw in database["signed.json"][mode]["proofs"]:
        for i,j in raw:
            check(0<=i<=j<len(a))
            add(clauses,a,h,models,[[i,1],[j,1]])
    for k,violations in enumerate((a@models.T)<h[:,None]):
        clause=tag(a[k])
        for i in np.flatnonzero(violations):
            clauses[i].add(clause)
    for terms in database["dual.json"]["results"][mode]["cuts"]:
        add(clauses,a,h,models,terms)
    return clauses


def tag(coefficients):
    mask=0
    for j,z in enumerate(coefficients):
        if z:
            mask|=1<<(2*j+int(z<0))
    return mask


def add(clauses,a,h,models,terms):
    check(terms)
    combo=[0]*85
    boundary=0
    for k,w in terms:
        check(type(k) is int and 0<=k<len(a) and type(w) is int and w>0)
        boundary+=w*int(h[k])
        for j,number in enumerate(a[k]):
            combo[j]+=w*int(number)
    key=tag(combo)
    check(key)
    nonzero=[(j,v) for j,v in enumerate(combo) if v]
    touched=set()
    for i,x in enumerate(models):
        if sum(v*int(x[j]) for j,v in nonzero)<boundary:
            clauses[i].add(key)
            touched.add(i)
    return touched


def receipt(x,edits,amount):
    used=set()
    out=x.copy()
    for j,v in edits:
        check(type(j) is int and 0<=j<85 and type(v) is int and abs(v)<=1<<27)
        check(v!=x[j] and j not in used)
        out[j]=v
        used.add(j)
    check(len(used)==amount)
    return out


def brackets(x,guide,keys,mode,prior,info):
    models,inverse,freq=np.unique(x,axis=0,return_inverse=True,return_counts=True)
    a,h,_=p.v.rows(keys,guide)
    clauses=load_rows(a,h,models,prior,mode)
    outputs=[]
    visits=[]
    location=0
    totals=Counter()
    actions=p.v.raw.blocks(keys)
    expected=p.v.raw.rate(actions,guide[None,:])
    for i,(lower,upper,why,changes,start,end,nodes) in enumerate(info["records"]):
        check(0<=lower<=upper<=85 and start==location<=end<=len(info["cuts"]) and end-start<=128)
        check(why in ("exact","cap","iterations","not_certified") and (why=="exact")== (lower==upper))
        if why=="iterations":
            check(end-start==128)
        for rule in info["cuts"][start:end]:
            check(i in add(clauses,a,h,models,rule))
        location=end
        w=receipt(models[i],changes,upper)
        check((a@w>=h).all())
        outputs.append(w)
        found,n=p.exists(clauses[i],lower-1) if lower else (False,0)
        check(not found)
        visits.append(n)
        totals[str(lower)+"-"+str(upper)]+=int(freq[i])
    check(location==len(info["cuts"]) and totals==info["times"])
    computed=np.array(outputs,np.int64)
    check(p.v.raw.matches(p.v.raw.rate(actions,computed),expected).all())
    summary=dict(states=sum(visits),peak=max(visits),times=dict(totals))
    if len(outputs)==len(models):
        sequence=computed[inverse.ravel()]
        check(np.array_equal(sequence,sequence[::-1]))
        diff=abs(sequence-x)
        summary.update(digest=sha256(sequence.astype("<i4").tobytes()).hexdigest(),
            positions=int((diff!=0).any(axis=0).sum()),modified=int((diff!=0).sum()),
            l1=int(diff.sum()),largest=int(diff.max()))
    return summary


def run(repo,reference,which):
    start=c.tick()
    hashes,data=fit.inputs()
    raw=(fit.native.HERE/(which+".json")).read_bytes()
    result=json.loads(raw)
    check(hashes==result["files"] and result["limit"]==128 and result["calls"]==2_000_000)
    cases=g.source.b.groups(repo)
    q=r.inputs(reference)
    check(result["versions"]==(1 if which=="pilot" else len(np.unique(q,axis=0))))
    costs=dict(setup=c.time_since(start))
    output={}
    for mode in m.MODES:
        now=c.tick()
        info=result["results"][mode]
        check(len(info["records"])==result["versions"])
        output[mode]=brackets(q,r.direction(mode),r.keys_for(cases,mode),mode,data,info)
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(start)
    return dict(bytes=len(raw),digest=sha256(raw).hexdigest(),report=output),costs


if __name__=="__main__":
    check(len(sys.argv)==5 and sys.argv[4] in ("pilot","all"))
    m.p.emit(*run(*map(Path,sys.argv[2:4]),sys.argv[4]),Path(sys.argv[1]))
