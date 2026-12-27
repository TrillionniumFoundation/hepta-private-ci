"""Read-only repeated shadow calls with exact accounting per reservation."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split,order
from ..direct_cancel_cells.model import classify,loss,category,LABELS
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES
from ..direct_cancel_tail.solve import optimize
from ..direct_cancel_tail.replay import profile
from .guard import RULES,act


def block(fx,u,k,live,bill):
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
            if name=="none":
                program = optimize(case.base,legs,F(p))
            def ask(i):
                bill["queries"] += 1
                return category(query(fx.tools,case.keys[i]))
            seq = [case.keys.index(x) for x in order(case.keys,"date",{})]
            row[name] = act(case.base,legs,seq,program,name,F(p),ask)
        check(row["one"]["path"]==row["project"]["path"],"purchase")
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
                for name in RULES:
                    a = rows[p][name]
                    h.update(encoded([tag,label,p,name,a["path"],a["prepay"],a["support"],
                                      str(a["guarantee"]),str(a["actual_bound"]),*map(str,a["answer"])])+b"\n")
    return dict(commitment=h.hexdigest(),calls=bills),data


def update(stats,rows,truth):
    for p in PRICES:
        for name,record in rows[p].items():
            c = stats[p][name]
            k = len(record["path"])
            reserve = record["prepay"]
            allowed = record["support"]
            check(LABELS.index(truth) in allowed,"feasibility")
            answer = record["answer"]
            predicted = classify(answer)
            fee = F(p)*k
            gain = loss(record["prior"],truth)-loss(answer,truth)-fee
            check(gain>=record["actual_bound"],"bound violation")
            if record["guarantee"] is not None:
                check(gain>=record["guarantee"]>=0,"guarantee violation")
                c["guarantee"] += record["guarantee"]
                c["tight"] += int(gain==record["guarantee"])
            c["worst"] = min(gain,c["worst"]) if c["tasks"] else gain
            c["tasks"] += 1
            c["accepted"] += int(k>0)
            c["calls"] += k
            c["reserved"] += reserve
            c["exact"] += int(len(allowed)==1)
            c["early_exact"] += int(len(allowed)==1 and k<reserve)
            c["partial"] += int(len(allowed)>1 and k>0)
            c["hits"] += int(predicted==truth)
            c["false_confirm"] += int(predicted=="confirm" and truth!="confirm")
            c["raw"] += loss(answer,truth)
            c["net"] += loss(answer,truth)+fee
            c["gain"] += gain
            c["negative_bound"] += int(record["actual_bound"]<0)
            c["improved"] += int(gain>0)
            c["lost"] += int(gain<0)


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
            gains = [v["gain"]/v["tasks"] for v in records]
            account = [sum(g>0 for g in gains),sum(g==0 for g in gains),sum(g<0 for g in gains)]
            worst = min(row["worst"] for row in records)
            reals = ("raw","net","gain","guarantee")
            summary = {k:v for k,v in c.items() if k not in reals+("worst",)}
            for field in reals:
                if field in c:
                    summary[field] = q(c[field]/n)
            summary.update(worst=q(worst),macro_gain=q(sum(gains)/len(gains)),accounts=account)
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
