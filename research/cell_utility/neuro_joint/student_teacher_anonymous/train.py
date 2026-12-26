"""Rebuild only authorized training state and exercise online timing on training episodes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import root,task_root
from ..student_teacher_stream import train as stream
from . import engine as e

HERE = Path(__file__).parent
FILES = ("PLAN.md","engine.py","train.py","../student_teacher_stream/ledger.py",
         "../student_teacher_stream/measure.py","../student_teacher_stream/train.py",
         "../student_teacher_stream/lock.json","../student_teacher_stream/results.json",
         "../student_trigger/router.py","../student_batches/selector.py")
check, r = e.check,e.r


def build(repo):
    frozen,(streams,episodes,test) = stream.build(repo)
    check(frozen==json.loads((stream.HERE/"lock.json").read_bytes()))
    models = streams["partial"][-1]
    check(e.l.summary(models)==frozen["streams"]["partial"]["models"][-1])
    # The training-only timing audit does not feed these transitions back into expert fitting.
    _,_,_,owners,_ = r.host.load(repo)
    totals = Counter()
    traces = []
    for name,records in episodes.items():
        for ep in records:
            if task_root("retail",ep["task_id"]) not in owners:
                continue
            actor = e.Episode()
            trace = []
            for row in r.prefix(ep):
                actions = e.suggest(row.context,models)
                p = actor.predict()
                check(not actor.past or actor.main.rounds==len(actor.past))
                values = tuple(r.errors(a,row.target)[0] for a in actions)
                trace.append([list(map(str,p[e.MAIN])),values])
                actor.observe(values)
                totals["turns"] += 1
                totals["informative"] += int(len(set(values))>1)
            if trace:
                actor.main.audit()
                actor.shared.audit(True)
                traces.append(root(trace))
                totals["episodes"] += 1
    record = dict(arms=list(e.ARMS),masks=list(e.MASKS),alpha=str(e.ALPHA),
                  model=e.l.summary(models),training=dict(totals,digest=root(traces)),
                  sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return record, (models,episodes,test)


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
