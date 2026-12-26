"""Fit intent costs and audit all response paths without B evaluation."""
from hashlib import sha256
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from ..student_collision import train as prior
from . import solver as s

HERE=Path(__file__).parent
FILES=("PLAN.md","solver.py","train.py","../student_collision/lock.json",
       "../student_collision/live.py","../student_dialogue/control.py")
KEYS=("open0","open1","open2","open3","independent0","independent1","independent2",
      "independent3","joint3","fixed")


def fit(labels,prior):
    plans={}
    for key in KEYS[:-1]:
        depth=int(key[-1])
        tree,target=s.optimize(labels,prior,depth,key[:-1])
        actual=sum(n*s.audit(tree,i,y,"independent")["net"]
                   for i,(y,n) in enumerate(zip(labels,prior,strict=True)))/sum(prior)
        s.c.check(actual==target)
        plans[key]=tree
    plans["fixed"]=s.fixed(labels)
    return plans


def build(repo):
    old,group=prior.rebuild(repo)
    s.c.check(prior.without_time(old)==prior.without_time(json.loads((prior.HERE/"lock.json").read_bytes())))
    tools,db,groups,reader,_,_=group
    original=root(db.model_dump())
    owner,_=prior.e.count_rows(tools,db,groups["feedback"],"feedback")
    training=owner.sum(axis=(0,3))
    s.c.check(training.shape==(4,4,4,8) and (training.max(axis=-1)==training.sum(axis=-1)).all())
    trees={}
    audit={}
    for state in range(4):
        for cue in range(4):
            matrix=training[state,cue]
            labels=matrix.argmax(axis=1).tolist()
            weights=matrix.sum(axis=1).tolist()
            s.c.check(weights==[min(weights)*(3 if v==cue else 1) for v in range(4)])
            menus=fit(labels,weights)
            trees[state,cue]=menus
            for key,node in menus.items():
                for ch in s.CHANNELS:
                    evidence=[]
                    for i,y in enumerate(labels):
                        report=s.audit(node,i,y,ch)
                        evidence.append([str(report[k]) for k in sorted(report)])
                        if key=="joint3" or (key.startswith("independent") and ch=="independent"):
                            s.c.check(report["risk"]<=s.LIMIT)
                        stats=audit.setdefault(key,{}).setdefault(ch,dict(max_risk=F(0),violations=0,
                                                                           legal_writes=0))
                        stats["max_risk"]=max(stats["max_risk"],report["risk"])
                        stats["violations"]+=int(report["risk"]>s.LIMIT)
                        stats["legal_writes"]+=int(y in s.c.env.WRITES and report["success"]>0)
                    stats.setdefault("paths",[]).append(evidence)
    for panels in audit.values():
        for stats in panels.values():
            stats["max_risk"]=str(stats["max_risk"])
            stats["paths"]=root(stats["paths"])
    digest=root([[k,{name:t.code() for name,t in trees[k].items()}] for k in sorted(trees)])
    s.c.check(root(db.model_dump())==original)
    lock=dict(tree_digest=digest,training=root(training.tolist()),audit=audit,
              sources={name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES})
    return lock,(tools,db,groups,reader,trees)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
