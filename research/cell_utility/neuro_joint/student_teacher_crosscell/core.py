"""Owner-held-out routing on matched public simulation slots. No evaluation accounts enter training."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..student_teacher_onlinefit import oracle
from ..student_teacher_jointhead import minimum as m

s=oracle.s
check=m.check
HERE=Path(__file__).parent
N=85
CAP=8<<24
TRI=np.triu_indices(N)
WIDTH=3740
OWNERS=24
CONFIG=("gpt","claude","o4","phase0","phase1","phase2")
ROUTES=(0,7,3,5,6,1,2,4)
RANKINGS=("routed","pool","equal","gate_all","shift","local0","local1","local2")
SCALE=1<<30


def now():
    return process_time_ns(),perf_counter_ns()


def elapsed(stamp):
    return [process_time_ns()-stamp[0],perf_counter_ns()-stamp[1]]


def signature(x):
    # x[0] is the first singleton. Both columns are constant across candidates.
    return int(x[0,16]>0)+2*int(x[0,3]>0)


def heads(w):
    check(w.shape==(4,N) and abs(w).max()<=CAP)
    branches=[sum((w[j+1] for j in range(3) if k>>j&1),start=np.zeros(N,np.int64)) for k in range(1,8)]
    return np.array([w[0],*branches],np.int64)


def rotate(k):
    return ((k<<1)&7)|(k>>2)


def best(hits):
    check(len(hits)==8)
    return max(ROUTES,key=lambda k:int(hits[k]))


def route(panel):
    check(panel.shape==(4,9) and (panel>=0).all() and (panel[:,1:]<=panel[:,:1]).all())
    return [best(row[1:]) for row in panel],best(panel[:,1:].sum(axis=0))


def choose(w,panel):
    gate,blind=route(panel)
    raw=heads(w)
    indices=[[k,0,7,blind,rotate(k),1,2,4] for k in gate]
    return raw[np.array(indices)]


def badges(config):
    check(config in CONFIG)
    idx=CONFIG.index(config)
    return [idx]*3 if idx<3 else [(j+idx)%3 for j in range(3)]


def record(owner,ep):
    rows=s.t.s.t.t.b.pairs(ep)
    check(all(len(x)==85 and min(x)>=0 and max(x)<256 and y in (0,1) for x,y in rows))
    block=np.array([(*x,y) for x,y in rows],dtype=np.uint8)
    check(len(ep.steps) in (1,2,3) and len(rows)==(1,4,11)[len(ep.steps)-1])
    return (owner,block)


def material(repo):
    # The frozen material routine reconstructs previously approved simulated teaching sets.
    training=s.t.s.t
    cases,_=training.slices(training.material(repo))
    columns,labels=s.t.s.matched(cases)
    blocks,owners=s.t.prior.fixtures(columns,labels)
    check(s.t.root(owners)==json.loads((s.HERE/"stream.json").read_bytes())["slots"])
    check(len(set(owners))==OWNERS and len(labels)==72 and len(blocks)==OWNERS)
    check([d for d,_ in labels]==["retail"]*66+["air"]*6)
    slices={}
    for tag in CONFIG:
        src=badges(tag)
        cells=[[] for _ in range(3)]
        for j,owner in enumerate(owners):
            who=j%3
            cells[who].append(record(owner-1,columns[src[who]][j]))
        check(sum(len(x) for cell in cells for _,x in cell)==617)
        check(sum((1,4,11).index(len(x))+1 for cell in cells for _,x in cell)==187)
        check(all(len(cell)==24 for cell in cells))
        slices[tag]=cells
    return slices


def moment(records):
    # Each local record is a table of candidate rows and a binary vote for the complete target set.
    out=np.zeros((OWNERS,WIDTH),np.int64)
    for owner,block in records:
        check(0<=owner<OWNERS and block.shape[1]==N+1 and len(block) in (1,4,11))
        x=block[:,:N].astype(np.int64)
        y=block[:,N].astype(np.int64)
        check(x.min()>=0 and x.max()<=255 and y.min()>=0 and y.max()<=1)
        out[owner]+=np.r_[(x.T@x)[TRI],x.T@y]
    return out


def certified(table,counter):
    h,b=s.unpack(table)
    trial=np.linalg.solve(h,b)*(1<<24)
    check(np.isfinite(trial).all())
    head=np.rint(trial).astype(np.int64)
    # H = X^T X + 4I. Bound every scaled coordinate by ||H v - 2^54 b||_1 / (4*2^30)
    # for v near 2^30 times the proposed Q24 solution. Python integers avoid overflow.
    v=[round(float(x)*SCALE) for x in trial]
    residual=sum(abs(sum(u*y for u,y in zip(row,v,strict=True))-target*(1<<54))
                 for row,target in zip(h.tolist(),b.tolist(),strict=True))
    distance=max(abs(x-int(y)*SCALE) for x,y in zip(v,head,strict=True))
    if 4*distance+residual>=2*SCALE:
        counter[1]+=1
        head=np.array(oracle.solution(table)[0],np.int64)
    counter[0]+=1
    check(abs(head).max()<=CAP)
    return head


def fit(moments):
    # First 24 rows omit each authorized owner, last row contains all owners.
    check(moments.shape==(OWNERS,WIDTH))
    total=moments.sum(axis=0,dtype=np.int64)
    tracker=[0,0]
    cached={}
    rows=[]
    for table in [*(total-moments),total]:
        key=table.tobytes()
        if key not in cached:
            cached[key]=certified(table,tracker)
        rows.append(cached[key])
    return np.array(rows,np.int64),tracker


def validation(records,weights):
    check(weights.shape==(OWNERS+1,4,N))
    counts=np.zeros((4,9),np.int64)
    actions=[]
    for owner,block in records:
        n={1:1,4:3,11:7}[len(block)]
        final=block[-n:].astype(np.int64)
        x,y=final[:,:N],final[:,N]
        check(y.sum()<=1)
        j=signature(x)
        top=(heads(weights[owner])@x.T).argmax(axis=1)
        counts[j,0]+=1
        counts[j,1:]+=y[top]
        actions.append(top)
    return counts,sha256(np.array(actions,dtype="u1").tobytes()).digest()
