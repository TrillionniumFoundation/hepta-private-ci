"""Freeze the selector, observations, endpoints and complete deletion inventory."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from . import moments as m,menu as u

HERE=Path(__file__).parent
FILES=("PLAN.md","moments.py","menu.py","train.py","../student_collision/lock.json",
       "../student_collision/live.py","../student_collision/results.json")


def freeze(repo):
    before,objects=u.old.rebuild(repo)
    lock=json.loads((u.old.HERE/"lock.json").read_bytes())
    m.check(u.old.without_time(before)==u.old.without_time(lock))
    tools,db,groups,reader,prior,bank=objects
    original=root(db.model_dump())
    owners,_=u.old.e.count_rows(tools,db,groups["feedback"],"feedback")
    counts=owners.sum(axis=(0,2,3))
    m.check(counts.shape==(4,4,8) and np.all((counts>0).sum(axis=2)==1))
    labels=counts.argmax(axis=2).tolist()
    table=u.endpoints(bank,labels)
    selector=u.Selector(table)
    m.check(root(db.model_dump())==original)
    record=dict(labels=root(labels),endpoints=root(table.tolist()),selector=selector.summarize(),
                edits=m.audit(),samples={str(n):len(m.sample("half",n)[0]) for n in m.SIZES},
                sources={p:sha256((HERE/p).read_bytes()).hexdigest() for p in FILES})
    return record,(tools,db,groups,reader,bank,table,selector)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(freeze(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
