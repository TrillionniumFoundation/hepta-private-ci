"""Holdout by both account and a separately hashed flight panel."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import digest,query,account_split,reason,acquire
from ..direct_cancel_cells.model import statistics,evaluate,classify,loss,packet,parse
from .value import choose,PRICES,RULES


def panel(flight):
    return digest("cancel-number-v1/"+flight)[0]&1


def partition(keys):
    sides = {panel(f) for f,d in keys}
    return str(next(iter(sides))) if len(sides)==1 else "mixed"


def pack_tables(table):
    live,fees = {},{}
    for key in ("date","period"):
        msg = packet(key,0,table)
        live[key] = [(key,parse(key,0,msg))]
        fees[key] = len(msg)
    return live,fees


def fit(fx,reverse,previous):
    train,_ = account_split(fx.accounts)
    records = sample(fx,train,reverse)
    seen = {}
    reads = 0
    for k,u in records:
        _,_,issue,values,_ = inspect(fx,u,k)
        check(not issue,"training")
        for key,status in values.items():
            check(seen.setdefault(key,status)==status,"stable")
        reads += len(values)
    observed = statistics(seen)
    check(observed==previous["model"] and (len(records),reads)==(previous["details"],previous["status"]),
          "training parity")
    tabs,numbers = {},{}
    for name in ("full","0","1"):
        values = {p:v for p,v in seen.items() if name=="full" or str(panel(p[0]))!=name}
        counts = statistics(values)["counts"]
        table = {k:counts[k] for k in ("date","period")}
        numbers[name] = {k for k,day in values}
        tabs[name] = dict(labels=len(values),numbers=len(numbers[name]),counts=table,
                          bytes=pack_tables(table)[1])
    check(not numbers["0"]&numbers["1"] and numbers["0"]|numbers["1"]==numbers["full"],"panels")
    return dict(tables=tabs,details=len(records),status=reads),numbers


def play(fx,u,k,tables,rule):
    case,issue = acquire(fx.tools,u,k,reason(k))
    check(not issue,"known valid reservation")
    target = partition(case.keys)
    live = tables["period" if rule.startswith("period") else "date"]
    idx,before,gain = choose(case,live,rule,check_all=rule in ("value","period_early"))
    after = before
    if idx is not None:
        status = query(fx.tools,case.keys[idx])
        check(status is not None,"known valid status")
        days = tuple(v[1] for j,v in enumerate(case.keys) if j!=idx)
        after = evaluate(case.base,days,status,live)
    return target,(idx,before,after,gain)


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    for k,u in sample(fx,held,reverse):
        found = {}
        group = None
        for name in ("full","0","1"):
            if name!="full" and name!=group:
                continue
            rows = {}
            for rule in RULES:
                tag,v = play(fx,u,k,live[name],rule)
                if group is None:
                    group = tag
                check(tag==group,"panel selection")
                rows[rule] = v
                bills[name]["details"] += 1
                bills[name]["queries"] += int(v[0] is not None)
            found[name] = rows
        data[k] = (group,found)
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for name,rows in sorted(found.items()):
            for rule in RULES:
                idx,before,after,gain = rows[rule]
                h.update(encoded([tag,name,rule,idx,*map(str,before),*map(str,after),str(gain)])+b"\n")
    return dict(commitment=h.hexdigest(),calls=bills),data


def update(c,rows,truth):
    c["tasks"] += 1
    for rule,(idx,before,out,gain) in rows.items():
        answer = classify(out)
        value = loss(out,truth)
        c[rule+"/cost"] += int(idx is not None)
        c[rule+"/hits"] += int(answer==truth)
        c[rule+"/false"] += int(answer=="confirm" and truth!="confirm")
        c[rule+"/raw"] += value
        c[rule+"/gain"] += loss(before,truth)-value
        c[rule+"/expected"] += gain
        c[rule+"/changed"] += int(idx!=rows["early"][0])


def net(row,rule,price):
    return (row[rule+"/raw"]+F(price)*row[rule+"/cost"])/row["tasks"]


def summary(users):
    total = Counter()
    for row in users.values():
        total.update(row)
    n = total["tasks"]
    check(n>0,"empty panel")
    out = {}
    for rule in RULES:
        raw,gain,expected = (total[rule+"/"+k]/n for k in ("raw","gain","expected"))
        prices = (rule.split("@")[1],) if "@" in rule else PRICES
        fees = {}
        for p in prices:
            scores = [net(row,rule,p) for row in users.values()]
            pairs = {}
            for reference in ("none","early"):
                deltas = [a-net(row,reference,p) for row,a in zip(users.values(),scores,strict=True)]
                pairs[reference] = [sum(v<0 for v in deltas),sum(v==0 for v in deltas),sum(v>0 for v in deltas)]
            fees[p] = dict(net=q(net(total,rule,p)),macro=q(sum(scores)/len(scores)),paired=pairs)
        out[rule] = dict(reads=total[rule+"/cost"],hits=total[rule+"/hits"],false_confirm=total[rule+"/false"],
                         raw=q(raw),gain=q(gain),expected=q(expected),changed=total[rule+"/changed"],prices=fees)
    return dict(tasks=n,accounts=len(users),policies=out)


def q(value):
    """Report integer trillionths, rounding only after exact aggregation."""
    check(isinstance(value,F),"rational")
    return round(value*10**12)


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(Counter))
    audit = Counter()
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,truth = inspect(fx,u,k)
        check(not problem,"known valid audit")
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
    return dict(audit=audit,panels={tag:summary(v) for tag,v in groups.items()})
