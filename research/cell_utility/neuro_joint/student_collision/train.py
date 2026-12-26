"""Train and replay seven-way count edits. Holdout labels are unavailable here."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark,duration
from ..student_dialogue import train as prior
from . import dynamic as d,examples as e

HERE=Path(__file__).parent
FILES=("PLAN.md","examples.py","dynamic.py","train.py","../student_dialogue/lock.json",
       "../student_dialogue/live.py","../student_dialogue/measure.py")


def clocked(data):
    d.tree.cache_clear()
    start=mark()
    values=d.learn(data)
    return values,duration(start)


def remove(owners,whole,bank):
    checks=[]
    for j,part in enumerate(owners):
        reduced=whole-part
        fresh=np.add.reduce(np.delete(owners,j,axis=0),axis=0)
        d.c.check(np.array_equal(reduced,fresh) and np.all(reduced>=0))
        other,timing=clocked(reduced)
        d.c.check(other==d.learn(fresh))
        restored=reduced+part
        d.c.check(np.array_equal(restored,whole) and d.learn(restored)==bank)
        keys=set(other)&set(bank)
        changed=sum(bank[k].describe()!=other[k].describe() for k in keys)
        value=sum(bank[k].value!=other[k].value for k in keys)
        checks.append(dict(removed=int(part.sum()),changed_cells=int(np.count_nonzero(part)),
                           changed_value=value,changed_tree=changed,dropped=len(bank)-len(keys),
                           rebuild=timing,tree=d.digest(other)))
    return checks


def rebuild(repo):
    earlier,group=prior.rebuild(repo)
    d.c.check(earlier==json.loads((prior.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,_,menus=group
    pristine=root(db.model_dump())
    owners,clusters=e.count_rows(tools,db,groups["feedback"],"feedback")
    whole=owners.sum(axis=0)
    d.c.check(clusters==616 and int(whole.sum())==3696)
    bank,clock=clocked(whole)
    d.c.check(np.array_equal(whole,np.add.reduce(owners[::-1],axis=0)))
    checks=remove(owners,whole,bank)
    d.c.check(pristine==root(db.model_dump()))
    details=dict(clusters=clusters,examples=int(whole.sum()),held_bytes=owners.nbytes,
                 merged_bytes=whole.nbytes,owner_nonzero=int(np.count_nonzero(owners)),
                 merged_nonzero=int(np.count_nonzero(whole)),trees=len(bank),
                 counts=root(whole.tolist()),tree_digest=d.digest(bank),build=clock,deletions=checks,
                 sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return details,(tools,db,groups,reader,menus,bank)


def without_time(record):
    data=dict(record)
    del data["build"]
    data["deletions"]=[{k:v for k,v in x.items() if k!="rebuild"} for x in data["deletions"]]
    return data


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(rebuild(Path(sys.argv[1]))[0],indent=2,sort_keys=True,allow_nan=False))
