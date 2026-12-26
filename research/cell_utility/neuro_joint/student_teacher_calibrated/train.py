"""Each device calibrates models fitted without any of its teachers or tasks."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import task_root,root
from ..student_teacher_stream import train as stream
from . import router as c

l, r, check = stream.l,c.r,c.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","router.py","train.py","../student_teacher_stream/ledger.py",
         "../student_teacher_stream/lock.json","../student_teacher_stream/train.py",
         "../student_teacher_anonymous/engine.py","../student_teacher_anonymous/results.json",
         "../student_trigger/router.py","../student_batches/selector.py")


def traces(devices,policies):
    for slot,teacher_set in devices.items():
        for group in teacher_set.values():
            counts = Counter(t.task for trial in group for t in trial)
            for trial in group:
                h = c.History()
                for row in trial:
                    actions = c.suggest(row.context,policies[slot])
                    weight = F(1,3*len(counts)*counts[row.task])
                    yield slot,weight,h,actions,row.target
                    h = h.advance(row.target,actions)


def build(repo):
    _,_,episodes,training,test = r.host.load(repo)
    ids = sorted(set(training.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    prior = json.loads((stream.HERE/"lock.json").read_bytes())
    check(prior["order"]==root(ids))
    allow = stream.authorize(len(ids),"partial")
    check(root(sorted(allow))==prior["streams"]["partial"]["grant_digest"])
    check(not set(ids).intersection(g.owner for g in test.values()))
    local = defaultdict(lambda:defaultdict(list))
    for src in l.SOURCES:
        for ep in episodes[src]:
            task = task_root("retail",ep["task_id"])
            if task not in training or ep["reward_info"]["reward"]!=1:
                continue
            slot = ids.index(training[task])
            if slot in allow:
                local[slot][src].append(tuple(r.prefix(ep)))
    check(set(local)==allow and len(allow)==20)
    used, packets = {}, {}
    for i,groups in local.items():
        for name,trials in groups.items():
            rows = [turn for trial in trials for turn in trial]
            check(all(training[t.task]==ids[i] for t in rows))
            packets[i,name] = l.local(i,name,rows)
            used[i,name] = l.reference(rows,training)
    all_models,excluded = None,{}
    for excluded_slot in (None,*sorted(allow)):
        grant = {k for k in packets if k[0]!=excluded_slot}
        bank = l.Ledger(grant)
        for key in sorted(grant):
            check(bank.receive(packets[key]))
        table = bank.tables()
        check(table==l.cold_sum(used,grant))
        models = l.model(table)
        if excluded_slot is None:
            all_models = models
        else:
            check(all(i!=excluded_slot for i,_ in bank.active))
            excluded[excluded_slot] = models
    check(l.summary(all_models)==prior["streams"]["partial"]["models"][-1])
    leaveout = list(traces(local,excluded))
    ordinary = list(traces(local,{i:all_models for i in allow}))
    check(len(leaveout)==len(ordinary))
    fit = {c.MAIN:c.calibrate(leaveout),"no_extra":c.calibrate(leaveout,strict=True),
           "reduced":c.calibrate(leaveout,reduced=True),"in_sample":c.calibrate(ordinary)}
    verify = {}
    for arm in c.ARMS:
        counts = Counter()
        gains = F(0)
        for _,weight,h,actions,target in (ordinary if arm=="in_sample" else leaveout):
            j,why = c.decide(h,actions,fit,arm)
            counts[why] += 1
            gains += weight*(r.errors(actions[j],target)[0]-r.errors(actions[c.POOL],target)[0])
        verify[arm] = dict(counts,weighted_gain=str(gains/len(allow)))
    out = dict(arms=list(c.ARMS),policy=l.summary(all_models),authorized=len(allow),
               fold_digest=root([l.summary(excluded[i]) for i in sorted(allow)]),
               folds=len(excluded),source_packets=len(packets),turns=len(leaveout),fit=fit,diagnostic=verify,
               sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return out,(all_models,episodes,test)


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
