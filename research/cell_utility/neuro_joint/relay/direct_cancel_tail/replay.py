"""Independent calls per policy. Share only the within-request prior plan."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split,reason,acquire
from ..direct_cancel_cells.model import classify,loss,probabilities,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES
from .solve import optimize,run,METHODS


def profile(fx,u,k,live):
    case,issue = acquire(fx.tools,u,k,reason(k))
    check(not issue,"valid input")
    legs = tuple(probabilities(day,live) for f,day in case.keys)
    return case,legs


def block(fx,u,k,live,bill):
    rows = {}
    initial = None
    for p in PRICES:
        row = {}
        for name in METHODS:
            case,legs = profile(fx,u,k,live)
            bill["details"] += 1
            if initial is None:
                initial = (case,legs)
            check((case,legs)==initial,"common observations")
            if name=="none":
                plans = optimize(case.base,legs,F(p))
            action = plans[name]
            def ask(i):
                bill["queries"] += 1
                return category(query(fx.tools,case.keys[i]))
            path,v = run(case.base,legs,action,ask)
            row[name] = (action,path,v)
        rows[p] = row
    return partition(initial[0].keys),rows


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    for k,u in sample(fx,held,reverse):
        tag,full = block(fx,u,k,live["full"],bills["full"])
        found = {"full":full}
        if tag!="mixed":
            recheck,found[tag] = block(fx,u,k,live[tag],bills[tag])
            check(tag==recheck,"direction")
        data[k] = (tag,found)
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for label,rows in sorted(found.items()):
            for p in PRICES:
                for name in METHODS:
                    a,path,prob = rows[p][name]
                    h.update(encoded([tag,label,p,name,a.first,a.normal,a.cancel,str(a.value),
                                      path,*map(str,prob)])+b"\n")
    return dict(commitment=h.hexdigest(),calls=bills),data


def update(stats,rows,truth):
    for p in PRICES:
        arms = rows[p]
        for name,(a,path,pred) in arms.items():
            c = stats[p][name]
            c["tasks"] += 1
            c["calls"] += len(path)
            c["initial"] += int(bool(path))
            c["followup"] += int(len(path)==2)
            c["raw"] += loss(pred,truth)
            c["net"] += loss(pred,truth)+F(p)*len(path)
            c["expected"] += a.value
            c["hits"] += int(classify(pred)==truth)
            c["false_confirm"] += int(classify(pred)=="confirm" and truth!="confirm")
            c["branch"] += int(a.normal!=a.cancel and None not in (a.normal,a.cancel))
            c["reached"] += int(a.normal!=a.cancel and None not in (a.normal,a.cancel) and len(path)==2)
            ref,pair_path,_ = arms["pair"]
            c["strict"] += int(a.value>ref.value)
            c["different_first"] += int(a.first!=ref.first)
            c["different_path"] += int(path!=pair_path)
            c["changed_second"] += int(a.first==ref.first and len(path)==len(pair_path)==2 and path!=pair_path)


def by_account():
    return defaultdict(lambda:defaultdict(Counter))


def summarize(users):
    fees = {}
    for p in PRICES:
        out = {}
        for name in METHODS:
            records = [v[p][name] for v in users.values()]
            c = Counter()
            for row in records:
                c.update(row)
            n = c["tasks"]
            scores = [v["net"]/v["tasks"] for v in records]
            pairs = {}
            for m in ("one","greedy","pair"):
                diffs = [value-v[p][m]["net"]/v[p][m]["tasks"] for v,value in zip(users.values(),scores,strict=True)]
                pairs[m] = [sum(d<0 for d in diffs),sum(d==0 for d in diffs),sum(d>0 for d in diffs)]
            summary = {k:v for k,v in c.items() if k not in ("raw","net","expected")}
            summary.update(raw=q(c["raw"]/n),net=q(c["net"]/n),expected=q(c["expected"]/n),
                           macro=q(sum(scores)/len(scores)),paired=pairs)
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
        update(groups["all"][u],found["full"],truth)
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
            update(groups["matched"][u],found["full"],truth)
            update(groups["unseen"][u],found[tag],truth)
            update(groups["unseen"+tag][u],found[tag],truth)
    return dict(audit=audit,panels={tag:summarize(v) for tag,v in groups.items()})
