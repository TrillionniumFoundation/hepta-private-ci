"""Scoring and an exact lower endpoint for the prespecified binary event."""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

import numpy as np

from . import choose as a
from ..student_teacher_headfusion import score as old

s,c,z,check=a.s,a.c,a.z,a.check


def lower(success):
    # For p=L/D, P_p(K>=success) <= .05/3. Round the lower confidence endpoint down.
    if not success:
        return 0
    d=10**9
    n=a.TRIALS
    left,right=0,d
    while right-left>1:
        x=(left+right)//2
        if 60*sum(comb(n,i)*x**i*(d-x)**(n-i) for i in range(success,n+1))<=d**n:
            left=x
        else:
            right=x
    return left


def stats(series):
    check(series.shape==(a.TRIALS,))
    return [int(x) for x in (series.sum(),series.min(),series.max(),(series>0).sum(),(series==0).sum())]


def run(repo,actions):
    start=s.clock.now()
    selection=json.loads((a.HERE/"selection.json").read_bytes())
    check(a.files()==selection["files"] and s.t.root(a.data(a.HERE/"seed.txt"))==selection["draws"])
    freeze=json.loads((a.f.HERE/"selection.json").read_bytes())
    reference=json.loads((a.f.HERE/"score.json").read_bytes())
    base=old.panels(repo,freeze)
    moves=np.memmap(actions,mode="r",dtype="u1",shape=(1+3*a.TRIALS,216,3,850))
    check(actions.stat().st_size==moves.size and sha256(moves).hexdigest()==selection["actions"] and moves.max()<7)
    init=s.clock.timing(start)
    tick=s.clock.now()
    table={}
    event=np.ones((a.TRIALS,3),dtype=bool)
    for name,cases in base.items():
        truth=np.array([item.counts for item in cases],dtype=np.int64)
        hits=old.hits(truth,moves[:,:,:,slice(*freeze["panels"][name])]).sum(axis=1)
        panel=reference["panels"][name]
        check(hits[0].tolist()==[panel["pooled"][5],*(r[5] for r in panel["cohorts"]["4"][:2])])
        target=hits[1:].reshape(a.TRIALS,3,3)
        check((target[:,0,0]==hits[0,0]).all() and (target[:,1,0]==target[:,2,0]).all())
        event&=target[:,:,2]>target[:,:,0]
        controls=[216*panel["structural"],216*panel["cap"]]
        rows={}
        for arm,block in zip(a.TAGS[1:],target.transpose(1,0,2),strict=True):
            y,b,h=block.T
            rows[arm]=dict(sums=block.sum(axis=0).tolist(),versus_pooled=stats(h-y),versus_equal=stats(h-b),
                           versus_rule=stats(h-controls[0]),versus_bound=stats(h-controls[1]))
        table[name]=dict(mass=216*panel["mass"],original=hits[0].tolist(),controls=controls,results=rows)
    events={}
    for label,values in zip(a.TAGS[1:],event.T,strict=True):
        n=int(values.sum())
        events[label]=dict(success=n,lower_billionths=lower(n),majority=lower(n)>500000000)
    return dict(actions=selection["actions"],trials=a.TRIALS,methods=a.ARMS,panels=table,event=events,
                diff=("sum","min","max","positive","ties")),dict(prepare=init,score=s.clock.timing(tick),
                total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
