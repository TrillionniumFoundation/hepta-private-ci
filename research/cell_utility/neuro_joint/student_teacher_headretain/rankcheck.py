"""No LP. Read integer dependencies, check span by rational elimination and verify every candidate."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from . import verify as v

r,m,c,g,check=v.r,v.m,v.c,v.g,v.check
NAMES=("first_flat","first_pivot","last_flat","last_pivot")


def rational_rank(rows):
    front={}
    for row in rows:
        state={j:F(int(v)) for j,v in enumerate(row) if v}
        while state:
            k=min(state)
            if k not in front:
                front[k]={j:v/state[k] for j,v in state.items()}
                break
            factor=state[k]
            for j,val in front[k].items():
                state[j]=state.get(j,0)-factor*val
                if not state[j]:
                    del state[j]
    return len(front)


def validate(a,h,q,w,d,proposal,forced,rank):
    u=np.array(proposal["direction"],np.int64)
    pivots=proposal["pivots"]
    check(len(pivots)==len(set(pivots))==rank and all(0<=j<85 for j in pivots))
    check(rational_rank(a[forced][:,pivots])==rank)
    check(abs(u).max()<=g.CAP and abs(w).max()<=g.CAP)
    gain=a@u
    check(gain.min()>=0 and np.flatnonzero(gain==0).tolist()==forced)
    check(not any(proposal["status"].values()))
    # Since R restricted to pivots has full column rank, the anchor is unique.
    # Recover the update scale from a free coordinate and test its preceding integer.
    free=sorted(set(range(85))-set(pivots))
    index=next(j for j in free if u[j])
    t,rest=np.divmod(w[:,index]-q[:,index],u[index])
    check(not rest.any() and (t>=0).all() and int(t.max())*int(abs(u).max())<1<<50)
    base=w-t[:,None]*u
    check(np.array_equal(base[:,free],q[:,free]))
    check((base@a[forced].T==0).all())
    slack=w@a.T-h
    check(slack.min()>=0 and ((slack[t>0]-gain)<0).any(axis=1).all())
    diff=abs(w-q)
    count=(diff>0).sum(axis=1)
    profile=dict(modified=int(count.sum()),least=int(count.min()),most=int(count.max()),
        total_l1=int(diff.sum()),largest=int(diff.max()),union=int((diff!=0).any(axis=0).sum()))
    check(profile==proposal["profile"] and np.array_equal(w,w[::-1]))
    return dict(steps=[int(t.min()),int(t.max())],positions=np.flatnonzero(diff.any(axis=0)).tolist())


def verify(a,h,q,d,record,weights,inputs):
    zero=set()
    for proof in record["proofs"]:
        check(proof and all(0<=i<len(a) and h[i]==0 and w>0 and type(w) is int for i,w in proof))
        for j in range(85):
            check(sum(int(a[i,j])*w for i,w in proof)==0)
        zero.update(i for i,w in proof)
    ids=sorted(zero)
    check(record["forced"]==ids)
    e=a[ids]
    distinct=np.unique(q,axis=0)
    rank=rational_rank(e)
    lower=rational_rank(e@distinct.T)
    check((rank,lower)==(record["rank"],record["shared_lower"]))
    expected=v.raw.rate(inputs,d[None,:])
    profiles={}
    for name,w in zip(NAMES,weights,strict=True):
        info=record["proposals"][name]
        profiles[name]=validate(a,h,q,w,d,info,ids,rank)
        scored=v.raw.rate(inputs,np.unique(w,axis=0))
        check(v.raw.matches(scored,expected).all())
    return dict(rank=rank,lower=lower,zero=len(ids),anchors=profiles)


def run(repo,reference,archive):
    stamp=c.tick()
    data=json.loads((g.HERE/"rank.json").read_text())
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    raw=archive.read_bytes()
    check(g.sha256(raw).hexdigest()==data["digest"])
    models=np.frombuffer(raw,dtype="<i4").reshape(2,4,433,85).astype(np.int64)
    costs=dict(setup=c.time_since(stamp))
    reports={}
    for mode,weights in zip(m.MODES,models,strict=True):
        now=c.tick()
        keys=r.keys_for(cases,mode)
        d=r.direction(mode)
        a,h,_=v.rows(keys,d)
        reports[mode]=verify(a,h,q,d,data["results"][mode],weights,v.raw.blocks(keys))
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(stamp)
    return dict(archive=data["digest"],results=reports),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
