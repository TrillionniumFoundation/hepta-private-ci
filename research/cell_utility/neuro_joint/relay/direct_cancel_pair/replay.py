"""Freeze paths first, integrate over all private draws during independent audit."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns,process_time_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from ..direct_cancel_dual.solve import solve as one
from .solve import GOAL,solve
from .outcomes import ARMS,play,proposals,integrate


def block(fx,u,k,live,bill,position,costs):
    plans = {}
    base = None
    for price in PRICES:
        for name in ARMS:
            case,legs = profile(fx,u,k,live)
            bill["details"] += 1
            if base is None:
                base = case,legs
            check((case,legs)==base,"unchanged inputs")
            if name=="one":
                start,cpu = perf_counter_ns(),process_time_ns()
                prior = posterior(case.base,legs,1)
                table = proposals(prior,case.base,len(legs),F(price))
                costs.update(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu)
                plans[price] = {}
            def ask(i):
                bill["queries"] += 1
                return category(query(fx.tools,case.keys[i]))
            path,answer = play(prior,len(legs),table[name],position,ask)
            plans[price][name] = table[name],path,answer
    return partition(case.keys),(prior,plans)


def summarize(rows):
    items = Counter()
    gaps = []
    rates = Counter()
    stats = Counter()
    for prior,plans in rows:
        items["n"] += 1
        for price,table in plans.items():
            for name,(v,path,answer) in table.items():
                gap = v["upper"]-v["lower"]
                gaps.append(gap)
                rates[name+"/unresolved"] += int(v["lower"]<=0<v["upper"])
                rates[name+"/wide"] += int(gap>GOAL)
                rates[name+"/buy"] += int(bool(path))
                for status,steps in v["attempts"]:
                    stats[name+"/"+str(status)] += 1
                    items["steps"] += steps
            a,b,c = (table[k][0] for k in ARMS)
            oldlow = max(F(0),a["lower"],b["lower"])
            oldhigh = max(F(0),a["upper"],b["upper"])
            lower,upper = max(F(0),c["lower"]),max(F(0),c["upper"])
            check(lower>=oldlow and upper>=oldlow,"included arms")
            rates[price+"/strict"] += int(lower>oldhigh+GOAL)
            rates[price+"/new"] += int(lower>0 and oldhigh==0)
            rates[price+"/ambiguous"] += int(lower<=oldhigh+GOAL and upper>oldlow+GOAL)
    return dict(items=items,rates=rates,status=stats,max_gap=str(max(gaps)),
                outside=[str(t) for t in sorted(gaps) if t>GOAL])


def select(fx,reverse,training):
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    costs = Counter()
    solve.cache_clear()
    one.cache_clear()
    for k,u in sample(fx,held,reverse):
        tag,full = block(fx,u,k,live["full"],bills["full"],positions[k],costs)
        found = {"full":full}
        if tag!="mixed":
            other,found[tag] = block(fx,u,k,live[tag],bills[tag],positions[k],costs)
            check(other==tag,"panel")
        data[k] = tag,found
    costs.update(pair_hits=solve.cache_info().hits,pair_misses=solve.cache_info().misses)
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for name,(prior,plans) in sorted(found.items()):
            h.update(encoded([tag,name,*map(str,prior)])+b"\n")
            for price,table in sorted(plans.items()):
                for arm,(v,path,pred) in sorted(table.items()):
                    rate,forecasts = v["policy"]
                    h.update(encoded([price,arm,str(v["lower"]),str(v["upper"]),v["attempts"],
                                      *map(str,v["weights"]),*map(str,rate),
                                      *[str(t) for row in forecasts for t in row],
                                      path,*map(str,pred)])+b"\n")
    bounds = {name:summarize(found[name] for tag,found in data.values() if name in found) for name in live}
    return dict(commitment=h.hexdigest(),calls=bills,bounds=bounds),data,dict(costs)


def update(rows,record,label,case,answers):
    prior,plans = record
    old = loss(prior,label)
    statuses = tuple(category(answers[key]) for key in case.keys)
    for price,table in plans.items():
        for arm,(v,path,pred) in table.items():
            p = F(price)
            c = rows[price][arm]
            choices = list(integrate(prior,v,statuses))
            check(sum(w for w,n,q in choices)==1,"random masses")
            check((len(path),pred) in [(n,q) for w,n,q in choices],"sample")
            check(all(statuses[i]==z for i,z in path),"outcomes")
            vals = [(w,n,old-loss(q,label)-p*n,q) for w,n,q in choices]
            value = sum(w*gain for w,n,gain,q in vals)
            floor = max(F(0),v["lower"])
            check(value>=floor,"guarantee")
            sample = old-loss(pred,label)-len(path)*p
            reserved = int(bool(path))*(1+int(any(v["policy"][0])))
            check(len(path)<=reserved,"budget")
            c["tasks"] += 1
            c["buy"] += int(bool(path))
            c["reserved"] += reserved
            c["early_D"] += int(reserved==2 and path[0][1]==0)
            c["actual"] += len(path)
            c["uses_random_stop"] += int(bool(path) and any(0<t<1 for t in v["policy"][0]))
            c["calls"] += sum(w*n for w,n,g,q in vals)
            c["fee"] += p*sum(w*n for w,n,g,q in vals)
            c["hits"] += int(classify(pred)==label)
            c["mean_hits"] += sum(w*int(classify(q)==label) for w,n,g,q in vals)
            c["possible"] += int(min(g for w,n,g,q in vals)<0)
            c["losses"] += int(sample<0)
            c["negative_mass"] += sum((w for w,n,g,q in vals if g<0),F(0))
            c["floor"] += floor
            c["ceiling"] += max(F(0),v["upper"])
            c["sample"] += sample
            c["expected"] += value


def finish(rows):
    results = {}
    for price,table in rows.items():
        out = {}
        for name,c in table.items():
            n = c["tasks"]
            out[name] = {k:q(t/n) if type(t) is F and k not in ("calls","fee") else q(t) if type(t) is F else t
                         for k,t in c.items()}
        results[price] = out
    return results


def score(fx,reverse,numbers,data):
    _,held = account_split(fx.accounts)
    groups = defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    audit = Counter()
    for k,u in sample(fx,held,reverse):
        why,case,problem,answers,label = inspect(fx,u,k)
        check(not problem,"valid audit")
        tag,found = data[k]
        check(partition(case.keys)==tag,"panel")
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[tag] += 1
        update(groups["all"],found["full"],label,case,answers)
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
            update(groups["matched"],found["full"],label,case,answers)
            update(groups["unseen"],found[tag],label,case,answers)
            update(groups["unseen"+tag],found[tag],label,case,answers)
    return dict(audit=audit,panels={k:finish(v) for k,v in groups.items()})
