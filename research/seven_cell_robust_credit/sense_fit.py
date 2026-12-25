"""Chronological fitting of 25 transfer rules. Does not receive x[87] or later."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct
import sys

from sense_prepare import HERE,N,check,digest,dump,load,pin,put
from sense_native import CODE,Engine

PREFIX="5100aad07307b79ed1c4a66b45e54d29a98e8a393a8bf9ea67157a72de6687eb"
PLAN="e89a233ab5f0b84b88a07d7a168aeea146fdf602"
GRID=list(product(range(5),repeat=2))
ARM6=["skip","always","pooled","phase","recent","fixed"]
IDX=[25,26,0,20,4,12]
COHORT=[0,1056,2112,3168,4227]
B=range(65,86)
A=range(22,64)
C=range(87,101)
COST=64


def initialize(row):
    scale=sum((row[j]-row[j-1])**2 for j in range(1,22))
    return scale or 21*10**12


def fit(engine,row):
    scale=initialize(row)
    state=[0]*12
    for t in A:
        x=engine.context(row,t,scale)
        engine.add(state,t,x,engine.credit(row,t,scale))
    initial=list(state)
    check(state[0]%128==42 and all(v%128==6 for v in state[1:8]),"A counts")
    totals=[0]*27
    replay=[]
    events=[]
    for t in B:
        x=engine.context(row,t,scale)
        actions=[engine.score(initial,t%7,x,a,b) for a,b in GRID]+[0,1]
        v=engine.credit(row,t,scale)
        for j,bought in enumerate(actions):
            totals[j]+=bought*(v-1088)
        replay.extend(actions[:25])
        events.append((x,v))
        engine.add(state,t,x,v)
    check(state[0]%128==63 and all(v%128==9 for v in state[1:8]),"all counts")
    pick=engine.choose(totals[:25],0)
    simple=IDX[engine.choose([totals[i] for i in IDX],0)]
    return dict(scale=scale,state=state,choice=pick,simple=simple),initial,events,totals,bytes(replay)


def run(engine,directory,output):
    source=directory/"prefix.bin"
    check(digest(source)==PREFIX,"visible inputs")
    rows=load(source,87)
    output.mkdir()
    current=12
    cumulative=[0]*25
    lineage=[]
    marks=sha256()
    answers=sha256()
    models=[]
    independent=bytearray()
    for start,stop in zip(COHORT,COHORT[1:]):
        points=[0]*27
        chosen=Counter()
        for index in range(start,stop):
            model,initial,events,totals,bits=fit(engine,rows[index])
            model["inherited"]=current
            models.append(model)
            marks.update(bits)
            answers.update(struct.pack("<25i",*totals[:25]))
            chosen[model["choice"]]+=1
            for r,v in enumerate(totals):
                points[r]+=v
            # Encoded sufficient statistics, no observations or C outcomes.
            for state in initial[1:]:
                independent+=struct.pack("<IB",state>>7,state%128)
            for x,v in events:
                independent+=struct.pack("<H",2049*x+v)
        cumulative=[a+b for a,b in zip(cumulative,points[:25],strict=True)]
        successor=engine.choose(cumulative,current)
        lineage.append(dict(first=start+1,last=stop,active=current,next=successor,totals=points,
                            counts={str(k):v for k,v in chosen.items()},cumulative=list(cumulative)))
        current=successor
    put(output/"heads.json",dump(models))
    put(output/"reduced.bin",independent)
    return dict(plan=PLAN,prefix=PREFIX,kernel=CODE,series=len(models),events=N*len(B),
                orders=N*len(GRID)*len(B),actions=marks.hexdigest(),net=answers.hexdigest(),
                reduced=pin(independent),heads=digest(output/"heads.json"),growth=lineage,
                code={f:digest(HERE/f) for f in ("sense_fit.py","sense_native.py","sense_prepare.py",
                      "sense_cells.hepta","sense_kernel.json","SENSE_PLAN.md")},
                calls=dict(engine.calls),authority=False)


if __name__=="__main__":
    library,visible,out=map(Path,sys.argv[1:])
    e=Engine(library.resolve())
    try:
        print(json.dumps(run(e,visible,out),sort_keys=True,indent=2))
    finally:
        e.close()
