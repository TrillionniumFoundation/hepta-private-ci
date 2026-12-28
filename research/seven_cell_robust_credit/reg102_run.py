"""Replay every successful sign-coded trajectory, keeping the old refusals frozen."""
from pathlib import Path
from hashlib import shake_256
import json,sys
import numpy as np
from lineage_source import check,wire,digest
from reg93_memory import restore,key_digest,encode
from reg95_core import train
from reg98_core import state
from reg100_core import series,adapt
from reg102_read import load,boundary,bind,read,K,Q,ZERO,CUT


def verify(fn,c,items):
    m=bind(c,state(c))
    keys=[k for k,v,s in items]
    w,b=m
    raw=[list(shake_256(bytes.fromhex(key_digest(k))).digest(64)) for k in keys]
    q=(2*np.array(raw,dtype=np.int64)-255)@np.array(w).T+b
    pre=(encode(keys,64)@c.A+c.a)[:,:3]
    difference=abs(pre*float(K*Q)-q)
    check(np.max(difference)<=(64*255+1)*.5+1.e-5)
    check(np.min(abs(pre))>=.5 and np.min(abs(q))>=CUT)
    labels=c.probabilities(keys).argmax(axis=1)
    for i,(k,v,s) in enumerate(items):
        result=read(fn,m,k,c.supports,c.catalog)
        check(result is not None)
        j,value,sources,acc=result
        check(value==v and sources==[s] and labels[i]==j and acc==(q[i]+ZERO).tolist())
        served=c.read(k)
        check(served["abstain"] is None and served["value"]==v and served["support_ids"]==[s])
    check(read(fn,m,"not-in-support",c.supports,c.catalog) is None)
    return [len(keys),int(np.min(abs(q))),round(float(np.max(difference))*1.e5),digest(q.tolist())]


def trial(fn,row):
    seed,_,(pin,events)=row
    items=series(seed)
    c=restore(train(items[:24],seed,8))
    pins=[]
    audit=[]
    for i,(n,meta,old) in enumerate(events):
        if meta[0]!="ok":
            check(i==len(events)-1)
            break
        r,proof=adapt(c,items[n-8:n] if i else items[:24],seed,not i)
        check(proof==meta)
        c=restore(r)
        pins.append(state(c))
        audit.append(verify(fn,c,items[:n]))
    check(digest(pins)==pin)
    return [seed,len(audit),sum(r[0] for r in audit),min(r[1] for r in audit),
            max(r[2] for r in audit),digest(audit)]


def run(folder):
    handles=[]
    fn=load(folder,handles)
    result={"boundary":boundary(fn)}
    summary=json.loads(Path("reg100_summary.json").read_bytes())
    for part in ("known","fresh"):
        data=sum([json.loads(Path(f"reg100_{part}{i}.json").read_bytes()) for i in range(8)],[])
        check(digest(data)==summary[part]["source"])
        rows=[trial(fn,r) for r in data]
        count=sum(v[2] for v in rows)
        check(count==sum(n*s for n,e,s in summary[part]["scores"]))
        result[part]=dict(calls=count,mac=192*count,rows=rows,min_abs=min(v[3] for v in rows),
                          peak=max(v[4] for v in rows),versions=sum(v[1] for v in rows))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
