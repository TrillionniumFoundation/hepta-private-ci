"""Sealed predictions from fixed tables. No lookup by training key."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import acquire,reason,account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import loss,classify,key as period
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_graph.edges import predict
from ..direct_cancel_graph.replay import compare
from ..direct_cancel_online.replay import write_number
from .counts import owner,ARMS,ORDERS,PREFIXES,CELLS,tag


PRICE = F(1,100000)
GROUPS = dict(all=("full",),unseen=("0","1"),unseen0=("0",),unseen1=("1",))


def select(fx,reverse,tables):
    _,held = account_split(fx.accounts)
    requests = {}
    for k,u in sample(fx,held,reverse):
        case,problem = acquire(fx.tools,u,k,reason(k))
        check(not problem,"request")
        side = partition(case.keys)
        requests[k] = u,case,side
    digest = sha256()
    outputs = {}
    cache = {}
    evaluations = 0
    for run,model in tables.items():
        digest.update(encoded(run))
        n = int(run.split("/")[-1])
        current = {}
        for k in sorted(requests):
            u,case,side = requests[k]
            descriptor = case.base,tuple(sorted(period(day,"period") for _,day in case.keys))
            i = owner(u,n)
            for name in ("full",) if side=="mixed" else ("full",side):
                scored = {}
                for a in ARMS:
                    table = model[name][i][a]
                    key = descriptor,tuple(sorted(table.items()))
                    if key not in cache:
                        cache[key] = predict(case,table)
                    out = cache[key]
                    scored[a] = out
                    evaluations += 1
                    for v in out:
                        write_number(digest,v)
                current[k,name] = scored
        outputs[run] = current
    return dict(commitment=digest.hexdigest(),details=len(requests),forecasts=evaluations,
                distinct_inputs=len(cache)),outputs


def ledger(predictions,labels):
    series = defaultdict(lambda:defaultdict(Counter))
    memo = {}
    for (k,name),values in predictions.items():
        u,y = labels[k]
        rec = series[name][u]
        rec["n"] += 1
        for a,p in values.items():
            if (p,y) not in memo:
                z = classify(p)
                memo[p,y] = loss(p,y),int(z==y),int(z=="confirm" and y!="confirm")
            val,h,f = memo[p,y]
            rec[a] += val
            rec[a+"/hits"] += h
            rec[a+"/wrong"] += f
    result = {}
    for group,panels in GROUPS.items():
        rows = defaultdict(Counter)
        for name in panels:
            for u,row in series[name].items():
                rows[u].update(row)
        result[group] = dict(rows)
    return result


def report(rows,before,lower,ledger,n):
    count = sum(v["n"] for v in rows.values())
    out = {}
    sums = {a:sum(row[a] for row in rows.values()) for a in ARMS}
    for a in ARMS:
        p = sum(row[a]/row["n"] for row in rows.values())/len(rows)
        beats = compare([r[a]-r["dense"] for r in rows.values()])
        paired = []
        for old in (before,lower):
            if old is None:
                paired.append(None)
                continue
            check(set(old)==set(rows),"accounts")
            values = [rows[u][a]-old[u][a] for u in rows]
            paired.append([q(-sum(values)),*compare(values)])
        wire = None if a in ("central","copies") else (0 if a=="local" else sum(v["wire"][a] for v in ledger))
        saving = sums["local"]-sums[a]
        net = None if wire is None else q(saving-wire*PRICE)
        out[a] = [q(sums[a]/count),q(p),sum(r[a+"/hits"] for r in rows.values()),
                  sum(r[a+"/wrong"] for r in rows.values()),wire,q(saving),net,beats,*paired]
    if n==1:
        check(len(set(v[0] for v in out.values()))==1,"one party")
    if n==2:
        check(out["ring"]==out["dense"],"two parties")
    return dict(accounts=len(rows),tasks=count,metrics=out)


def score(fx,reverse,known,training,observations,prior):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        side = partition(case.keys)
        if side!="mixed":
            check(not known[side]&{x for x,day in values},"test numbers")
        audit[side] += 1
        audit["details"] += 1
        audit["status"] += len(values)
        labels[k] = u,y
    results = {}
    for order in ORDERS:
        past = {}
        for size in PREFIXES:
            lower = None
            for n in CELLS:
                run = tag(order,size,n)
                groups = ledger(observations[run],labels)
                result = {}
                for group,t in groups.items():
                    fees = [training["cases"][run][s] for s in GROUPS[group]]
                    before = past[n][group] if n in past else None
                    more = lower[group] if lower else None
                    row = report(t,before,more,fees,n)
                    if n==8 and size==333:
                        for a in ARMS[:-1]:
                            bench = prior["panels"][group]["metrics"][a]
                            m = row["metrics"][a]
                            check(m[:2]+[m[2]*10**12,m[3]*10**12]==
                                  [bench[v] for v in ("loss","macro","hits","false")],"endpoint")
                    result[group] = row
                results[run] = result
                lower = groups
                past[n] = groups
    return dict(cases=results,audit=audit)