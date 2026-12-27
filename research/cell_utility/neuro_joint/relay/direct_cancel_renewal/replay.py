"""Check the predecessor decision lock, then replay with strict branch eligibility."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.replay import sample
from ..direct_cancel_read.task import query,account_split
from ..direct_cancel_cells.model import category
from ..direct_cancel_value.replay import partition,pack_tables,q
from ..direct_cancel_value.value import PRICES,posterior
from ..direct_cancel_tail.replay import profile
from ..direct_cancel_pair.replay import select as pair_select,score
from ..direct_cancel_pair.outcomes import play
from .optimize import solve,GOAL


def block(fx,u,k,live,bill,pos,old):
    prior,archive = old
    out = {}
    for price,table in archive.items():
        case,legs = profile(fx,u,k,live)
        bill["details"] += 1
        check(prior==posterior(case.base,legs,1),"common prior")
        one,joint = table["one"][0],table["adaptive"][0]
        if len(legs)==1:
            record = dict(one,nested=one["lower"],active=F(0),ambiguous=0,status=-2,steps=0,mixing=F(0))
        else:
            record = solve(prior,case.base,len(legs),F(price),one["policy"],joint["upper"])
        record = dict(record,unconstrained=joint["upper"],joint=joint["lower"])
        def ask(i):
            bill["queries"] += 1
            return category(query(fx.tools,case.keys[i]))
        path,pred = play(prior,len(legs),record,pos,ask)
        out[price] = {"renewal":(record,path,pred)}
    return partition(case.keys),(prior,out)


def summary(allrows):
    counts,prices = Counter(),{price:Counter() for price in PRICES}
    gaps = []
    for prior,plans in allrows:
        counts["n"] += 1
        for price,variants in plans.items():
            v,path,_ = variants["renewal"]
            c = prices[price]
            counts["status_"+str(v["status"])] += 1
            counts["iterations"] += v["steps"]
            counts["repaired"] += int(v["mixing"]>0)
            counts["uncertain_branches"] += v["ambiguous"]
            counts["eligible"] += int(v["active"])
            gap = v["upper"]-v["lower"]
            gaps.append(gap)
            low,high,nested,joint,relaxed = (max(F(0),v[k]) for k in
                                            ("lower","upper","nested","joint","unconstrained"))
            check(low>=nested and high<=relaxed,"incl")
            c["strict"] += int(low>nested+GOAL)
            c["unresolved_improvements"] += int(low<=nested+GOAL<high)
            c["unresolved_buys"] += int(v["lower"]<=0<v["upper"])
            c["buy"] += int(bool(path))
            c["new_buys"] += int(bool(path) and nested==0)
            c["strict_cost"] += int(high+GOAL<joint)
            c["cost_min"] += max(F(0),joint-high)
            c["cost_max"] += relaxed-low
            c["lift"] += low-nested
            c["nested"] += nested
    for c in prices.values():
        for k in ("cost_min","cost_max","lift","nested"):
            c[k] = q(c[k]/counts["n"])
    return dict(counts=counts,prices=prices,max_gap=str(max(gaps)),outside=[str(g) for g in sorted(gaps) if g>GOAL])


def select(fx,reverse,training):
    start = perf_counter_ns()
    lock,previous,costs = pair_select(fx,reverse,training)
    path = Path(__file__).resolve().parent.parent/"direct_cancel_pair"/"selection.json"
    check(lock==json.loads(path.read_bytes())["choice"],"predecessor")
    anchor = perf_counter_ns()-start
    start = perf_counter_ns()
    _,held = account_split(fx.accounts)
    live = {name:pack_tables(v["counts"])[0]["date"] for name,v in training["tables"].items()}
    data = {}
    bills = {k:Counter() for k in live}
    positions = {k:j for j,(k,u) in enumerate(sample(fx,held,False))}
    solve.cache_clear()
    for k,u in sample(fx,held,reverse):
        tag,archive = previous[k]
        found = {}
        for name,old in archive.items():
            check_tag,found[name] = block(fx,u,k,live[name],bills[name],positions[k],old)
            check(check_tag==tag,"panel")
        data[k] = tag,found
    h = sha256()
    for k in sorted(data):
        tag,found = data[k]
        for name,(prior,plans) in sorted(found.items()):
            h.update(encoded([tag,name,*map(str,prior)])+b"\n")
            for price,table in sorted(plans.items()):
                v,path,pred = table["renewal"]
                probs,forecast = v["policy"]
                h.update(encoded([price,*[str(v[key]) for key in
                             ("lower","upper","nested","unconstrained","mixing","status","steps")],
                             *map(str,v["weights"]),*map(str,probs),*[str(x) for row in forecast for x in row],
                             path,*map(str,pred)])+b"\n")
    reports = {name:summary(found[name] for tag,found in data.values() if name in found) for name in live}
    obj = dict(commitment=h.hexdigest(),prior=lock["commitment"],prior_calls=lock["calls"],calls=bills,bounds=reports)
    return obj,data,dict(prior_replay_ns=anchor,renewal_ns=perf_counter_ns()-start)
