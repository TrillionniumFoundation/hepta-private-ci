"""Commit exact bounds and seed realizations before checking fixed simulator worlds."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from hashlib import sha256
from random import Random
from time import perf_counter_ns,process_time_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from .solve import solve,GOAL
from .bound import verify


def proposal(case,legs):
    t,c = perf_counter_ns(),process_time_ns()
    prior = posterior(case.base,legs,1)
    witness = solve(prior,case.base,len(legs))
    check(verify(prior,case.base,len(legs),witness['policy'],witness['weights'])==
          (witness['lower'],witness['upper']),"request certificate")
    return prior,witness,perf_counter_ns()-t,process_time_ns()-c


def block(fx,u,k,live,bill,position,costs):
    selected = {}
    initial = None
    for price in PRICES:
        case,legs = profile(fx,u,k,live)
        bill["details"] += 1
        if initial is None:
            initial = case,legs
            prior,witness,wall,cpu = proposal(case,legs)
            costs.update(wall_ns=wall,cpu_ns=cpu)
        check((case,legs)==initial,"unchanged observation")
        buy = witness["lower"]>F(price)
        if buy:
            idx = Random(24512837+position).randrange(len(legs))
            status = category(query(fx.tools,case.keys[idx]))
            forecast = witness["policy"][status]
            bill["queries"] += 1
        else:
            idx,status,forecast = None,None,prior
        selected[price] = (idx,status,forecast)
    return partition(initial[0].keys),(prior,witness,selected)


def summarize(records):
    gaps,counts = [],Counter()
    issued = Counter()
    for prior,v,selected in records:
        gap = v["upper"]-v["lower"]
        gaps.append(gap)
        counts[v["route"]] += 1
        counts["iterations"] += v["iterations"]
        counts["wider"] += int(gap>GOAL)
        counts["better"] += int(v["lower"]>v["control"])
        counts["improved_by_goal"] += int(v["lower"]>v["control"]+GOAL)
        if v["route"]=="slsqp":
            counts["slsqp_status_"+str(v["status"])] += 1
        for price in PRICES:
            issued[price+"/buy"] += int(selected[price][0] is not None)
            issued[price+"/uncertain"] += int(v["lower"]<=F(price)<v["upper"])
            issued[price+"/extra"] += int(v["control"]<=F(price)<v["lower"])
    return dict(n=len(gaps),counts=counts,issued=issued,max_gap=str(max(gaps)),
                mean_gap_1e15=round(sum(gaps)*10**15/len(gaps)),
                outside=[str(v) for v in sorted(gaps) if v>GOAL])


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    costs = Counter()
    solve.cache_clear()
    for k,u in sample(fx,held,reverse):
        tag,full = block(fx,u,k,live["full"],bills["full"],positions[k],costs)
        found = {"full":full}
        if tag!="mixed":
            recheck,found[tag] = block(fx,u,k,live[tag],bills[tag],positions[k],costs)
            check(tag==recheck,"panel")
        data[k] = tag,found
    costs.update(cache_hits=solve.cache_info().hits,cache_misses=solve.cache_info().misses)
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for name,(prior,v,selected) in sorted(found.items()):
            h.update(encoded([tag,name,*map(str,prior),str(v["lower"]),str(v["upper"]),
                              *map(str,v["weights"]),*[str(x) for row in v["policy"] for x in row]])+b"\n")
            for price,(idx,val,forecast) in sorted(selected.items()):
                h.update(encoded([price,idx,val,*map(str,forecast)])+b"\n")
    bounds = {name:summarize(found[name] for tag,found in data.values() if name in found) for name in live}
    return dict(commitment=h.hexdigest(),calls=bills,bounds=bounds),data,dict(costs)


def update(stats,record,truth_label,case,answers):
    prior,v,selected = record
    statuses = tuple(category(answers[key]) for key in case.keys)
    for price,(idx,status,forecast) in selected.items():
        c = stats[price]
        buy = idx is not None
        cost = F(price)*int(buy)
        c["tasks"] += 1
        c["buy"] += int(buy)
        c["multi"] += int(buy and len(statuses)>1)
        c["floor"] += max(F(0),v["lower"]-F(price))
        c["ceiling"] += max(F(0),v["upper"]-F(price))
        c["control"] += max(F(0),v["control"]-F(price))
        if buy:
            check(status==statuses[idx] and forecast==v["policy"][status],"purchase")
        out = [v["policy"][s] for s in statuses] if buy else [prior]
        old = loss(prior,truth_label)
        delta = [old-loss(t,truth_label)-cost for t in out]
        actual = old-loss(forecast,truth_label)-cost
        mean = sum(delta)/len(delta)
        check(mean>=max(F(0),v["lower"]-F(price)),"expected gain")
        c["expected"] += mean
        c["sample"] += actual
        c["hits"] += int(classify(forecast)==truth_label)
        c["false"] += int(classify(forecast)=="confirm" and truth_label!="confirm")
        c["expected_hits"] += F(sum(classify(t)==truth_label for t in out),len(out))
        c["expected_false"] += F(sum(classify(t)=="confirm" and truth_label!="confirm" for t in out),len(out))
        c["possible_loss"] += int(min(delta)<0)
        c["losses"] += int(actual<0)
        c["worst"] = min(c["worst"],actual) if c["tasks"]>1 else actual


def metrics(users):
    fees = {}
    for p in PRICES:
        records = [rows[p] for rows in users.values()]
        c = Counter()
        for row in records:
            c.update(row)
        n = c["tasks"]
        summary = {k:v for k,v in c.items() if type(v) is int}
        for name in ("floor","ceiling","control","expected","sample","expected_hits","expected_false"):
            summary[name] = q(c[name]/n)
        for name in ("expected","sample"):
            gains = [row[name]/row["tasks"] for row in records]
            summary[name+"_accounts"] = [sum(x>0 for x in gains),sum(x==0 for x in gains),sum(x<0 for x in gains)]
            summary[name+"_macro"] = q(sum(gains)/len(gains))
        summary["worst"] = q(min(row["worst"] for row in records))
        fees[p] = summary
    return dict(accounts=len(users),prices=fees)


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    audit = Counter()
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,truth = inspect(fx,u,k)
        check(not problem,"valid audit")
        tag,found = data[k]
        check(partition(case.keys)==tag,"panel")
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[tag] += 1
        update(groups["all"][u],found["full"],truth,case,answers)
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
            update(groups["matched"][u],found["full"],truth,case,answers)
            update(groups["unseen"][u],found[tag],truth,case,answers)
            update(groups["unseen"+tag][u],found[tag],truth,case,answers)
    return dict(audit=audit,panels={tag:metrics(v) for tag,v in groups.items()})
