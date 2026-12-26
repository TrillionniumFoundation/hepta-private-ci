"""Find a nearby integer proposal using direct (nonlinear) score thresholds."""
from hashlib import sha256
from math import log
from pathlib import Path
import json
import struct
import sys

import numpy as np

from . import search as s
from . import audit as v

HERE,b,check,t=s.HERE,s.b,s.check,s.t
FILES=("search.json","verified.json","PLAN.md","search.py","audit.py","polish.py","test_polish.py")
N=s.COUNT
L=s.RATIO


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def capacities(rows):
    # Eight non-F and four F rows per direction, preserving both pure endpoints.
    a=np.max(rows[...,0:8],axis=-1)
    z=np.max(rows[...,8:12],axis=-1)
    c=np.max(rows[...,12:20],axis=-1)
    f=np.max(rows[...,20:24],axis=-1)
    u=np.maximum(a,(a+3*z)/4)
    y=np.maximum(f,(c+19*f)/20)
    left=(N*np.log(u)+log(1024))/L
    right=1-(N*np.log(y)+log(20))/L
    level=np.rint((left+right)/2)
    return np.maximum(left-level,level-right)


def proposals(laws,score,shifts):
    values=np.asarray(score)
    ix,move=np.where(abs(values[:,None]+np.asarray(shifts)[None,:])<=4095)
    shift=np.asarray(shifts)[move]
    initial=[]
    moves=[]
    for sign in (1,-1):
        now=np.exp(sign*L*values)
        d=now[ix]*np.expm1(sign*L*shift)
        initial.append(laws@now+float(2*b.E)*(max(now)-min(now)))
        moves.append(laws[:,ix].T*d[:,None])
    return np.concatenate(initial),np.column_stack(moves),ix,shift


def closest(laws,score,shifts,pairs):
    origin,change,ix,shift=proposals(laws,score,shifts)
    if not pairs:
        return [int(np.argmin(capacities(origin+change)))],ix,shift
    best=(float("inf"),-1,-1)
    for i in range(0,len(change),32):
        stop=min(i+32,len(change))
        y=origin[None,None,:]+change[i:stop,None,:]+change[None,:,:]
        cost=capacities(y)
        cost[ix[i:stop,None]>=ix[None,:]]=float("inf")
        k,j=np.unravel_index(np.argmin(cost),cost.shape)
        best=min(best,(float(cost[k,j]),int(i+k),int(j)))
    return list(best[1:]),ix,shift


def propose(states,start):
    good,others=s.prior.previous.arrays(states)
    laws=np.concatenate((others,good))
    current=start
    records=[]
    for step in range(4):
        for size,pairs in ((8,False),(2,True),(8,True)):
            shifts=[j for j in range(-size,size+1) if j]
            idx,cells,deltas=closest(laws,current["model"]["score"],shifts,pairs)
            score=current["model"]["score"][:]
            edits=[]
            for k in idx:
                j,dx=int(cells[k]),int(deltas[k])
                edits.append([j,dx])
                score[j]+=dx
            trial=s.summarize(states,score)
            records.append(dict(step=step,size=size,pairs=pairs,edits=edits,solution=trial))
            if trial["threshold"][-1]:
                return trial,records
        ranked=[item["solution"] for item in records[-3:]]
        current=min(ranked,key=lambda q:(q["gap"],q["threshold"][2]))
    return None,records


def run(raw,packet):
    tick=t.start()
    files=identity()
    prior=v.read("search")
    check(v.read("verified")["source"]==files["search.json"])
    states,cuts,rho,_=s.prior.inputs(raw,packet)
    check(rho==prior["floor"])
    choices=[v_["solution"] for v_ in prior["trials"] if "solution" in v_]
    initial=min(choices,key=lambda q:(q["gap"],q["threshold"][2]))
    choice,record=propose(states,initial)
    if choice is None:
        choice=prior["chosen"]
    body=cuts+struct.pack("<64h",*choice["model"]["score"])
    final=b.audit(choice["model"],rho)
    check(files==identity())
    return dict(files=files,floor=rho,unit=b.R,start=initial,chosen=choice,packet=body.hex(),
                candidates=record,audit=final),dict(total=t.elapsed(tick))


if __name__=="__main__":
    out,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as h:
        print(json.dumps(clock,indent=2,sort_keys=True),file=h)
    print(json.dumps(out,sort_keys=True,indent=2))
