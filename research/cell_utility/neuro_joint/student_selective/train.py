"""Lock student weights on the feedback partition with no B evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from student import features as f,retail as env
from ..student_memory import policy as p,train as prior
from ..profile_edit.train import mark,duration
from . import readout as r

HERE=Path(__file__).parent
FILES=("PLAN.md","readout.py","train.py","../student_memory/lock.json","../student_memory/live.py",
       "../student_memory/results.json","../profile_edit/train.py")


def load(repo,binary=None):
    lock=json.loads((prior.HERE/"lock.json").read_bytes())
    for path,digest in lock["sources"].items():
        r.check(sha256((prior.HERE/path).read_bytes()).hexdigest()==digest)
    if binary is not None:
        r.check(sha256(binary.read_bytes()).hexdigest()==lock["rust"])
    tools,db=env.source_tools(repo)
    partitions=env.partitions(db,repo/"data/tau2/results/final")
    r.check({k:root(v) for k,v in partitions.items()}==lock["training"]["profiles"])
    return tools,db,partitions,lock["training"]["conditions"]["handoff"]


def build(tools,db,accounts,before,binary=None):
    start=mark()
    initial=root(db.model_dump())
    cases=list(f.tasks(db,accounts,"feedback"))
    views,labels=prior.paths(tools,db,cases)
    r.check(len(accounts)==77 and labels.shape==(3,1078))
    paths=prior.project(views,"handoff")
    graph=r.earlier.edge_map([dict(features=seq) for seq in paths])
    r.check(root(graph)==before["graph"])
    by_stage=[p.unique([h[:j] for h in paths]) for j in (1,2,3)]
    models,training,summary={},{},{}
    for name in r.MODES:
        begin=mark()
        layers=by_stage if name in r.BASE else by_stage[-1:]
        zs=[r.design(r.represent(seq,name,graph,binary),name)[idx] for seq,idx in layers]
        inputs=duration(begin)
        z=zs[-1]
        begin=mark()
        if name in r.BASE:
            full=p.estimate(zs,labels)
            info=dict(digest=p.fingerprint(full))
            r.check(info["digest"]==before["models"][name]["digest"])
            early,model=full[:2],full[2]
        else:
            early=models[p.MAIN][0]
            if name in r.TABLES:
                model,info=r.fit_table(z,labels[-1])
                info["digest"]=root([model[0],model[1].tolist()])
            else:
                model=p.ridge(z,np.eye(r.WIDTH)[labels[-1]])
                info=dict(digest=p.fingerprint(model))
        info.update(solve=duration(begin),features=inputs)
        models[name]=early,model
        training[name]=r.grouped(z,model[0]) if name in r.TABLES else z
        prediction=r.final(z,name,model)
        info.update(diagnostic=r.linear_audit(training[name],labels[-1],training[name]),
                    completed_third=int((prediction==labels[-1]).sum()),
                    abstain=int((prediction==-1).sum()))
        summary[name]=info
    r.check(root(db.model_dump())==initial)
    record=dict(models=summary,graph=root(graph),steps=int(labels.size),elapsed=duration(start),
                backend="reference" if binary is None else "rust_checked")
    return (graph,models,training),record


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


if __name__=="__main__":
    with threadpool_limits(limits=1):
        repo=Path(sys.argv[1])
        binary=Path(sys.argv[2]) if len(sys.argv)>2 else None
        tools,db,groups,old=load(repo,binary)
        _,record=build(tools,db,groups["feedback"],old,binary)
        print(json.dumps(dict(training=record,sources=identity()),sort_keys=True,indent=2,allow_nan=False))
