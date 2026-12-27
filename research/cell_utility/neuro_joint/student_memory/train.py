"""Train only on the original local simulator's feedback accounts."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from student import features as f,retail as env
from ..amplitude import signals as s
from ..profile_edit.train import mark,duration
from . import policy as p

HERE=Path(__file__).parent
FILES=("PLAN.md","policy.py","train.py","../../student/retail.py","../../student/features.py",
       "../../student/coverage.py","../amplitude/signals.py","../adaptive/compare.py",
       "../adaptive/adaptive.rs","../tool_choices/multi.py","../../inputs.json")


def paths(tools,db,cases):
    views,targets=[],[]
    for task in cases:
        episode=env.Episode(tools,db,task)
        batch,labels=[],[]
        while not episode.ended:
            batch.append(episode.observe())
            labels.append(episode.target())
            status=episode.step(labels[-1])
        s.check(len(batch)==3 and status=="complete")
        views.append(batch)
        targets.append(labels)
    return views,np.array(targets).T


def project(views,condition):
    return [tuple(p.observe(view,condition) for view in seq) for seq in views]


def build(binary,views,labels,condition):
    start=mark()
    paths=project(views,condition)
    graph=s.earlier.edge_map([dict(features=seq) for seq in paths])
    subsets=[p.unique([h[:j] for h in paths]) for j in (1,2,3)]
    summary=dict(setup=duration(start),unique=[len(seq) for seq,_ in subsets],
                 graph=root(graph),edges=sum(x is not None for x in graph))
    models,stats={},{}
    for name in p.METHODS:
        begin=mark()
        matrices=[p.features(p.represent(seq,p.vector(name),graph,binary),name)[idx] for seq,idx in subsets]
        inputs=duration(begin)
        fit=mark()
        models[name]=p.estimate(matrices,labels)
        stats[name]=dict(train=duration(fit),features=inputs,digest=p.fingerprint(models[name]),
                         width=p.dimensions(name),scalars=models[name].size)
    summary["models"]=stats
    return (graph,models),summary


def train(repo,binary,tools,db,groups):
    cases=list(f.tasks(db,groups["feedback"],"feedback"))
    s.check(len(groups["feedback"])==77 and len(cases)==1078)
    views,labels=paths(tools,db,cases)
    models,conditions={},{}
    for name in p.CONDITIONS:
        models[name],conditions[name]=build(binary,views,labels,name)
    return models,dict(examples=int(labels.size),conditions=conditions,
                       profiles={name:root(g) for name,g in groups.items()})


def load(repo,binaries):
    binary=binaries/"adaptive"
    digest=sha256(binary.read_bytes()).hexdigest()
    s.check(digest=="6aa52fc79823154e6c8e41fc6b13354e62fc66e7214b8f26a7ebfc161e995746")
    tools,db=env.source_tools(repo)
    groups=env.partitions(db,repo/"data/tau2/results/final")
    s.check(not set(groups["B"])&set(groups["feedback"]) and len(groups["B"])==154)
    return binary,tools,db,groups


def freeze(repo,binaries):
    start=mark()
    binary,tools,db,groups=load(repo,binaries)
    original=root(db.model_dump())
    _,stats=train(repo,binary,tools,db,groups)
    s.check(root(db.model_dump())==original)
    return dict(training=stats,elapsed=duration(start),main_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                rust=sha256(binary.read_bytes()).hexdigest(),sources={k:sha256((HERE/k).read_bytes()).hexdigest()
                                                                      for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(freeze(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,indent=2))
