"""Fit only on complete A/B pairs. The first paid value and all test values are unavailable."""
from collections import Counter
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
import struct
import sys

from quarter_prepare import BLOCK,N,HERE,PLAN,check,digest,layout,pin,put,read_history
from quarter_native import BASE,LEVELS,Machine,ORIGIN,STRENGTH

PREFIX="e8db26993b6f494ebe395783c1f9b9d922c41b1c20bab967c207415f3983ead3"
FIRST=(3,0)
POOLED=(8,0)
RECORD=struct.Struct("<5I4B")
ARMS=("skip","always","pooled","phase","fixed","transfer","threshold","strength","local",
      "inherited","season","linear","free","four","combined")
MODES=("inherited","threshold","strength")
NEW_FILES=("QUARTER_PLAN.md","quarter_fit.py","quarter_prepare.py","quarter_native.py","quarter_cells.hepta",
           "quarter_kernel.json","sense_prepare.py","sense_native.py","sense_cells.hepta","sense_kernel.json")


def normalize(values):
    h,_,_=layout(len(values)+1)
    factor=h-1
    denom=sum((values[j]-values[j-1])**2 for j in range(1,h))
    return 256*factor,denom or factor*10**12


def loss(error,scale):
    return min(1024,error*error*scale[0]//scale[1])


def prices(x,t,scale):
    y=x[t+1]
    return [loss(y-v,scale) for v in (x[t-1],x[t-3],3*x[t-1]-2*x[t-2],x[t])]


def index(key):
    j,t=key
    return LEVELS*j+t+ORIGIN


def select(machine,counts,active,mode):
    current=index(active)
    choices={"inherited":range(len(counts)),
             "threshold":range(8*LEVELS,9*LEVELS),
             "strength":range(ORIGIN,len(counts),LEVELS)}[mode]
    # Keep the first currently held maximum. After a strict improvement
    # retain the lexicographically first maximizer.
    chosen=machine.choose([counts[i] for i in choices],choices.index(current))
    j,v=divmod(choices[chosen],LEVELS)
    return (j,v-ORIGIN)


def bits(api,state,phase,heads):
    pooled=state[0]
    local=state[1+phase]
    cuts=[api.cut(pooled,local,j) for j in range(9)]
    def order(pair):
        j,t=pair
        return api.buy(cuts[j],t)
    return cuts,[0,1,order(POOLED),order((0,0)),order(FIRST),api.call("day",pooled),
                 order(heads["threshold"]),order(heads["strength"]),order(heads["inherited"])]


def record(api,row,heads,bins,events):
    scale=normalize(row)
    h,part_a,part_b=layout(len(row)+1)
    state=[0]*5
    def update(t,code):
        for target in (0,1+t%4):
            v=state[target]
            state[target]=api.call("memory",v,code)
            check(state[target]==v+1+128*code,"sum")
    for t in part_a:
        old,_,_,paid=prices(row,t,scale)
        update(t,api.call("credit",old,paid))
    frozen=state.copy()
    gains=[0]*4
    extra=[0,0]
    for t in part_b:
        old,season,linear,paid=prices(row,t,scale)
        code=api.call("credit",old,paid)
        gains[t%4]+=code-BASE
        extra[0]+=old-season
        extra[1]+=old-linear
        update(t,code)
    scores=[0]*9
    for r,gain in enumerate(gains):
        cuts,actions=bits(api,frozen,r,heads)
        for j,v in enumerate(cuts):
            bins[j][v]+=gain
        for j,bit in enumerate(actions):
            scores[j]+=gain*bit
        events.update(struct.pack("<9Hi9B",*cuts,gain,*actions))
    choose=api.choose(scores[:5],0)
    routes=[0,*extra,scores[1]]
    free=api.choose(routes[:3],0)
    four=api.choose(routes,0)
    select_paid=api.choose([routes[free],scores[8]],0)
    out=RECORD.pack(*state,choose,free,four,select_paid)
    full=scores[:8]+[scores[choose],scores[8]]+extra+[routes[free],routes[four],max(routes[free],scores[8])]
    return out,full,select_paid,len(part_a),len(part_b)


def surface(bins):
    totals=[]
    for b in bins:
        totals.extend(list(accumulate(reversed(b),initial=0))[::-1])
    return totals


def packed(values):
    return struct.pack(f"<{len(values)}i",*values)


def run(api,visible,dest):
    check(digest(HERE/"QUARTER_PLAN.md")==PLAN,"plan")
    dest.mkdir()
    records=bytearray()
    summary=bytearray()
    marks=sha256()
    heads=dict(zip(MODES,(FIRST,POOLED,FIRST)))
    cumulative=[0]*(LEVELS*9)
    entries=read_history(visible,PREFIX)
    cohorts=[]
    na=nb=0
    for j in range(N//BLOCK):
        bins=[[0]*2049 for _ in range(9)]
        results=Counter()
        selected=0
        for _ in range(BLOCK):
            data,scores,change,a,b=record(api,next(entries),heads,bins,marks)
            records+=data
            na+=a
            nb+=b
            selected+=change
            results.update(dict(zip(ARMS,scores,strict=True)))
        grid=surface(bins)
        check(len(grid)==9*LEVELS and grid[0]==results["always"] and grid[-1]==0,"controls")
        check(all(grid[index(key)]==results[name] for name,key in heads.items()),"active totals")
        cumulative=[v+w for v,w in zip(grid,cumulative,strict=True)]
        new={name:select(api,cumulative,key,name) for name,key in heads.items()}
        summary+=packed([v for line in bins for v in line])
        cohorts.append(dict(number=j+1,current=heads,following=new,adopt=selected,validation=dict(results),
                            grid=pin(packed(grid)),all_past=pin(packed(cumulative)),
                            best={q:cumulative[index(z)] for q,z in new.items()}))
        heads=new
    check(next(entries,None) is None and len(records)==RECORD.size*N,"population")
    put(dest/"heads.bin",records)
    put(dest/"bins.bin",summary)
    return dict(plan=PLAN,history=PREFIX,records=pin(records),summary=pin(summary),marks=marks.hexdigest(),
                fit=na,validation=nb,groups=cohorts,grid=9*LEVELS,code={f:digest(HERE/f) for f in NEW_FILES},
                calls=dict(api.calls),authority=False)


if __name__=="__main__":
    old,new,visible,dest=map(Path,sys.argv[1:])
    machine=Machine(old,new)
    try:
        print(json.dumps(run(machine,visible,dest),sort_keys=True,indent=2))
    finally:
        machine.close()
