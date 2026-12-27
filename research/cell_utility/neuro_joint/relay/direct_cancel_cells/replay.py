"""Identical observations for every predictor at a given budget."""
from collections import Counter,defaultdict
from datetime import date
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import sample,inspect,tags
from ..direct_cancel_read.task import (acquire,query,account_split,order,reason,
                                      UNSUPPORTED)
from .model import POLICIES,statistics,deploy,predict,classify,loss

BUDGETS = ("none","one")


def fit(fx,reverse,previous):
    train,_ = account_split(fx.accounts)
    items = sample(fx,train,reverse)
    seen = {}
    reads = 0
    for k,u in items:
        why,case,problem,answers,target = inspect(fx,u,k)
        check(not problem and target!=UNSUPPORTED,"reference inputs")
        reads += len(answers)
        for pair,value in answers.items():
            check(seen.setdefault(pair,value)==value,"changed status")
    model = statistics(seen)
    rates = {date.fromordinal(int(day)).isoformat():[row[0],sum(row)]
             for day,row in model["counts"]["date"].items()}
    check(previous["rates"]==rates,"reference training observations")
    check(previous["training"]["details"]==len(items) and previous["training"]["status"]==reads,"cost")
    _,traffic = deploy(model["counts"])
    return dict(model=model,details=len(items),status=reads,table_bytes=traffic),set(seen)


def forecast(tools,u,k,tables,budget):
    check(budget in BUDGETS,"budget")
    case,problem = acquire(tools,u,k,reason(k))
    if problem:
        return {},0
    itinerary = order(case.keys,"date",{})
    status = None
    n = 0
    if budget=="one":
        n = 1
        status = query(tools,itinerary[0])
        if status is None:
            return {},1
    # No travel identifier is retained by the predictor.
    return predict(case.base,tuple(day for _,day in itinerary[n:]),status,tables),n


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    tables,traffic = deploy(training["model"]["counts"])
    check(traffic==training["table_bytes"],"traffic")
    observations = {}
    bills = {b:Counter() for b in BUDGETS}
    for k,u in sample(fx,held,reverse):
        forecasts = {}
        for b in BUDGETS:
            outputs,n = forecast(fx.tools,u,k,tables,b)
            forecasts[b] = outputs
            bills[b].update(details=1,queries=n,abstained=int(not outputs),
                            equivalence_checks=int(bool(outputs)))
        observations[k] = forecasts
    commitment = sha256()
    for k in sorted(observations):
        for b in BUDGETS:
            outputs = observations[k][b]
            commitment.update(encoded([[str(q) for q in outputs[name]] for name in POLICIES]
                                      if outputs else [])+b"\n")
    return dict(predictions=commitment.hexdigest(),costs=bills),observations


def update(stats,out,truth):
    stats["tasks"] += 1
    if truth==UNSUPPORTED:
        stats["unsupported"] += 1
        return
    stats["valid"] += 1
    if not out:
        stats["abstain"] += 1
        return
    stats["scored"] += 1
    for name,v in out.items():
        predicted = classify(v)
        stats[name+"/hits"] += int(predicted==truth)
        stats[name+"/loss"] += loss(v,truth)
        stats[name+"/false_confirm"] += int(predicted=="confirm" and truth!="confirm")


def summarize(people):
    total = Counter()
    for row in people.values():
        total.update(row)
    supported = [row for row in people.values() if row["scored"]]
    result = {}
    for name in POLICIES:
        def avg(field):
            return str(sum(F(row[name+"/"+field],row["scored"]) for row in supported)/len(supported))
        pairs = {}
        for base in ("calendar","period"):
            diffs = [row[name+"/loss"]-row[base+"/loss"] for row in supported]
            pairs[base] = [sum(z<0 for z in diffs),sum(z==0 for z in diffs),sum(z>0 for z in diffs)]
        result[name] = dict(hits=total[name+"/hits"],false_confirm=total[name+"/false_confirm"],
                            mean_loss=str(total[name+"/loss"]/total["scored"]) if supported else None,
                            account_accuracy=avg("hits") if supported else None,
                            account_loss=avg("loss") if supported else None,pairs=pairs)
    return dict(accounts=len(people),scored_accounts=len(supported),tasks=total["tasks"],
                scored=total["scored"],unsupported=total["unsupported"],abstain=total["abstain"],rules=result)


def evaluate(fx,reverse,known,observations):
    _,held = account_split(fx.accounts)
    numbers = {num for num,day in known}
    audit = Counter()
    people = {b:defaultdict(lambda:defaultdict(Counter)) for b in BUDGETS}
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,truth = inspect(fx,u,k)
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[truth] += 1
        for b in BUDGETS:
            for t in tags(answers,known,numbers):
                update(people[b][t][u],observations[k][b],truth)
    return dict(audit=audit,metrics={b:{k:summarize(v) for k,v in gr.items()} for b,gr in people.items()})
