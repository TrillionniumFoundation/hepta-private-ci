"""Replay the same public prefix, with counterfactual actions committed before each score."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_teacher_objective import live as v
from . import freeze as f

a,g,z,check = f.a,f.g,f.z,f.check
ARMS = tuple(name for name,_,_,_ in f.CASES)
OLD = ("mask_7","set_full","member_stop")
PRIMARY = tuple(k for k in ARMS if k!=f.MAIN)+OLD


def execute(tools,db,owner,prefix,budget,table):
    session = g.profile(tools,db,owner,prefix)
    check(tuple(session._handles)==g.ordered(prefix))
    events = []
    result = z.execute(table,g.tags(prefix.text),session.mentions,budget,session.take,events)
    selected,read = session.finish(set(result))
    check(selected<=read<=set(prefix.roster) and len(events)==len(read)<=budget)
    changes = sum(k in table for k,rule in events)
    return (selected,read,len(prefix.roster)),changes


def delta(default,trial,visits):
    return dict(added=int(trial["correct"]>default["correct"]),
                lost=int(trial["correct"]<default["correct"]),
                extra_reads=max(0,trial["reads"]-default["reads"]),
                saved_reads=max(0,default["reads"]-trial["reads"]),
                changed_calls=visits,affected=int(visits>0))


def tally(material,tables):
    tools,db,eps,test = material
    groups = defaultdict(Counter)
    signature = sha256(db.model_dump_json().encode()).digest()
    counts = defaultdict(Counter)
    for teacher in g.host.SOURCES:
        for ep in eps[teacher]:
            key = g.task_root("retail",ep["task_id"])
            if key not in test:
                continue
            owner = test[key].owner
            prefix,why = g.cut(ep["messages"],owner,db)
            counts[teacher][why] += 1
            solved = {(b,k):execute(tools,db,owner,prefix,b,tables[b,k]) if prefix else (None,0)
                      for b in a.BUDGETS for k in ARMS}
            for budget in a.BUDGETS:
                truth = test[key].target
                ref = v.metrics(solved[budget,"fixed"][0],truth,budget)
                for arm in ARMS:
                    outcome,visits = solved[budget,arm]
                    data = v.metrics(outcome,truth,budget)
                    if prefix:
                        data.update(delta(ref,data,visits))
                    groups[budget,arm,teacher,key].update(data)
    check(signature==sha256(db.model_dump_json().encode()).digest())
    check(all(vv["trials"]==4 for vv in groups.values()))
    return groups,dict(counts)


def run(repo):
    lock,tables,material,models = f.build(repo)
    check(lock==json.loads((f.HERE/"lock.json").read_bytes()))
    earlier = json.loads((v.t.HERE/"results.json").read_bytes())
    groups,reasons = tally(material,tables)
    old,old_reasons = v.tally(*material,models)
    check(old_reasons==reasons==earlier["cut"])
    report,paired = {},{}
    total,verified = 0,0
    draws = np.random.default_rng(26122602).integers(0,23,size=(v.N,23))
    for budget in a.BUDGETS:
        means = {}
        table = report[str(budget)] = {}
        for arm in ARMS:
            data,values = v.summary(groups,material[-1],budget,arm)
            table[arm] = data
            total += data["raw"]["reads"]
            means[arm] = values.mean(axis=0)[:,2]
        for arm in v.ARMS:
            data,values = v.summary(old,material[-1],budget,arm)
            check(data==earlier["results"][str(budget)][arm])
            verified += data["raw"]["reads"]
            if arm=="mention_first":
                base = table["fixed"]
                check(all(data[key]==base[key] for key in ("correct","reads","net","by_source")))
                check(all(data["raw"][key]==base["raw"][key] for key in v.FIELDS))
            means[arm] = values.mean(axis=0)[:,2]
        if budget==a.MAX:
            for arm in PRIMARY:
                paired[arm] = v.interval(means[f.MAIN]-means[arm],draws,len(PRIMARY))
    check(len(paired)==13 and verified==earlier["tool_calls"])
    return dict(results=report,cut=reasons,paired=paired,old_verified=True,unchanged=True,
                comparisons=len(paired),draws=v.N,all_pass=all(x["positive"] for x in paired.values()),
                budget=a.MAX,tool_calls=total,old_tool_calls=verified,
                files={k:sha256((f.HERE/k).read_bytes()).hexdigest() for k in ("lock.json","live.py","test_live.py")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
