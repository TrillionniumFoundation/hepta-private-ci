"""Independent equality probe for a separately identified Rust build."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from student.features import tasks
from . import live,train,readout as r

REBUILT="2746273566de512068f47745b7ae47acfaafec97d6ab75759bf867346ba99786"


def probe(repo,binary):
    r.check(binary.name=="adaptive" and sha256(binary.read_bytes()).hexdigest()==REBUILT)
    tools,db,groups,old=train.load(repo)
    initial=root(db.model_dump())
    record=json.loads((train.HERE/"lock.json").read_bytes())
    r.check(record["sources"]==train.identity())
    (graph,bank,_),rebuilt=train.build(tools,db,groups["feedback"],old,binary)
    live.verify(rebuilt,record["training"])
    results={}
    for style in ("feedback",*live.env.STYLES):
        cases=(list(tasks(db,groups["feedback"],style)) if style=="feedback" else
               live.env.templates(db,groups["B"],style))
        history=live.prior.project(live.prior.paths(tools,db,cases)[0],"handoff")
        checks=[]
        for j in range(3):
            paths,_=r.p.unique([seq[:j+1] for seq in history])
            pair=r.represent(paths,r.MAIN,graph,binary)
            alternate=r.represent(paths,r.MAIN,graph)
            r.check(all(np.array_equal(a,b) for a,b in zip(pair,alternate,strict=True)))
            for name,(early,head) in bank.items():
                for guard in (False,True):
                    def decide(program):
                        student=r.Student(name,early,head,graph,guard,program)
                        return student.next(paths,j)[0]
                    r.check(decide(binary)==decide(None))
            checks.append(dict(prefixes=len(paths),q24_values=pair[1].size,
                               actions=len(paths)*2*len(bank)))
        results[style]=checks
    r.check(root(db.model_dump())==initial and sha256(binary.read_bytes()).hexdigest()==REBUILT)
    return dict(new_binary=REBUILT,old_binary=json.loads((live.prior.HERE/"lock.json").read_bytes())["rust"],
                equal=True,all_model_digests_equal=True,pristine=True,checks=results,
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("native_probe.py","lock.json","live.py","score.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(probe(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
