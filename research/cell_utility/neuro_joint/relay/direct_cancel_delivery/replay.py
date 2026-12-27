"""Replay the shared first action and value one charged attempt under selective delivery."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import category,loss
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from ..direct_cancel_gate.decide import first,EXTRAS
from ..direct_cancel_gate.gate import policy,test
from .service import S,MODES,frame,exact,reference,native_action,certificate,worst
from .native import build,Trial

RULES = ("reliable","exact","native")


@lru_cache(maxsize=32768)
def evaluate(prior,base,r,p,s,mode):
    rho = F(s,16)
    reliable,initial = test(prior,base,r,p)
    buy,d = exact(prior,base,r,p,rho,mode)
    wire = frame(prior,base,r,p,s,mode)
    expect = reference(wire)
    native = native_action(prior,base,r,wire)
    acts = (policy(prior,base,r,initial) if reliable else None,
            policy(prior,base,r,d) if buy else None,native)
    records = {}
    for name,act in zip(RULES,acts):
        guaranteed = certificate(prior,base,r,p,rho,mode,act) if act else F(0)
        if name!="reliable" and act:
            check(guaranteed>0,"lost strict margin")
        records[name] = act,guaranteed
    if s==16:
        check(records["reliable"]==records["exact"],"reliable parity")
    if mode==2 and (16-s)*r>=16:
        check(not buy and not native,"missing witness")
    return wire,expect,records


def block(fx,u,k,live,bill,cases):
    base = None
    data = {}
    for price in PRICES:
        case,legs = profile(fx,u,k,live)
        bill["details"] += 1
        if base is None:
            base = case,legs
        check((case,legs)==base,"stable input")
        idx = first(case.base,legs,F(price))
        if idx is None:
            continue
        bill["first"] += 1
        z = category(query(fx.tools,case.keys[idx]))
        rest = legs[:idx]+legs[idx+1:]
        entries = []
        if z!=0 and rest:
            prior = posterior(case.base,rest,z)
            flag = case.base or z==2
            for extra in EXTRAS:
                for s in S:
                    for mode in MODES:
                        p = F(price)+F(extra)
                        wire,expect,records = evaluate(prior,flag,len(rest),p,s,mode)
                        cases.append(((prior,flag,len(rest),p,s,mode),wire,expect))
                        key = (price,extra,s,mode)
                        entries.append((key,prior,wire,expect,records))
        data[price] = idx,z,entries
    return partition(case.keys),data


def native_check(cases):
    sums = Counter()
    with TemporaryDirectory() as d:
        funcs,meta,buildcost = build(Path(d))
        for j,(args,wire,expect) in enumerate(cases):
            t = now()
            fresh = frame(*args)
            sums["encode"] += now()-t
            check(fresh==wire,"input")
            t = now()
            sample = Trial(wire)
            sums["marshal"] += now()-t
            for name in (("hia","c") if j%2 else ("c","hia")):
                sums[name] += sample.invoke(funcs[name],expect)
            sums["buy"] += int(expect[0]==0)
    return meta,dict(buildcost,**sums)


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data,bills,cases = {},{k:Counter() for k in live},[]
    evaluate.cache_clear()
    for k,u in sample(fx,held,reverse):
        tag,full = block(fx,u,k,live["full"],bills["full"],cases)
        found = {"full":full}
        if tag!="mixed":
            other,found[tag] = block(fx,u,k,live[tag],bills[tag],cases)
            check(other==tag,"panel")
        data[k] = tag,found
    meta,costs = native_check(cases)
    h = sha256()
    counts = Counter()
    for k in sorted(data):
        tag,found = data[k]
        for name,plans in sorted(found.items()):
            h.update(encoded([tag,name])+b"\n")
            for p,(idx,z,entries) in sorted(plans.items()):
                h.update(encoded([p,idx,z])+b"\n")
                for key,prior,wire,expect,records in entries:
                    h.update(encoded([key,*map(str,prior),wire.hex(),expect])+b"\n")
                    for rule,(act,bound) in records.items():
                        counts[rule] += int(act is not None)
                        flat = [str(x) for row in act for x in row] if act else None
                        h.update(encoded([rule,str(bound),flat])+b"\n")
    check(counts["native"]==costs["buy"],"decision totals")
    return dict(commitment=h.hexdigest(),calls=bills,binding=meta,cases=len(cases),approved=counts),data,costs


def update(table,plans,answers,case,label):
    statuses = tuple(category(answers[key]) for key in case.keys)
    for p,(idx,z,entries) in plans.items():
        check(statuses[idx]==z,"first reply")
        rest = statuses[:idx]+statuses[idx+1:]
        for key,prior,wire,expect,records in entries:
            price,extra,s,mode = key
            fee = F(price)+F(extra)
            rho = F(s,16)
            row = table[key]
            row["count"] += 1
            row["blocked"] += int(mode==2 and (16-s)*len(rest)>=16)
            for name,(act,bound) in records.items():
                if act is None:
                    continue
                gross = [loss(prior,label)-loss(act[t],label) for t in rest]
                value = worst(gross,rho,mode)-fee
                check(value>=bound,"actual below certificate")
                row[name+"/buy"] += 1
                row[name+"/fee"] += fee
                row[name+"/gain"] += value
                row[name+"/negative"] += int(value<0)
                row[name+"/bound"] += bound
                row[name+"/at_risk"] += int(bound<0)


def finish(table,tasks):
    cols = ["count","blocked"]
    for name in RULES:
        cols.extend(name+"/"+field for field in ("buy","fee","gain","negative","bound","at_risk"))
    rows = {}
    for key,row in sorted(table.items()):
        out = []
        for col in cols:
            t = row[col]
            if col.endswith(("/gain","/bound")):
                t = q(F(t)/tasks)
            elif col.endswith("/fee"):
                t = q(F(t))
            out.append(t)
        rows["+".join(map(str,key))] = out
    return dict(tasks=tasks,columns=cols,rows=rows)


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(Counter))
    tasks,audit = Counter(),Counter()
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,label = inspect(fx,u,k)
        check(not problem,"valid audit")
        tag,found = data[k]
        check(partition(case.keys)==tag,"panel")
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[tag] += 1
        names = [("all","full")]
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
            names += [("matched","full"),("unseen",tag),("unseen"+tag,tag)]
        for group,key in names:
            tasks[group] += 1
            update(groups[group],found[key],answers,case,label)
    return dict(audit=audit,panels={k:finish(v,tasks[k]) for k,v in groups.items()})
