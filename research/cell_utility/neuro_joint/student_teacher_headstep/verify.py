"""Independent gap audit. Jump over intervals witnessed by currently winning illegal actions."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

from . import run as r

m,b,c,check=r.m,r.b,r.c,r.check
INDEX=np.arange(7,dtype=np.int64)
SENTINEL=-(1<<60)


def material(keys,d):
    total=len(keys)
    rows=np.zeros((total,7,85),dtype=np.int64)
    tally=np.zeros((total,7,9),dtype=np.int64)
    mask=np.zeros((total,7),dtype=bool)
    accept=np.zeros_like(mask)
    for j,((_,x),values) in enumerate(keys):
        n={1:1,3:2,7:3}[len(x)]
        priority=list(zip(*values,strict=True))
        for i,triplet in enumerate(priority):
            rows[j,i]=x[i]
            mask[j,i]=True
            accept[j,i]=triplet==max(priority)
            tally[j,i,3*(n-1):3*n]=triplet
    direction=rows@d
    benchmark=np.where(mask,direction,SENTINEL).argmax(axis=1)
    check(accept[np.arange(total),benchmark].all())
    return rows,tally,mask,accept,direction,benchmark


def chosen(values,mask):
    return np.where(mask,values,SENTINEL).argmax(axis=1)


def skip(scores,slopes,mask,allowed,limit):
    # Every forbidden winner j beats all legal actions through the first time a legal i
    # either strictly overtakes it or ties with earlier priority. Skip only justified points.
    t=jumps=0
    columns=np.arange(len(scores))
    while t<=limit:
        action=chosen(scores+t*slopes,mask)
        failed=~allowed[columns,action]
        if not failed.any():
            return t,jumps
        k=columns[failed]
        j=action[failed]
        speed=slopes[k]-slopes[k,j,None]
        deficit=scores[k,j,None]-scores[k]+(j[:,None]<INDEX)
        data=np.full(speed.shape,limit+1,dtype=np.int64)
        changing=(speed>0)&allowed[k]
        data[changing]=-((-deficit[changing])//speed[changing])
        past=int(data.min(axis=1).max())
        check(past>t)
        t=past
        jumps+=1
    return -1,jumps


def final_bad(scores,slopes,mask,allowed,limit):
    # Scan every forbidden action at the last time when faster legal actions might still lose.
    latest=-1
    for j in range(7):
        k=np.flatnonzero(mask[:,j]&~allowed[:,j])
        if not len(k):
            continue
        speed=slopes[k]-slopes[k,j,None]
        deficit=scores[k,j,None]-scores[k]+(j<INDEX)
        last=np.full(speed.shape,limit,dtype=np.int64)
        fast=(speed>0)&allowed[k]
        last[fast]=-((-deficit[fast])//speed[fast])-1
        test=np.minimum(last.min(axis=1),limit)
        # Exclude negative crossing times before multiplication.
        lost=(speed*np.maximum(test,0)[:,None]<deficit)|~allowed[k]
        last_valid=test[(test>=0)&lost.all(axis=1)]
        if len(last_valid):
            latest=max(latest,int(last_valid.max()))
    return latest+1 if latest<limit else -1


def ceiling(base,v):
    maximum=min((c.CAP-int(a) if b>0 else c.CAP+int(a))//abs(int(b))
                for a,b in zip(base,v,strict=True) if b)
    check(abs(base+maximum*v).max()<=c.CAP and abs(base+(maximum+1)*v).max()>c.CAP)
    return maximum


def validate(base,d,method,row,arrays):
    x,counts,mask,accept,margin,top=arrays
    src=base.copy()
    if method=="clear":
        src[d!=0]=0
    strict=method in ("folded","adapter")
    coefficient=7*d if strict else d
    slopes=7*margin-INDEX if strict else margin
    scores=x@src
    allowed=INDEX==top[:,None] if strict else accept
    if method=="direct":
        first=stable=upper=checks=0
    else:
        upper=c.INF-1 if method=="adapter" else ceiling(src,coefficient)
        first,checks=skip(scores,slopes,mask,allowed,upper)
        stable=final_bad(scores,slopes,mask,allowed,upper)
    first_out,permanent,maximum,reset,changed,l1,largest,penalty=row["record"].tolist()
    check((first,stable,upper,int(first<0))==(first_out,permanent,maximum,reset))
    check(penalty==(max(0,first) if strict else 0))
    result=d if method=="direct" or first<0 else src+first*coefficient
    check(np.array_equal(result,row["effective"]))
    diff=abs(result-base)
    check([int((diff!=0).sum()),int(diff.sum()),int(diff.max())]==[changed,l1,largest])
    if first>0:
        before=chosen(scores+(first-1)*slopes,mask)
        check(not allowed[np.arange(len(before)),before].all())
    check(4*85*int(abs(result).max())+6*penalty<-SENTINEL)
    act=chosen(x@result-penalty*INDEX,mask)
    n=np.arange(len(act))
    check(allowed[n,act].all())
    old=chosen(x@base,mask)
    return act,checks,counts[n,act].sum(axis=0),int((act!=old).sum()),int((act!=top).sum())


def audit(q,d,records,keys):
    arrays=material(keys,d)
    x,counts,mask,_,_,top=arrays
    expected=counts[np.arange(len(top)),top].sum(axis=0)
    details={}
    for method,models in zip(c.METHODS,records,strict=True):
        check(np.array_equal(models,models[::-1]))
        digest=sha256()
        seen={}
        changes=other=steps=0
        for base,row in zip(q,models,strict=True):
            identity=base.tobytes()
            if identity not in seen:
                verdict=validate(base,d,method,row,arrays)
                seen[identity]=row.tobytes(),verdict
            prior,(action,jumps,hits,moved,standalone)=seen[identity]
            check(prior==row.tobytes() and np.array_equal(hits,expected))
            digest.update(action.astype("u1").tobytes())
            changes+=moved
            other+=standalone
            steps+=jumps
        details[method]=dict(heads=len(seen),changed_actions=changes,versus_direct=other,steps=steps,
                             positive_witnesses=int((models["record"][:,0]>0).sum()),receipt=digest.hexdigest())
    return dict(target=expected.tolist(),models=details)


def run(repo,reference,archive):
    start=c.tick()
    report=json.loads((r.HERE/"results.json").read_bytes())
    check(report["files"]==r.files())
    raw=archive.read_bytes()
    check(sha256(raw).hexdigest()==report["digest"])
    blocks=np.frombuffer(raw,dtype=r.ARCHIVE).reshape(2,5,r.LENGTH)
    q=r.inputs(reference)
    data=b.groups(repo)
    prepare=c.time_since(start)
    now=c.tick()
    result={}
    for mode,records in zip(m.MODES,blocks,strict=True):
        result[mode]=audit(q,r.direction(mode),records,r.keys_for(data,mode))
    validation=c.time_since(now)
    times=json.loads((r.HERE/"runtime.json").read_bytes())
    aggregate={}
    for mode,entry in times["modes"].items():
        profile=entry["methods"]
        aggregate[mode]={key:np.median(samples,axis=0).tolist() for key,samples in profile.items()}
        for method in c.METHODS:
            delta=[x[-1][0]-base[-1][0] for x,base in zip(profile[method],profile["direct"],strict=True)]
            aggregate[mode][method].append([median(delta),sum(i<0 for i in delta)])
    return dict(receipt=report["digest"],verified=result,timing=aggregate),dict(
                setup=prepare,verification=validation,total=c.time_since(start))


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
