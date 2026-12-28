"""Score the controlled consumer only at the coordinator, on a previously observed cohort."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from massive_cell import respond
from massive_panel import body,digest,require
from public_consumer import PIN,SIZE
from public_handoff import inputs,payload

ROOT=Path(__file__).resolve().parent
PHASES=[[0,0,0,0],[0,0,1,0],[0,0,0,1],[1,1,0,2],
        [2,0,0,2],[2,0,0,3],[3,1,0,3],[4,0,0,3]]


def decode(s,owner):
    raw=b64decode(s,validate=True)
    require(len(raw)==SIZE*2,"length")
    out=[]
    menus=[np.flatnonzero(owner==i) for i in range(18)]
    for service,pos in zip(raw[::2],raw[1::2],strict=True):
        require(service<18 and pos<len(menus[service]),"menu")
        out.append(int(menus[service][pos]))
    return np.array(out)


def verify(r,state,data):
    require(r["packet"]==PIN==sha256(payload(state,data)).hexdigest(),"input version")
    require(r["consumer"]==sha256((ROOT/"public_consumer.py").read_bytes()).hexdigest() and
            r["driver"]==sha256((ROOT/"consume_run.py").read_bytes()).hexdigest(),"implementation")
    require(r["phases"]==PHASES and r["crash"]==73 and r["race"]==[0,1] and r["expired"]==3
            and r["elapsed_ns"]>0 and r["scope"]=="controlled-public-menu-v1","checks")
    fit=state.state.leaf.fit
    require([(i,e) for i,e,_ in r["results"]]==[(1,0),(2,1),(4,2)],"consumed history")
    owner=state.task.owner
    initial,live,restored=[decode(s,owner) for _,_,s in r["results"]]
    answers=[initial,live,restored]
    reference=[respond(data.examples@w,owner) for w in (fit.base,fit.w,fit.base)]
    disagreement=[int((a!=b).sum()) for a,b in zip(answers,reference,strict=True)]
    delta=(live==data.y).astype(int)-(initial==data.y).astype(int)
    by_source=delta.reshape(-1,10).sum(axis=1)
    return dict(correct=[int((a==data.y).sum()) for a in answers],
                changed=int((initial!=live).sum()),rescued=int((delta==1).sum()),
                lost=int((delta==-1).sum()),net=int(delta.sum()),disagreement=disagreement,
                restored=bool(np.array_equal(initial,restored)),
                source_effect=[int((by_source>0).sum()),int((by_source==0).sum()),int((by_source<0).sum())],
                actions=[digest(a.tolist()) for a in answers])


def run(paths):
    state,data=inputs()
    results=[]
    for p in paths:
        r=json.loads(p.read_bytes())
        results.append(dict(system=r["platform"],arch=r["machine"],packet=r["packet"],
                            receipt=sha256(p.read_bytes()).hexdigest(),result=verify(r,state,data)))
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(list(map(Path,sys.argv[1:]))))+b"\n")
