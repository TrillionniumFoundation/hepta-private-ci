"""Verify the inclusive extrema by testing their predecessors and successors, without division."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_teacher_headscale import verify as replay
from . import run as build

m,r,c,check=replay.m,replay.r,replay.c,replay.check
CAP=8<<24
NAMES=("strict","winners","both","exact")
K=np.arange(1,7)
OFF=1<<55


def price(step):
    return np.asarray(step)[:,None]*K


def requirements(candidate,reference):
    # Distance k = 1,...,6. Aggregate raw inequalities, not integer endpoint formulas.
    n=len(candidate[0])
    left=np.full((4,n,6),-OFF,np.int64)
    right=-left
    for x,y in zip(candidate,reference,strict=True):
        check(abs(x).max()<1<<50 and abs(y).max()<1<<50)
        best=y.argmax(axis=2)
        for k in range(1,x.shape[-1]):
            for i in range(x.shape[-1]-k):
                j=i+k
                ask=x[:,:,j]-x[:,:,i]
                p=y[:,:,i]>y[:,:,j]
                q=y[:,:,i]<y[:,:,j]
                fixed=y[:,:,i]==y[:,:,j]
                cols=[
                    (p,ask+1,q,ask-1),
                    (best==i,ask,best==j,ask-1),
                    (fixed,ask,fixed,ask)]
                for u,(l,lo,h,hi) in zip((0,1,3),cols,strict=True):
                    left[u,:,k-1]=np.maximum(left[u,:,k-1],np.max(lo,axis=1,where=l,initial=-OFF))
                    right[u,:,k-1]=np.minimum(right[u,:,k-1],np.min(hi,axis=1,where=h,initial=OFF))
    left[2]=np.maximum(left[0],left[1])
    right[2]=np.minimum(right[0],right[1])
    left[3]=np.maximum(left[3],left[0])
    right[3]=np.minimum(right[3],right[0])
    return left,right


def endpoints(lower,upper,receipt,valid,p):
    lo,hi,near=receipt.T
    check((lo>=0).all() and (hi<=CAP).all() and abs(receipt).max()<1<<55)
    check((price(lo)>=lower).all() and (price(hi)<=upper).all())
    check(((lo==0)|(price(lo-1)<lower).any(axis=1)).all())
    check(((hi==CAP)|(price(hi+1)>upper).any(axis=1)).all())
    good=(lo<=hi)&valid
    check((near[~good]==-1).all())
    check(((lo[good]<=near[good])&(near[good]<=hi[good])).all())
    check(((near<=p)|(lo==near)|~good).all() and ((near>=p)|(hi==near)|~good).all())
    choices=near-p
    valid_deltas=choices[good]
    if valid.all():
        joint=[int(max(lo-p)),int(min(hi-p))]
    else:
        joint=None
    def accepts(charge):
        passes=(price(charge)>=lower).all(axis=1)&(price(charge)<=upper).all(axis=1)
        return int((passes&valid&(charge>=0)&(charge<=CAP)).sum())
    return dict(ok=int(good.sum()),unchanged=accepts(p),pure=accepts(np.zeros(len(p),np.int64)),
                plus_one=accepts(p+1),moved=int((valid_deltas!=0).sum()),common=joint,
                l1=int(abs(valid_deltas).sum()),maximum_abs=int(abs(valid_deltas).max()) if good.any() else None,
                minimum=int(valid_deltas.min()) if good.any() else None,
                maximum=int(valid_deltas.max()) if good.any() else None)


def contradictions(a,b,repeat):
    opposite=np.zeros(len(repeat),np.int64)
    moved=np.zeros(len(repeat),np.int64)
    for x,y in zip(a,b,strict=True):
        moved+=(x.argmax(axis=2)!=y.argmax(axis=2)).sum(axis=1)
        for j in range(x.shape[-1]):
            for i in range(j):
                opposite+=(np.sign(x[:,:,i]-x[:,:,j])*np.sign(y[:,:,i]-y[:,:,j])==-1).sum(axis=1)
    return dict(opposite=int(opposite@repeat),opposite_heads=int((opposite>0)@repeat),
                winner_moves=int(moved@repeat),winner_heads=int((moved>0)@repeat))



def audit(cases,q,edits,raw,mode,report):
    weights,idx,rev,repeat=np.unique(q,axis=0,return_index=True,return_inverse=True,return_counts=True)
    rev=rev.ravel()
    check(np.array_equal(edits,edits[idx][rev]))
    inputs=replay.blocks(r.keys_for(cases,mode))
    w=edits[idx]["effective"]
    p=edits[idx]["record"][:,-1]
    target=replay.rate(inputs,w,p)
    check(report["conflict"]==contradictions(replay.rate(inputs,weights),target,repeat))
    equality_count={}
    offsets={}
    for n,data in zip(replay.DIVISORS,raw,strict=True):
        check(np.array_equal(data,data[idx][rev]))
        rounded=replay.rounded(w,n)
        base=replay.rounded(p,n)
        fits=np.all(abs(rounded)<=CAP,axis=1)[rev]
        demand,supply=requirements(replay.rate(inputs,rounded),target)
        saved=report["grid"][str(n)]
        check(saved["fit"]==int(fits.sum()))
        offsets[n]=[]
        for k,name in enumerate(NAMES):
            summary=endpoints(demand[k][rev],supply[k][rev],data[:,k],fits,base[rev])
            check(summary==saved["intervals"][name])
            offsets[n].append((data[:,k,:2]-base[rev,None]) if fits.all() else None)
        exact=data[:,3]
        equality_count[n]=int(((exact[:,0]==exact[:,1])&fits).sum())
    return offsets,equality_count


def run(repo,reference,archive,receipt):
    tick=c.tick()
    result=json.loads((build.HERE/"results.json").read_text())
    check(result["files"]==build.files())
    raw=receipt.read_bytes()
    check(sha256(raw).hexdigest()==result["digest"])
    records=np.frombuffer(raw,dtype="<i8").reshape(2,len(replay.DIVISORS),433,4,3)
    cases,q,edits=build.v.old.gather(repo,reference,archive)
    costs=dict(setup=c.time_since(tick))
    collections=[]
    unique={}
    for mode,data,models in zip(m.MODES,records,edits,strict=True):
        now=c.tick()
        info,counts=audit(cases,q,models,data,mode,result["reports"][mode])
        unique[mode]=counts
        collections.append(info)
        costs[mode]=c.time_since(now)
    witnesses={}
    for n in replay.DIVISORS:
        witnesses[n]={}
        for j,name in enumerate(NAMES):
            arrays=[group[n][j] for group in collections]
            saved=result["common"][str(n)][name]
            if any(a is None for a in arrays):
                check(saved is None)
                continue
            x=np.concatenate(arrays)
            a,b=int(x[:,0].argmax()),int(x[:,1].argmin())
            check([int(x[a,0]),int(x[b,1])]==saved)
            witnesses[n][name]=[a,b]
    costs["total"]=c.time_since(tick)
    return dict(digest=result["digest"],unique_exact=unique,extrema_rows=witnesses),costs


if __name__=="__main__":
    check(len(sys.argv)==6)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
