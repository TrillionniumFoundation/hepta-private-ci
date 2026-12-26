"""Freeze decisions for all 2,145 possible configurations of 64 training owners."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_personal import train as old, moments as m,menu
from . import paths as p

HERE=Path(__file__).parent
FILES=("PLAN.md","paths.py","train.py","../student_personal/lock.json",
       "../student_personal/results.json","../student_personal/live.py","../student_personal/study.py")


def configurations():
    return [(i,j,64-i-j) for i in range(65) for j in range(65-i)]


def encode(values):
    return sha256(np.ascontiguousarray(values,dtype="<i8").tobytes()).hexdigest()


def check_one(block,choices,waypoint,tag,expected):
    path,score=waypoint
    if tag=="open":
        m.check(np.array_equal(choices.codes[path],expected))
    beta=p.beta4(choices.errors[path])
    risk=choices.errors[path]
    cases=block[np.arange(8),choices.codes[path]]
    return dict(digest=encode(choices.codes[path]),distinct=len(np.unique(path,axis=0)),
                beta4_max=int(beta.max()),endpoint_max=int(risk.max()),
                single_context_max=int(cases[:,:,:,:,2].max()),score=encode(score))


def rebuild(repo):
    lock,objects=old.freeze(repo)
    m.check(lock==json.loads((old.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,bank,trained,selector=objects
    states=configurations()
    coefficients=np.stack([p.history(m.fit(x)) for x in states])
    expectation=np.array([[selector.profiles[selector.index(m.posterior(m.fit(x),3,k))]
                           for k in range(4)] for x in states])
    result={}
    decisions=[]
    for status in range(4):
        block=trained[8*status:8*(status+1)]
        options=p.menu(block)
        info=dict(choices=len(options.codes))
        routes={}
        for name in p.MODES:
            path,value=p.optimal(coefficients,options,name)
            info[name]=check_one(block,options,(path,value),name,expectation[:,:,8*status:8*(status+1)])
            routes[name]=path
        decisions.append((options,routes))
        result[str(status)]=info
    record=dict(states=result,train_configs=len(states),config_digest=root(states),
                mass_digest=encode(coefficients),sources={k:sha256((HERE/k).read_bytes()).hexdigest()
                                                        for k in FILES})
    return record,(objects,decisions)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(rebuild(Path(sys.argv[1]))[0],indent=2,sort_keys=True))
