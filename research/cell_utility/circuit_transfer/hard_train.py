"""Generate frozen edit requests and an independent exact reference without scoring targets."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import dump
from hard_exact import assess
from probe_build import studies
from scout import LOCK
from teachers import HERE,require

PLAN="699c3227cbb21bdcf9efcf13ec9b99c02e55cd778a5c9040e4cd9b9f751c6af7"
ORDER="201c6cf94bd60595cc846517621c04322fb2058df85eaa9ed9e0063c76996a67"
RETAIN=(0,4,16,64)
LEARN=(1,8,32,128)
STATUS={"identity":"I","changed":"A","radius":"T","round_radius":"Q","round_values":"R",
        "range":"B","conflict":"C","dependence":"D"}


def identity():
    plan=(HERE/"HARD_PLAN.md").read_bytes()
    src=(HERE/"bridge_lock.json").read_bytes()
    order=(HERE/"rust_expected.json").read_bytes()
    require(sha256(plan).hexdigest()==PLAN and sha256(order).hexdigest()==ORDER and
            sha256(src).hexdigest()==LOCK,"binding")
    ref,training=json.loads(order),json.loads(src)
    for k,v in training["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"training")
    require(ref["order"]==sorted(training["training"]),"order")
    return ref,training


def bits(x,sign=1):
    require(len(x)==24 and x[-1]==1 and set(x)<={0,1} and sign in (-1,1),"features")
    return (sum(v<<i for i,v in enumerate(x[:-1]))+(int(sign>0)<<23)).to_bytes(3,"little")


def values(v):
    return tuple(map(int,v))


def prepare(train,args):
    old,key,_=br.roles(*args)
    z,t,x,y,raw,stamp=br.prep(train,*args)
    g=z.T@z
    w=br.factor(g+4*np.eye(24),z.T@t)
    w0=values(br.quantize(w))
    anchors=[values(train[k].x[i]) for i in range(16) for k in old]
    incoming=[(values(row),int(v)) for row,v in zip(x[:128],y[:128],strict=True)]
    refs={}
    a=4*np.eye(24)+g/16
    for n in LEARN:
        def local(m):
            return br.quantize(br.factor(m.T@m+4*np.eye(m.shape[1]),m.T@y[:n]))
        soft=br.quantize(br.factor(a+x[:n].T@x[:n],a@w+x[:n].T@y[:n]))
        refs[n]=dict(frozen=np.array(w0,np.int64),soft=soft,local=local(x[:n]),raw=local(raw[:n]))
    return stamp,w0,anchors,incoming,refs


def generate(train):
    ref,training=identity()
    pack=bytearray(b"HED1")
    counts={f"{a}_{n}":Counter() for a in RETAIN for n in LEARN}
    anchor_ranks={str(a):Counter() for a in RETAIN}
    prepared,edit_records,exact={},[],{}
    edits=sha256()
    old_soft=sha256()
    markers=[]
    for name in ref["order"]:
        scene,h,i=name.rsplit("_",2)
        args=(scene,int(h),int(i))
        receipt=training["training"][name]
        stamp,w,old,trial,controls=prepare(train,args)
        require(stamp==receipt["training"],"training order")
        old_soft.update(np.stack([controls[128][k] for k in ("frozen","soft")]).astype("<i8").tobytes())
        pack.extend(np.array(w,"<i4").tobytes())
        pack.extend(b"".join(bits(x) for x in old))
        pack.extend(b"".join(bits(x,y) for x,y in trial))
        rows={}
        for a in RETAIN:
            for n in LEARN:
                record,out=assess(w,old[:a],trial[:n])
                label=f"{a}_{n}"
                reason=record["reason"]
                counts[label][reason]+=1
                if n==1:
                    anchor_ranks[str(a)][str(record["anchor_rank"])]+=1
                markers.append(STATUS[reason])
                edits.update(np.array(out,"<i8").tobytes())
                rows[label]=np.array(out,np.int64)
                edit_records.append(record)
        exact[name]=rows
        prepared[name]=args,controls
    require(old_soft.hexdigest()==ref["expected"]["heads"] and len(pack)==4+60*672,"head identity")
    lock=dict(order=ref["order"],training=LOCK,plan=PLAN,reference=ORDER,requests=len(edit_records),
              codes="".join(markers),counts=counts,anchor_ranks=anchor_ranks,active=edits.hexdigest(),
              packet=sha256(pack).hexdigest(),details=sha256(dump(edit_records)).hexdigest(),
              feasible=sum(row["rank"]==row["augmented_rank"] for row in edit_records),
              rounding_ties=sum(row.get("ties",0) for row in edit_records),
              max_rank=max(row["rank"] for row in edit_records),
              files={f:sha256((HERE/f).read_bytes()).hexdigest() for f in ("hard_exact.py","hard_train.py")})
    return prepared,exact,bytes(pack),lock,edit_records


if __name__=="__main__":
    a,b,packet,out=map(Path,sys.argv[1:])
    train=br.panels(studies(a,b),0)
    _,_,data,lock,rows=generate(train)
    with packet.open("xb") as f:
        f.write(data)
    with out.open("xb") as f:
        f.write(dump(lock))
