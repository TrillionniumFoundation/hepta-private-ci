"""Independent integer check of verified pure score orders, coordinate and packing obstructions."""
import json
from pathlib import Path
import sys

import numpy as np

from . import core as g
from ..student_teacher_headscale import verify as raw

r,m,c,check=g.r,g.m,g.c,g.check


def rows(keys,d):
    inequalities={}
    duplicate=None
    for k,((_,actions),_) in enumerate(keys):
        x=np.asarray(actions,np.int64)
        best=(x@d).argmax()
        for j,v in enumerate(x):
            if j!=best:
                delta=tuple((x[best]-v).tolist())
                inequalities[delta]=max(inequalities.get(delta,0),int(j<best))
            for i in range(j):
                if duplicate is None and (x[i]==v).all():
                    duplicate=[k,i,j]
    a=np.array(sorted(inequalities),np.int64)
    h=np.array([inequalities[tuple(v)] for v in a],np.int64)
    return a,h,duplicate


def review(entries,q,a,h,d):
    ids=np.array(entries["fixed_proof"])
    check(len(ids)==len(q))
    for base,k in zip(q,ids,strict=True):
        if k>=0:
            check((a[k,d!=0]==0).all() and a[k]@base<h[k])
        else:
            check(not ((a@base<h)&(a[:,d!=0]==0).all(axis=1)).any())
    check((ids>=0).sum()==entries["blocked"])
    weights=np.unique(q,axis=0)
    counts=[]
    for group,w in zip(entries["packing"],weights,strict=True):
        check(all(k>=0 and int(a[k]@w)<int(h[k]) for k in group))
        check(((a[group]!=0).sum(axis=0)<=1).all())
        counts.append(len(group))
    check(min(counts)==entries["min_lower"] and max(counts)==entries["max_lower"])
    check(np.flatnonzero((a!=0).any(axis=0)).tolist()==entries["active"])
    tie=a@d==0
    check(int(tie.sum())==entries["ties"])
    check(np.flatnonzero((a[tie]!=0).any(axis=0)).tolist()==entries["ties_active"])
    reverse=set(tuple(x) for x in a.tolist())
    check(sum(any(x) and tuple(-v for v in x) in reverse for x in reverse)==2*entries["paired"])
    check(len(h)==entries["constraints"] and len(counts)==entries["versions"])


def compare(inputs,d,q,models,report):
    expected=raw.rate(inputs,d[None,:])
    old=raw.rate(inputs,q)
    stats={}
    for name,w in zip(g.METHODS,models,strict=True):
        check(abs(w).max()<=8<<24 and np.array_equal(w,w[::-1]))
        unique,idx,rev=np.unique(w,axis=0,return_index=True,return_inverse=True)
        check(np.array_equal(w,unique[rev.ravel()]))
        now=raw.rate(inputs,unique)
        check(raw.matches(now,expected).all())
        changes=abs(q-w)
        cnt=(changes!=0).sum(axis=1)
        result=dict(modified=int(cnt.sum()),least=int(cnt.min()),most=int(cnt.max()),
            total_l1=int(changes.sum()),largest=int(changes.max()),union=int((changes!=0).any(axis=0).sum()))
        check(report["proposals"][name]==result)
        stats[name]=dict(distinct=len(idx),best=int((cnt==(models[-1]!=q).sum(axis=1)).sum()))
    check(((models[-1]!=q).sum(axis=1)==(models[:-1]!=q).sum(axis=2).min(axis=0)).all())
    changed=sum(int((a.argmax(axis=2)!=b.argmax(axis=2)).sum()) for a,b in zip(old,expected,strict=True))
    return dict(changed=changed,models=stats)


def run(repo,reference,archive,proposals):
    tick=c.tick()
    report=json.loads((g.HERE/"survey.json").read_text())
    check(report["files"]==g.files())
    raw_bytes=proposals.read_bytes()
    check(report["digest"]==g.sha256(raw_bytes).hexdigest())
    models=np.frombuffer(raw_bytes,dtype="<i4").reshape(2,7,433,85).astype(np.int64)
    cases,q,edits=g.source.gather(repo,reference,archive)
    costs=dict(prepare=c.time_since(tick))
    results={}
    for mode,matrix,adapters in zip(m.MODES,models,edits,strict=True):
        now=c.tick()
        data=report["results"][mode]
        d=r.direction(mode)
        keys=r.keys_for(cases,mode)
        a,h,duplicate=rows(keys,d)
        check(data["duplicate"]==duplicate)
        review(data["statistics"],q,a,h,d)
        if duplicate is not None:
            j,left,right=duplicate
            v=np.array(keys[j][0][1],np.int64)
            check((v[left]==v[right]).all() and left<right)
            check((adapters["record"][:,-1]>0).all())
        inputs=raw.blocks(keys)
        results[mode]=compare(inputs,d,q,matrix,data)
        results[mode]["strict_conflict"]=duplicate
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(tick)
    return dict(certificate=report["digest"],results=results),costs


if __name__=="__main__":
    check(len(sys.argv)==6)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
