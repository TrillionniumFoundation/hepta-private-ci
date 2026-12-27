"""Re-run the frozen two-read selection before any prefix replacement."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from ..direct_cancel_pair.replay import select as pair_select
from .refuse import assemble,RULES
from .path import draw,paths,conditional


def block(fx,u,k,live,bill,position,old):
    prior,archive = old
    data = {}
    for price in PRICES:
        frozen = archive[price]
        one,full = frozen["one"][0],frozen["adaptive"][0]
        for name in RULES:
            case,legs = profile(fx,u,k,live)
            bill["details"] += 1
            check(prior==posterior(case.base,legs,1),"prior")
            if name=="one":
                alternatives,net,grid = assemble(prior,case.base,len(legs),F(price),
                                                one["policy"],full["policy"],full["upper"])
                check(one["lower"]==alternatives["one"][1] and
                      full["lower"]==alternatives["joint"][1],"commitments")
                outcomes = {}
            def ask(i):
                bill["queries"] += 1
                return category(query(fx.tools,case.keys[i]))
            outside = one["policy"][1][:2]
            path,pred,blocked = draw(prior,alternatives[name],outside,len(legs),position,ask)
            if name in ("one","joint"):
                anchor = frozen["one" if name=="one" else "adaptive"]
                check((path,pred)==anchor[1:] and not blocked,"first-call parity")
            outcomes[name] = path,pred,blocked
        data[price] = alternatives,net,grid,outcomes,full["upper"]
    return partition(case.keys),(prior,data)


def select(fx,reverse,training):
    start = perf_counter_ns()
    lock,prior_plans,costs = pair_select(fx,reverse,training)
    path = Path(__file__).resolve().parent.parent/"direct_cancel_pair"/"selection.json"
    check(lock==json.loads(path.read_bytes())["choice"],"pair commitment")
    anchor = perf_counter_ns()-start
    start = perf_counter_ns()
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    assemble.cache_clear()
    for k,u in sample(fx,held,reverse):
        tag,old = prior_plans[k]
        found = {}
        for label,plan in old.items():
            other,found[label] = block(fx,u,k,live[label],bills[label],positions[k],plan)
            check(other==tag,"panel")
        data[k] = tag,found
    h = sha256()
    offers = Counter()
    for k in sorted(data):
        tag,found = data[k]
        for name,(prior,saved) in sorted(found.items()):
            h.update(encoded([tag,name,*map(str,prior)])+b"\n")
            for price,(alts,net,grid,outcomes,upper) in sorted(saved.items()):
                h.update(encoded([price,str(upper),*[str(x) for _,x in sorted(net.items())]])+b"\n")
                for rule,(buy,low,policy,reject) in sorted(alts.items()):
                    offers[rule] += int(buy)
                    path,pred,refused = outcomes[rule]
                    h.update(encoded([rule,buy,str(low),*map(str,policy[0]),reject,path,refused,
                                     *[str(x) for row in policy[1] for x in row],*map(str,pred)])+b"\n")
    info = dict(commitment=h.hexdigest(),prior=lock["commitment"],prior_calls=lock["calls"],calls=bills,buy=offers)
    return info,data,dict(prior_replay_ns=anchor,alternatives_ns=perf_counter_ns()-start)


def update(rows,record,label,case,answers):
    prior,saved = record
    old = loss(prior,label)
    statuses = tuple(category(answers[key]) for key in case.keys)
    for price,(alts,net,grid,outcomes,upper) in saved.items():
        stats,metrics = rows[price]
        p = F(price)
        stats["tasks"] += 1
        stats["adaptive_upper"] += max(F(0),upper)
        stats["unsafe_after_refusal"] += int(alts["refuse"][0] and alts["refuse"][1]<0)
        stats["new_buys"] += int(alts["rebid"][0] and not alts["nested"][0])
        stats["actual_refusal"] += int(outcomes["refuse"][2])
        stats["strict_rebid_gap"] += int(alts["joint"][0] and alts["joint"][1]>max(F(0),alts["rebid"][1])+F(1,10**6))
        outside = alts["one"][2][1][:2]
        regret = F(0)
        for z,j,mass,value in conditional(alts["joint"],net,grid,statuses):
            key = "N" if z==1 else "C"
            stats[key+"/offers"] += 1
            stats[key+("/negative" if j<0 else "/tie" if j==0 else "/strict")] += 1
            stats["offered_mass"] += mass
            stats["harm_mass"] += mass*int(value<0)
            if j<=0:
                stats["rejected_mass"] += mass
                stats["rejected_beneficial_mass"] += mass*int(value>0)
                regret += mass*value
        values = {}
        for rule,(buy,low,policy,reject) in alts.items():
            trace,pred,blocked = outcomes[rule]
            check(all(statuses[i]==z for i,z in trace),"simulator")
            all_paths = list(paths(prior,alts[rule],outside,statuses))
            check((len(trace),pred,blocked) in [(n,v,b) for w,n,v,b in all_paths],"sample")
            check(sum(w for w,n,v,b in all_paths)==1,"mass")
            scores = [(w,old-loss(v,label)-n*p) for w,n,v,b in all_paths]
            actual = old-loss(pred,label)-len(trace)*p
            vals = sum(w*v for w,v in scores)
            values[rule] = vals
            floor = low if buy else F(0)
            check(vals>=floor and (rule=="refuse" or floor>=0),"floor")
            c = metrics[rule]
            c["calls"] += sum(w*n for w,n,v,b in all_paths)
            c["actual"] += len(trace)
            c["buy"] += int(buy)
            c["hits"] += int(classify(pred)==label)
            c["floor"] += floor
            c["expected"] += vals
            c["sample"] += actual
            c["possible"] += int(min(t for w,t in scores)<0)
            c["losses"] += int(actual<0)
            c["expected_losses"] += int(vals<0)
        check(values["joint"]-values["refuse"]==regret,"refusal delta")
        check(values["rebid"]>=values["nested"]>=values["one"],"nested gains")


def finish(rows):
    out = {}
    for price,(stats,metrics) in rows.items():
        n = stats["tasks"]
        summary = {k:q(t/n) if k=="adaptive_upper" else q(t) if isinstance(t,F) else t
                   for k,t in stats.items()}
        summary["policies"] = {name:{k:q(v/n) if isinstance(v,F) and k!="calls" else q(v)
                                      if k=="calls" else v for k,v in c.items()} for name,c in metrics.items()}
        out[price] = summary
    return out

def score(fx,reverse,numbers,data):
    groups = defaultdict(lambda:defaultdict(lambda:(Counter(),defaultdict(Counter))))
    _,held = account_split(fx.accounts)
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
