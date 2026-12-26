"""Score frozen actions. Service markers are supplied by the simulation harness, never inferred from labels."""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

import numpy as np

from . import choose as a
from ..student_teacher_headfusion import score as old

s,z,f,check=a.s,a.z,a.f,a.check


def lower(success):
    if not success:
        return 0
    scale=10**9
    n=a.TRIALS
    low,high=0,scale
    while high-low>1:
        u=(low+high)//2
        if 40*sum(comb(n,j)*u**j*(scale-u)**(n-j) for j in range(success,n+1))<=scale**n:
            low=u
        else:
            high=u
    return low


def detail(x):
    return list(map(int,[x.sum(),x.min(),x.max(),(x>0).sum(),(x==0).sum(),(x<0).sum()]))


def run(repo,path):
    start=s.clock.now()
    selected=json.loads((a.HERE/"selection.json").read_bytes())
    check(a.files()==selected["files"])
    actions=np.memmap(path,mode="r",dtype="u1",shape=(a.TRIALS,2,216,4,a.STATES))
    check(path.stat().st_size==actions.size and sha256(actions).hexdigest()==selected["actions"])
    check(actions.max()<7)
    previous=json.loads((f.HERE/"selection.json").read_bytes())
    cases=old.panels(repo,previous)
    strong=json.loads((f.HERE/"score.json").read_bytes())
    check(strong["actions"]==previous["actions"])
    init=s.clock.timing(start)
    tick=s.clock.now()
    event=np.ones((a.TRIALS,2),dtype=bool)
    rows={}
    for name,states in cases.items():
        air=name.startswith("air/")
        sl=slice(*previous["panels"][name])
        moves=actions[:,:,:,:,sl]
        check(np.array_equal(moves[:,:,:,3,:],moves[:,:,:,2 if air else 0,:]))
        check(np.array_equal(moves[:,0,:,0,:],moves[:,1,:,0,:]))
        truth=np.array([x.counts for x in states],dtype=np.int64)
        values=np.zeros((a.TRIALS,2,4),dtype=np.int64)
        for i in range(a.TRIALS):
            values[i]=old.hits(truth,moves[i]).sum(axis=1)
        stats=strong["panels"][name]
        cap=sum(map(max,truth))*216
        rule=sum(old.m.evaluate(states,old.m.minimal(states[0].mode),True)["hits"].values())*216
        check(cap==216*stats["cap"] and rule==216*stats["structural"] and values.max()<=cap)
        if air:
            check(rule==cap)
        delta=values[:,:,3]-values[:,:,0]
        event&=delta>0 if air else delta>=0
        data={}
        for j,arm in enumerate(a.ARMS):
            pool,uniform,weighted,routed=values[:,j,:].T
            operational=rule if air else pool
            check((routed<=operational).all() and np.array_equal(routed,weighted if air else pool))
            data[arm]=dict(totals=values[:,j].sum(axis=0).tolist(),gain=detail(routed-pool),
                           fallback=detail(routed-operational),versus_rule=detail(routed-rule),
                           versus_cap=detail(routed-cap),always_weighted=detail(weighted-pool),
                           always_equal=detail(uniform-pool))
        rows[name]=dict(denominator=216*stats["mass"],structural=int(rule),cap=int(cap),arms=data,
                        paired=detail(delta[:,1]-delta[:,0]))
    counts={}
    for j,name in enumerate(a.ARMS):
        n=int(event[:,j].sum())
        counts[name]=dict(success=n,trials=a.TRIALS,lower_billionths=lower(n),majority=lower(n)>500000000)
    matrix=np.bincount(2*event[:,0].astype(int)+event[:,1],minlength=4)
    return dict(actions=selected["actions"],methods=a.METHODS,arms=a.ARMS,panels=rows,events=counts,
                comparisons=("total","minimum","maximum","positive","tie","negative"),
                contingency=("neither","balanced_only","random_only","both"),paired=matrix.tolist()),dict(
                prepare=init,evaluate=s.clock.timing(tick),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
