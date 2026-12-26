"""Stage-bound audit. Publish only summaries and roots. Packet storage stays local."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .node import (D,Q,K,U,MODES,need,extract,unpack,pack,add,envelope,check,models,
                   hash_head,split,solve,digest)
from .stage import vector
from .score import HERE,group,summarize
from .fit import ridge


def read(p):
    return json.loads(p.read_bytes())


def compact(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()


def result(path,name):
    data=read(path/("got_"+name))
    r=data["result"]
    need(r["name"]==name)
    return r


def packet(path,name):
    q=read(path/name)
    with np.load(path/(name+".npz"),allow_pickle=False) as values:
        z,y,c=(values[w] for w in ("x","y","counts"))
    need(len(z)==len(y)==sum(c) and (c>0).all())
    if q["kind"]=="source":
        wire=np.column_stack([z,y]).astype("<i2").view("u1").reshape(len(z),100)[:,:99].tobytes()
    else:
        wire=z.astype("<i2").tobytes()
    need(extract(q["job"],name)==wire)
    return z,y,np.r_[0,c.cumsum()]


def collect(path):
    prior=read(path/"prior")
    p=unpack(extract(prior,"prior"))
    local=[]
    receipts={}
    for i in range(5):
        blocks=[]
        for j in range(4):
            k=f"source{i}_{j}"
            v=result(path,k)
            raw=extract(v["moment"],k)
            x,y,_=packet(path,k)
            part=unpack(raw)
            need(raw==vector(x,y) and len(x)==v["rows"]==check(part))
            blocks.append(part)
            receipts[k]=dict(rows=len(x),digest=digest(raw))
        local.append(add(blocks))
    a=add([p]+local)
    need(check(a)==190147)
    g,c=split(a)
    b=ridge(np.asarray(g,dtype=float)/Q**2,np.asarray(c,dtype=float)/Q)
    ref=read(HERE/"stream.json")["41"]["prefix"]["16"]["head"]["digest"]
    parts=[prior]+[envelope("cell"+str(i),pack(z)) for i,z in enumerate(local)]
    summary=dict(parts=[q["sha"] for q in parts],rows=list(map(check,[p]+local)),
                 blocks=receipts,aggregate=digest(pack(a)),reference=ref,
                 q24=hash_head(solve(a)),nearest_double=hash_head(np.rint(b.T*U).astype(int)))
    need(summary["q24"]==summary["nearest_double"])
    return parts,summary


def heads(path):
    p,s=collect(path)
    expected={}
    for i in range(5):
        k=f"heads{i}"
        z=result(path,k)
        need(z["duplicate_refused"])
        w=models(i,p)
        h=[hash_head(v) for v in w]
        need(z["roots"]==h and h[3]==s["q24"])
        expected[i]=h
    need(len({a[0] for a in expected.values()})==1)
    return dict(sources=s,roots=expected)


def actions(path):
    locked=heads(path)
    answers={}
    for i in range(5):
        for j in range(2):
            k=f"consume{i}_{j}"
            r=result(path,k)
            need(locked["roots"][i]==r["roots"])
            raw=extract(r["actions"],k)
            need(len(raw)==r["rows"]*5 and max(raw)<10)
            answers[k]=dict(rows=r["rows"],digest=digest(raw))
    need(sum(q["rows"] for q in answers.values())==46987)
    return dict(roots=locked["roots"],answers=answers)
