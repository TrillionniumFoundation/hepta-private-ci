"""Validate every menu endpoint in the retail simulator before integrating user histories."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark,duration
from ..student_collision import live as run
from . import moments as m,menu as u,train,study


def execute(tools,db,groups,reader,bank,trained):
    inputs=np.zeros((len(u.CASES),2),np.int64)
    scores=np.zeros_like(trained)
    paths=0
    for j,style in enumerate(("aligned","inverted")):
        rows,clusters=run.sequences(tools,db,groups,reader,style)
        m.check(clusters==1232)
        for ep,v,s,marker,_ in rows:
            i=u.CASES.index((s,v,marker))
            inputs[i,j]+=1
            for a in range(3):
                node=u.select(bank,s,v,a)
                total=0
                for mass,action,questions,refused in run.sim.response_paths(node,u.CHANNEL,ep.task.goal,True):
                    weight=mass*u.measure.SCALE
                    m.check(weight.denominator==1 and weight>0)
                    total+=weight.numerator
                    actual=run.sim.execute(ep,action,questions,refused,node.mask!=0)
                    m.check(actual[4]==0)
                    scores[i,a,j]+=weight.numerator*actual[[0,1,2,6]]
                    paths+=1
                m.check(total==u.measure.SCALE)
    m.check(np.all(inputs>0) and np.array_equal(inputs[:,0],inputs[:,1]))
    m.check(np.all(scores*u.SCALE==trained*inputs[:,None,:,None]*u.measure.SCALE))
    n=int(inputs[:,0].sum())
    m.check(n==7392)
    return scores,n*u.measure.SCALE,dict(paths=paths,attempts_per_convention=n,
                     cases=len(inputs),endpoint_checks=inputs.size*3,
                     score_digest=root(scores.tolist()),unauthorized=0)


def run_all(repo):
    start=mark()
    frozen,objects=train.freeze(repo)
    m.check(frozen==json.loads((train.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,bank,trained,selector=objects
    initial=root(db.model_dump())
    scores,den,audit=execute(tools,db,groups,reader,bank,trained)
    m.check(root(db.model_dump())==initial)
    measured=duration(start)
    begin=mark()
    profiles=study.profile_scores(selector,scores)
    results={}
    for name,(source,target) in m.SCENARIOS.items():
        print(name,file=sys.stderr,flush=True)
        results[name]=study.panel(selector,profiles,source,target,den)
    return dict(audit=audit,integration=duration(begin),simulation_and_fit=measured,
                results=results,passes=all(results[k]["passes"] for k in ("balanced","skewed")),
                sources={n:sha256((train.HERE/n).read_bytes()).hexdigest()
                         for n in ("lock.json","live.py","study.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run_all(Path(sys.argv[1])),allow_nan=False,sort_keys=True,separators=(",",":")))
