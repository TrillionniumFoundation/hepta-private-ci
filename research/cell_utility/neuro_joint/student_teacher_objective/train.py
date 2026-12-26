"""Use successful, simulated teaching trajectories only. No held-out action evaluation here."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import gateway as g,ranker as a

HERE = Path(__file__).parent
check = g.check
FILES = ("PLAN.md","gateway.py","ranker.py","train.py","test_training.py",
         "../../student/search/host.py","../../student/search/policy.py","../../student/retail.py",
         "../../prefix.py","../../moments.py","../../inputs.json",
         "../student_teacher_stream/lock.json","../student_teacher_stream/train.py",
         "../student_teacher_shadow/models.json","../student_teacher_shadow/session.py",
         "../student_teacher_calibrated/lock.json","../student_teacher_shadow/replay.py")


@dataclass(frozen=True)
class Record:
    source:int
    owner:int
    steps:tuple
    target:tuple


def lesson(tools,db,ep,owner,slot,source,counters):
    prefix,reason = g.cut(ep["messages"],owner,db)
    if reason!="ok":
        counters[reason] += 1
        return None
    labels = g.demo_target(ep,prefix)
    if not labels or not labels<=set(prefix.roster):
        counters["missing_or_wrong_teacher_labels"] += 1
        return None
    session = g.profile(tools,db,owner,prefix)
    visible = []
    steps = []
    for j in range(min(a.MAX,len(session.mentions))):
        visible.append(session.take(j))
        steps.append(a.State(g.tags(prefix.text),session.mentions,tuple(visible)))
    _,seen = session.finish(set())
    order = g.ordered(prefix)
    check(seen==set(order[:len(steps)]))
    target = tuple(j for j,ref in enumerate(order) if ref in labels)
    check(bool(target))
    counters["reads"] += len(steps)
    counters["lessons"] += 1
    counters["beyond_budget"] += int(max(target)>=a.MAX)
    return Record(source,slot,tuple(steps),target)


def material(repo):
    tools,db,eps,owners,test = g.host.load(repo)
    stream = g.shadow.t.stream
    grant = json.loads((stream.HERE/"lock.json").read_bytes())
    ids = sorted(set(owners.values()),key=lambda uid:g.root(["authorized-replay-1",uid]))
    allowed = stream.authorize(len(ids),"partial")
    check(g.root(ids)==grant["order"] and len(allowed)==20 and
          g.root(sorted(allowed))==grant["streams"]["partial"]["grant_digest"])
    check(not set(ids).intersection(group.owner for group in test.values()))
    lessons,counts = [],defaultdict(Counter)
    for i,teacher in enumerate(g.host.SOURCES):
        for ep in eps[teacher]:
            key = g.task_root("retail",ep["task_id"])
            if key not in owners:
                continue
            owner = owners[key]
            slot = ids.index(owner)
            if slot not in allowed:
                counts[teacher]["no_grant"] += 1
                continue
            if ep["reward_info"]["reward"]!=1:
                counts[teacher]["failed"] += 1
                continue
            sample = lesson(tools,db,ep,owner,slot,i,counts[teacher])
            if sample:
                lessons.append(sample)
    return (tools,db,eps,test),lessons,counts


def pairs(trace):
    return [(a.features(state,group),int(group==trace.target)) for state in trace.steps
            for group in state.groups()]


def fit(rows):
    by_owner = defaultdict(list)
    for ep in rows:
        by_owner[ep.owner].extend(pairs(ep))
    data = [pair for part in by_owner.values() for pair in part]
    weights = a.head(data)
    gram,rhs = a.moments(data)
    folds = {}
    for i,records in by_owner.items():
        local_x,local_y = a.moments(records)
        cold = [row for j,v in by_owner.items() if i!=j for row in v]
        x,y = a.moments(cold)
        check(np.array_equal(x,gram-local_x) and np.array_equal(y,rhs-local_y))
        folds[i] = a.head(cold)
    stops = []
    for ep in rows:
        rank = [a.rank(state,folds[ep.owner]) for state in ep.steps]
        for budget in range(2,len(ep.steps)+1):
            final = int(rank[budget-1][0]==ep.target)
            for j in range(budget-1):
                now = int(rank[j][0]==ep.target)
                stops.append((a.stopping(ep.steps[j],budget,rank[j]),final-now))
    model = dict(set=weights,stop=a.head(stops))
    notes = dict(digest=g.root(model),exclusion=g.root(sorted(folds.values())),accounts=len(folds),
                 lessons=len(rows),subset_pairs=len(data),stop_pairs=len(stops),
                 delayed_win=sum(x==1 for _,x in stops),delayed_loss=sum(x==-1 for _,x in stops),
                 set_width=len(weights),stop_width=len(model["stop"]))
    return model,notes


def member(rows):
    current,future = [],[]
    for trace in rows:
        for j,state in enumerate(trace.steps):
            x,y = a.policy.features(state.seen,state.text,state.mentions)
            current.append((x,j in trace.target))
            future.append((y,any(item>j for item in trace.target)))
    return a.head(current),a.head(future)


def build(repo):
    private,rows,counts = material(repo)
    models,notes = {},{}
    for mask,key in zip(a.MASKS,a.TAGS,strict=True):
        chosen = [ep for ep in rows if mask&(1<<ep.source)]
        models[key],notes[key] = fit(chosen)
    models["member"] = member(rows)
    result = dict(teachers=counts,models=notes,member_digest=g.root(models["member"]),authorized=20,
                  subsets=list(a.BUDGETS),salt=g.SALT,main=a.MAIN,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return result,models,private


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
