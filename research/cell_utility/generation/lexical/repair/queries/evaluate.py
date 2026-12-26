"""Exact accounting over every omission of the strict first plan."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import torch

from ....data import require
from .. import fit
from ..simulator import Local,classes,inventory
from .audit import run,reply
from .policy import FIVE,OPS,SCHEDULES,optimal

HERE = Path(__file__).resolve().parent
RECOVERY = ("full","touched","selective")
ALL = dict(SCHEDULES,adaptive="adaptive",adaptive_permissions="adaptive_permissions")


def summary(rows):
    count = len(rows)
    use = [row.calls for row in rows]
    return dict(total=count,passed=sum(row.passed for row in rows),requests=sum(use),
                reads=sum(row.questions for row in rows),writes=sum(row.writes for row in rows),
                checks=sum(row.checks for row in rows),mean=sum(use)/count,worst=max(use),
                guarded_steps=sum(row.audits for row in rows),guard_violations=0,
                pending_final=0,worsened=0,full_equivalent=sum(r.passed and not r.differences for r in rows),
                differences=dict(Counter(field for r in rows for field in r.differences)))


def normal(rows,standard):
    extra = Counter()
    redundant = 0
    for row,baseline in zip(rows,standard):
        require(set(baseline.first)<=set(row.first),"skipped repair")
        surplus = set(row.first)-set(baseline.first)
        redundant += bool(surplus)
        extra.update(surplus)
    return dict(**summary(rows),redundant_cases=redundant,extra=sum(extra.values()),
                extra_by_group=[sum(extra[i] for i in acts) for acts in OPS])


def failed(batches,standard):
    rows = [r for batch in batches for r in batch]
    n = len(standard)
    extra = [z.calls-b.calls for batch,b in zip(batches,standard) for z in batch]
    task_total = sum(sum(z.calls for z in batch)/len(batch) for batch in batches)
    return dict(**summary(rows),extra=sum(extra),extra_worst=max(extra),
                mean_original_tasks=task_total/n,
                pending_after_omission=sum(z.pending_before for z in rows),
                retried_writes=sum(len(z.retried) for z in rows),
                excess_over_one_write=sum(len(z.retried)-1 for z in rows))


def panel(users,model):
    standards = []
    schedules = {name:[] for name in ALL}
    missing = {name:[] for name in RECOVERY}
    support = set()
    for user in users:
        # Counterfactual support and independent parser checks stay on extra copies.
        seen = user.copy().read()
        support.add(seen)
        require(tuple(x for g in FIVE for x in reply(user.copy(),g))==seen,
                "five separate answer parsers vs previous joint parser")
        baseline,reference = run(user,model)
        standards.append(baseline)
        require(baseline.passed and baseline.first,"strict initial repair")
        for key,questions in ALL.items():
            row,_ = run(user,model,groups=questions,reference=reference)
            schedules[key].append(row)
        for protocol in RECOVERY:
            variants = []
            for pos in range(len(baseline.first)):
                row,_ = run(user,model,skip=pos,strategy=protocol,reference=reference)
                require(row.first==baseline.first and row.checks==2,"first plan or retry")
                require(row.retried==((7,8) if baseline.first[pos] in (7,8)
                                     else (baseline.first[pos],)),"superfluous recovery")
                variants.append(row)
            missing[protocol].append(variants)
        delta = [row.calls-baseline.calls for row in missing["selective"][-1]]
        require((max(delta),sum(delta))==optimal(baseline.first)[:2],"planner objective")
    require(schedules["111"]==standards,"strict replay")
    report = {name:normal(rows,standards) for name,rows in schedules.items()}
    stress = {name:failed(batches,standards) for name,batches in missing.items()}
    for name,item in stress.items():
        item["saved"]=stress["full"]["requests"]-item["requests"]
        item["saved_per_task"]=stress["full"]["mean_original_tasks"]-item["mean_original_tasks"]
    witnesses = sum(sum(x==h for x,h in zip(row,fit.HEALTHY))<=1 for row in support)
    return dict(normal=report,one_omission=stress,distinct_answers=len(support),
                worst_case_witnesses=witnesses,strict_reference=summary(standards))


def prepare(repo):
    start = clock()
    torch.set_num_threads(1)
    roster,reports = fit.sources(repo)
    cases,counts = inventory(repo,roster)
    lib = classes(repo)
    users = [Local(lib,c) for c in cases.pop("train")]
    data,success = fit.intervene(users)
    models,stats = fit.train(data,success,reports)
    previous = json.loads((HERE.parent/"lock.json").read_text())
    require(dict(inventory=counts,sources=reports,summary=stats)==previous,"original training lock")
    model = models["stump"]
    for i in range(256):
        bits = tuple(bool(i&(1<<k)) for k in range(8))
        require(model.choose(bits)==fit.hand(bits),"component agreement")
    times = dict(refit_ns=clock()-start)
    start = clock()
    train = panel(users,model)
    times["training_panel_ns"] = clock()-start
    return dict(digest=stats["digest"],agreement=256,training=train),times,(lib,cases,model)


def study(repo,phase):
    require(phase in ("train","score"),"phase")
    locked,times,(lib,cases,model) = prepare(repo)
    if phase=="train":
        return locked,times
    require(locked==json.loads((HERE/"lock.json").read_text()),"diagnostic lock")
    start = clock()
    active = [Local(lib,r) for r in cases["four"]+cases["many"]]
    result = panel(active,model)
    times["replay_ns"] = clock()-start
    old = json.loads((HERE.parent/"results.json").read_text())["main"]["all"]["models"]["stump"]
    current = result["strict_reference"]
    require((current["requests"],current["writes"],current["passed"])==
            (old["calls"],old["requests"],old["passed"]),"strict prior replay")
    return result,times


if __name__=="__main__":
    value,timing = study(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(timing,indent=2,sort_keys=True),file=sys.stderr)
    fit.emit(value)
