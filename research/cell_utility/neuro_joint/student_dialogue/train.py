"""Fit only from prior feedback and visible feature columns. No task goals consulted at fit."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from student import features,coverage
from ..student_selective import train as locked,live as validation,readout as r
from ..student_memory import train as previous
from . import control as c

HERE=Path(__file__).parent
FILES=("PLAN.md","control.py","train.py","../student_selective/lock.json","../student_selective/live.py",
       "../student_selective/results.json")


def inventory():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def status(obs):
    bits=obs[5:9]
    c.check(sum(bits)==1)
    return coverage.STATUS[bits.index(1)]


def table(paths,labels):
    cells={(s,j):Counter() for s in coverage.STATUS for j in range(4)}
    for seq,action in zip(paths,labels,strict=True):
        tag=seq[0][9:13]
        c.check(not c.request_trigger(tag))
        cells[status(seq[-1]),tag.index(1)][int(action)]+=1
    c.check(all(len(group)==1 for group in cells.values()))
    return {s:[next(iter(cells[s,j].items())) for j in range(4)] for s in coverage.STATUS}


def record(trees):
    return {ch:{s:{name:dict(tree=node.describe(),fit_value=str(node.value))
                   for name,node in modes.items()} for s,modes in sections.items()}
            for ch,sections in trees.items()}


def rebuild(repo):
    tools,db,groups,prior=locked.load(repo)
    original=root(db.model_dump())
    old=json.loads((locked.HERE/"lock.json").read_bytes())
    c.check(old["sources"]==locked.identity())
    (graph,models,_),summary=locked.build(tools,db,groups["feedback"],prior)
    validation.verify(summary,old["training"])
    reader=r.Student("positive",*models["positive"],graph,False)
    cases=list(features.tasks(db,groups["feedback"],"feedback"))
    views,y=previous.paths(tools,db,cases)
    paths=previous.project(views,"handoff")
    counts=table(paths,y[-1])
    trees={ch:{s:c.menu(rows,ch) for s,rows in counts.items()} for ch in c.CHANNELS}
    c.check(original==root(db.model_dump()) and len(paths)==1078)
    details=dict(sources=inventory(),reader=summary["models"]["positive"]["digest"],
                 stats=root(counts),feedback=len(paths),trees=record(trees),
                 bounds={s:c.limits(rows) for s,rows in counts.items()})
    return details,(tools,db,groups,reader,counts,trees)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(rebuild(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
