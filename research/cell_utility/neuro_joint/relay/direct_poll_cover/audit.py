from collections import defaultdict
from fractions import Fraction as F
from itertools import permutations
from prefix import root
from ..direct_poll_probe.logs import PRICE,SLOT,prepare,summarize,placement,feed
from ..direct_poll_probe.evidence import sample_bound,RISKS
from ..direct_repeated.study import check
from ..direct_poll_floor.receiver import answer
from ..direct_poll_floor.compact import evaluate
from ..direct_tick_fold.codec import size


def split_check(limit=68):
    seen = 0
    minimum = None
    for n in range(1,limit+1):
        for k in range(n+1):
            fee = 2+size(n,k)
            if n>k:
                fee += 2+size(n-k,n-k)
            gap = fee-(2+size(n,n))
            check(gap>=0,"split charge")
            seen += 1
            minimum = gap if minimum is None else min(minimum,gap)
    return dict(splits=seen,min_gap=minimum)


def stop_bill(row):
    op,options,obs = row
    g,b,r,j = options[0]
    check(all(q[1:3]==(b,r) for q in options),"same termination cost")
    return b+1,r


def cover(worlds,bill,reverse=False):
    # World labels are available only in construction and auditing.
    charges = {}
    for key,(truth,trace) in worlds.items():
        charges[key] = [sum(stop_bill(record)) for record in trace]
        check(all(x<=y for x,y in zip(charges[key],charges[key][1:])),"monotone")
    rows,decisions,failures = {},[],[]

    def scan(keys,j):
        record = worlds[keys[0]][1][j]
        check(all(worlds[k][1][j][0]==record[0] for k in keys),"same prior operation")
        classes = defaultdict(set)
        for k in keys:
            truth,trace = worlds[k]
            classes[stop_bill(trace[j]) if bill else ()].add(truth)
        safe = all(len(v)==1 for v in classes.values())
        end = record[2] is None
        check(all((worlds[k][1][j][2] is None)==end for k in keys),"shared end")
        decisions.append((j,safe,len(keys),len(classes)))
        if safe:
            for k in keys:
                truth,trace = worlds[k]
                b,r = stop_bill(trace[j])
                observed = classes[(b,r) if bill else ()]
                check(observed=={truth},"exact classification")
                g,_,_,m = trace[j][1][0]
                rows[k] = (b,r,g,m,j)
            return
        if end:
            for k in keys:
                for t in keys:
                    if worlds[k][0]==worlds[t][0] or k>=t:
                        continue
                    if not bill or stop_bill(worlds[k][1][j])==stop_bill(worlds[t][1][j]):
                        failures.append((k,t))
            return
        groups = defaultdict(list)
        for k in keys:
            groups[worlds[k][1][j][2]].append(k)
        for reply in sorted(groups,reverse=reverse):
            scan(groups[reply],j+1)

    scan(sorted(worlds,reverse=reverse),0)
    check(bool(failures)==(len(rows)!=len(worlds)),"ambiguity witness")
    return rows,sorted(failures),dict(nodes=len(decisions),tree=root(sorted(decisions)),
        histories=sum(map(len,charges.values())),classified=len(rows),ties=len(failures))


def early(n,passed,amount):
    # Expected cost of the first unsuccessful trial is included.
    length = F(n) if passed==1 else (1-passed**n)/(1-passed)
    return length,amount*length


def schedule(summary,base,threshold):
    size = len(summary)
    costs = [sum(v[:2]) for v in summary.values()]
    values = []
    for i in range(5):
        items = [summary[i,j] for j in range(5)]
        wire = F(sum(v[0] for v in items),5)
        rounds = F(sum(v[1] for v in items),5)
        fee = PRICE*(wire+rounds)
        net = F(sum(v[2] for v in items),5)-fee-base
        values.append(dict(wire=wire,rounds=rounds,gross=fee,net=net))
    p = 1-(1-threshold)*F(2,5)
    sample = [sample_bound(p,a) for a in RISKS]
    schedules = []
    for n in sample:
        checks = {}
        # Active class zero passes. Any other class disagrees at two receiver indices.
        for i,row in enumerate(values):
            for label,w in (("pure",F(0)),("boundary",threshold)):
                if not i and w:
                    continue
                spent = w*values[0]["gross"]+(1-w)*row["gross"]
                pass_prob = F(1) if not i else 1-(1-w)*F(2,5)
                calls,exp = early(n,pass_prob,spent)
                checks[f"{label}/{i}"] = dict(mean=spent,pass_chance=pass_prob,
                    fixed=n*spent,sequential=exp,mean_calls=calls)
        schedules.append(dict(n=n,reserve=n*PRICE*max(costs),invoices=checks))
    return dict(classes=values,size=size,minimum=min(costs),maximum=max(costs),digest=root(sorted(summary.items())),
                fewest_dispatches=min(v[3] for v in summary.values()),most_dispatches=max(v[3] for v in summary.values()),
                worst=min(v[2]-PRICE*(v[0]+v[1])-base for v in summary.values()),
                passing=p,schedules=schedules)


def study(groups,rates,prior,reverse):
    a,b = [prepare(g,rates) for g in groups]
    symbols = tuple(summarize(t,len(a["times"]))[0][SLOT][1] for _,t in a["grid"])
    patterns = [symbols,*sorted(set(permutations(symbols))-{symbols})]
    target = [int(k>SLOT) for k in placement(a["times"],b["times"],0)]
    check(len(patterns)==len(symbols)==5 and all(sum(x!=y for x,y in zip(pattern,symbols,strict=True))==2
              for pattern in patterns[1:]),"rare symbol")
    worlds = {}
    for i,pattern in enumerate(patterns):
        for j,(k,(weight,t)) in enumerate(zip(pattern,b["grid"],strict=True)):
            check(weight==1,"uniform")
            worlds[i,j] = (k==symbols[j],feed((bytes([k]),),t,target))
    receiver = [t for _,t in b["grid"]]
    local = answer([receiver],[F(1)],reverse)[1]
    baseline = [evaluate(local,t,PRICE)[0] for t in receiver]
    check(F(sum(baseline),5)==F(prior["base"]),"same local control")
    threshold = F(prior["threshold"])
    results = {}
    for key,bill in (("log",False),("bill",True)):
        rows,errors,stats = cover(worlds,bill,reverse)
        result = results[key] = dict(**stats)
        if errors:
            result["ambiguous"] = root(errors)
            continue
        details = result["details"] = schedule(rows,F(prior["base"]),threshold)
        paired = [g-PRICE*(w+r)-baseline[j] for (i,j),(w,r,g,m,k) in rows.items()]
        details["paired"] = (min(paired),max(paired))
        comparison = result["matches"] = []
        for name,v in prior["records"].items():
            previous = v["observation"][key]
            if not all(F(d)==F(2,5) for d in previous["miss"]):
                continue
            old = F(v["wire"])+F(v["rounds"])
            before = details["classes"][0]
            check(old>=before["wire"]+before["rounds"],"minimal gross charge")
            comparison.append((name,old,F(v["net"][0])))
        comparison.sort()
    return results
