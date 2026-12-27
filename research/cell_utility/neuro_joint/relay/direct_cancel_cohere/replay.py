"""Synchronous proof-of-concept directory. No reads of live status before scoring."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from time import perf_counter_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import classify,loss
from ..direct_cancel_graph.edges import CELLS,predict
from ..direct_cancel_graph.replay import PANELS,compare
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_online.replay import write_number
from ..direct_cancel_memory.memory import TOPOLOGY
from ..direct_cancel_memory.replay import fit,schedule
from .frame import upload,download
from .project import correct


METHODS = ("greedy","sequential")
ORDERS = ("batch","fixed","reverse")


def batches(inputs,order):
    if order=="batch":
        return [list(range(len(inputs)))]
    counts = Counter()
    bins = defaultdict(list)
    indices = range(len(inputs)) if order=="fixed" else reversed(range(len(inputs)))
    for i in indices:
        cell = inputs[i][0]
        bins[counts[cell]].append(i)
        counts[cell] += 1
    return [sorted(row) for row in bins.values()]


def candidates(inputs,order):
    counts = Counter()
    edges = []
    for batch in batches(inputs,order):
        counts["rounds"] += 1
        for i,j in combinations(batch,2):
            a,k,left = inputs[i]
            b,w,right = inputs[j]
            if a==b:
                continue
            counts["compared"] += 1
            if set(left.keys)&set(right.keys):
                edges.append((i,j))
                counts["matches"] += 1
    counts["involved"] = len({i for edge in edges for i in edge})
    return sorted(edges),counts


def route(inputs,edges,prior,bill,t):
    def step(i,j,current):
        return correct(inputs[i][2],inputs[j][2],current[i],current[j])
    base = {edge:step(*edge,prior) for edge in edges}
    count = sum(g>0 for u,v,g in base.values())
    if t=="dense":
        check(count==0,"common prior")
    results = {}
    for method in METHODS:
        greedy = method=="greedy"
        order = sorted(edges,key=lambda e:(-base[e][2],e)) if greedy else edges
        now = list(prior)
        used = Counter()
        floor = F(0)
        for i,j in order:
            if greedy and (used[i] or used[j]):
                continue
            a,b,g = base[i,j] if greedy else step(i,j,now)
            if g:
                now[i],now[j] = a,b
                used[i] += 1
                used[j] += 1
                floor += g
        stats = dict(bill,positive=count,applied=sum(used.values())//2,
                     involved_updates=len(used),repeated=sum(n>1 for n in used.values()),
                     changed=sum(a!=b for a,b in zip(now,prior,strict=True)),
                     down=sum(download(i,a,b) for i,(a,b) in enumerate(zip(prior,now,strict=True))),
                     floor=q(floor))
        stats["wire"] = stats["up"]+stats["down"]
        results[method] = stats,floor,now
    return results


def select(fx,reverse,tables):
    start = perf_counter_ns()
    streams,cost = schedule(fx,reverse)
    prep = perf_counter_ns()-start
    start = perf_counter_ns()
    h = sha256()
    traces,bills = {},{}
    for name in PANELS:
        items = [(c,k,case) for c in CELLS for w,k,u,case in streams.get((name,c),[])]
        if not items:
            continue
        inputs = [(c,k) for c,k,case in items]
        for order in ORDERS:
            edges,counts = candidates(items,order)
            for t in TOPOLOGY:
                prior = [predict(case,tables[name][c][1][t]) for c,k,case in items]
                size = sum(upload(i,case,prior[i]) for i,(_,_,case) in enumerate(items))
                bill = dict(counts,tasks=len(items),up=size)
                outputs = route(items,edges,prior,bill,t)
                for method,(stats,floor,now) in outputs.items():
                    tag = "/".join((name,order,t,method))
                    h.update(encoded([tag,stats]))
                    write_number(h,floor)
                    for a,b in zip(prior,now,strict=True):
                        for x in a+b:
                            write_number(h,x)
                    bills[tag] = stats
                    traces[tag] = inputs,prior,now,floor
    return dict(setup=cost,bills=bills,commitment=h.hexdigest()),traces,dict(prep_ns=prep,route_ns=perf_counter_ns()-start)


def summarize(labels,items,wire):
    inputs,before,after,floor = items
    deltas = []
    cells,sizes = Counter(),Counter()
    costs = Counter()
    for (c,k),a,b in zip(inputs,before,after,strict=True):
        y = labels[k]
        previous,current = loss(a,y),loss(b,y)
        diff = current-previous
        cells[c] += diff
        sizes[c] += 1
        deltas.append(diff)
        costs["old"] += previous
        costs["new"] += current
        for name,p in (("before",a),("after",b)):
            decision = classify(p)
            costs[name+"_hit"] += int(decision==y)
            costs[name+"_false"] += int(decision=="confirm" and y!="confirm")
    gain = costs.pop("old")-costs["new"]
    check(gain>=floor,"certificate")
    total = costs.pop("new")
    return dict(costs,prior=q((total+gain)/len(inputs)),loss=q(total/len(inputs)),
               gain=q(gain),floor=q(floor),certified_fee=q(floor/wire),realized_fee=q(gain/wire),
               tasks=compare(deltas),receivers=compare(cells.values()),
               worst=q(max(cells[c]/sizes[c] for c in cells)))


def score(fx,reverse,numbers,traces,bills):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        kind = partition(case.keys)
        if kind!="mixed":
            check(not numbers[kind]&{x for x,day in values},"excluded numbers")
        labels[k] = y
        audit["details"] += 1
        audit["status"] += len(values)
        audit[kind] += 1
    results = {tag:summarize(labels,items,bills[tag]["wire"]) for tag,items in traces.items()}
    return dict(audit=audit,panels=results)
