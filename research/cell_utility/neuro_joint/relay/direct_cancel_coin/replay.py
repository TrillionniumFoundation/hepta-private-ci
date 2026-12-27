from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from random import Random
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split,order
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from .policy import RULES,offer,after


def block(fx,u,k,live,bill,position):
    rows = {}
    initial = None
    for p in PRICES:
        row = {}
        for name in RULES:
            case,legs = profile(fx,u,k,live)
            bill["details"] += 1
            if initial is None:
                initial = (case,legs)
            check((case,legs)==initial,"common observations")
            m = len(legs)
            prior = posterior(case.base,legs,1)
            buy,delta,certificate = offer(prior,case.base,m,F(p),name)
            value = index = None
            if buy:
                if name=="early":
                    index = case.keys.index(order(case.keys,"date",{})[0])
                else:
                    index = Random(24512837+position).randrange(m)
                value = category(query(fx.tools,case.keys[index]))
                bill["queries"] += 1
            forecast = after(prior,case.base,m,name,delta,value)
            row[name] = (index,value,prior,forecast,certificate,delta)
        check((row["face"][0] is None)==(row["early"][0] is None),"purchase")
        check(row["face"][:2]==row["uniform"][:2],"index")
        rows[p] = row
    return partition(initial[0].keys),rows


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    for k,u in sample(fx,held,reverse):
        tag,full = block(fx,u,k,live["full"],bills["full"],positions[k])
        found = {"full":full}
        if tag!="mixed":
            recheck,found[tag] = block(fx,u,k,live[tag],bills[tag],positions[k])
            check(tag==recheck,"direction")
        data[k] = (tag,found)
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for label,rows in sorted(found.items()):
            for p in PRICES:
                for name in RULES:
                    index,value,prior,forecast,certificate,delta = rows[p][name]
                    h.update(encoded([tag,label,p,name,index,value,str(certificate),str(delta),
                                      *map(str,prior),*map(str,forecast)])+b"\n")
    return dict(commitment=h.hexdigest(),calls=bills),data


def update(stats,rows,truth,case,answers):
    statuses = tuple(category(answers[key]) for key in case.keys)
    m = len(statuses)
    for p in PRICES:
        for name,record in rows[p].items():
            index,value,prior,forecast,certificate,delta = record
            buy = index is not None
            if buy:
                check(value==statuses[index],"paid observation")
            check(after(prior,case.base,m,name,delta,value)==forecast,"forecast")
            prices = F(p)*int(buy)
            initial = loss(prior,truth)
            net = initial-loss(forecast,truth)-prices
            # The deterministic control receives its actual earliest-date choice only.
            branches = statuses if buy and name in ("face","uniform") else (value,)
            candidates = [after(prior,case.base,m,name,delta,v) for v in branches]
            gains = [initial-loss(out,truth)-prices for out in candidates]
            mean = sum(gains)/len(gains)
            if certificate is not None:
                check(mean>=certificate>=0,"expected guarantee")
            scores = stats[p][name]
            scores["min_expected"] = min(mean,scores["min_expected"]) if scores["tasks"] else mean
            scores["min_sample"] = min(net,scores["min_sample"]) if scores["tasks"] else net
            scores["tasks"] += 1
            scores["buy"] += int(buy)
            scores["multi"] += int(buy and m>1)
            scores["binary"] += int(buy and m>1 and case.base)
            scores["hit"] += int(classify(forecast)==truth)
            scores["false_confirm"] += int(classify(forecast)=="confirm" and truth!="confirm")
            scores["expected_hits"] += F(sum(classify(v)==truth for v in candidates),len(candidates))
            scores["expected_false"] += F(sum(classify(v)=="confirm" and truth!="confirm" for v in candidates),
                                           len(candidates))
            scores["expected"] += mean
            scores["sample"] += net
            scores["sample_better"] += int(net>0)
            scores["sample_worse"] += int(net<0)
            scores["expected_better"] += int(mean>0)
            scores["expected_worse"] += int(mean<0)
            scores["possible_loss"] += int(min(gains)<0)
            if certificate is not None and name!="early":
                scores["certificate"] += certificate


def by_account():
    return defaultdict(lambda:defaultdict(Counter))


def summarize(users):
    fees = {}
    for p in PRICES:
        out = {}
        for name in RULES:
            records = [v[p][name] for v in users.values()]
            c = Counter()
            for row in records:
                c.update(row)
            n = c["tasks"]
            summary = {k:v for k,v in c.items() if type(v) is int}
            for field in ("expected","sample"):
                gains = [v[field]/v["tasks"] for v in records]
                summary[field+"_accounts"] = [sum(g>0 for g in gains),sum(g==0 for g in gains),sum(g<0 for g in gains)]
                summary[field+"_macro"] = q(sum(gains)/len(gains))
                summary[field] = q(c[field]/n)
                summary["min_"+field] = q(min(v["min_"+field] for v in records))
            if "certificate" in c:
                summary["certificate"] = q(c["certificate"]/n)
            for field in ("expected_hits","expected_false"):
                summary[field] = q(c[field]/n)
            out[name] = summary
        fees[p] = out
    return dict(accounts=len(users),prices=fees)


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(by_account))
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
    return dict(audit=audit,panels={tag:summarize(v) for tag,v in groups.items()})
