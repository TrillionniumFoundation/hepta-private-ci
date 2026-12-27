from collections import Counter
from fractions import Fraction as F
from itertools import product,permutations
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_tree.optimize import build,solve
from ..direct_poll_unit.hull import optimum
from ..direct_poll_edge.series import prepare,hull
from ..direct_poll_edge.bridge import summarize,placement,feed,DELAYS
from ..direct_poll_shift.transfer import SLOT


PRICE = 5
PROBES = (F(0),F(1,7),F(1,2),F(6,7),F(1))


def cross(left,right):
    a,b = left
    c,d = right
    return F(a-c,(d-c)-(b-a))


def at(chain,p):
    return max(a+p*(b-a) for a,b in chain)


def trim(lines):
    # One line per slope. Keep only exposed positive-width pieces on [0,1].
    best = {}
    for a,b in lines:
        m = b-a
        if m not in best or a>best[m][0]:
            best[m] = (a,b)
    chain = []
    for m in sorted(best):
        nxt = best[m]
        while len(chain)>1 and cross(chain[-2],chain[-1])>=cross(chain[-1],nxt):
            chain.pop()
        chain.append(nxt)
    while len(chain)>1 and cross(chain[0],chain[1])<=0:
        chain.pop(0)
    while len(chain)>1 and cross(chain[-2],chain[-1])>=1:
        chain.pop()
    return chain


def combined(components):
    lines = [(0,0)]
    for group in components:
        lines = trim((a+c,b+d) for (a,b),(c,d) in product(lines,group))
    return lines


def optimize(cases):
    # Each case has endpoint weights (independent, coupled) and one receiver tape.
    start,nodes,branches = build([(u,tape) for u,v,tape in cases])
    stop = {node:[[0,0] for _ in node.outcomes] for node in nodes}
    for u,v,tape in cases:
        node = start
        for op,options,obs in tape:
            for k,(g,b,r,j) in enumerate(options):
                reward = g-PRICE*(b+r)
                stop[node][k][0] += u*reward
                stop[node][k][1] += v*reward
            if obs is not None:
                node = node.children[obs]
    value = {}
    for node in reversed(nodes):
        candidates = stop.pop(node)
        if node.children:
            candidates += combined(value.pop(n) for n in node.children.values())
        value[node] = trim(candidates)
    chain = value[start]
    for p in PROBES:
        s = p.numerator
        t = p.denominator
        checks = [((t-s)*u+s*v,tape) for u,v,tape in cases if (t-s)*u+s*v]
        origin,graph,_ = build(checks)
        check(solve(origin,graph,PRICE,None)==t*at(chain,p),"independent price DP")
    return chain


def first_positive(chain,expense):
    if at(chain,F(0))>expense:
        return "already"
    if at(chain,F(1))<=expense:
        return None
    bound = min(F(expense-a,b-a) for a,b in chain if b>expense)
    check(0<=bound<1 and at(chain,bound)==expense,"threshold")
    return bound


def describe(chain,base,units,source):
    lines = [(F(a-base,units),F(b-base,units)) for a,b in chain]
    check(at(lines,F(0))==0,"independence lower")
    knots = [F(0),*(cross(a,b) for a,b in zip(lines,lines[1:])),F(1)]
    endpoints = [(q,at(lines,q)) for q in knots]
    fees = {}
    for active in (True,False):
        for wire in (1,7):
            cost = PRICE*wire-(0 if active else source)
            fees[("live" if active else "start")+str(wire)] = dict(
                worst=-cost,best=at(lines,F(1))-cost,threshold=first_positive(lines,cost))
    return dict(lines=lines,vertices=endpoints,fees=fees)


def sweep(returns,target,tapes,source,reverse=False):
    n = len(tapes)
    all_orders = list(permutations(range(n)))
    check(len(returns)==n and n>=2,"marginals")
    seen = {}
    single = hull([(1,t) for t in tapes])[0]
    local = n*optimum(single,PRICE)
    groups = sorted(set(returns))
    augmented = {(k,j):feed((bytes([k]),),tape,target) for k in groups for j,tape in enumerate(tapes)}
    # Each vector maps destination orders to observed bytes. Group permutations
    # with identical vectors because every other source detail is hidden.
    sequence = {}
    for perm in (all_orders[::-1] if reverse else all_orders):
        symbols = tuple(returns[i] for i in perm)
        if symbols not in seen:
            count = Counter(returns)
            cases = [(count[k],n*int(symbols[j]==k),t) for (k,j),t in augmented.items()]
            seen[symbols] = optimize(cases)
        sequence[perm] = seen[symbols]
    ratio = {perm:F(at(lines,F(1))-local,n*n) for perm,lines in sequence.items()}
    best = min(all_orders,key=lambda p:(-ratio[p],p))
    shared = all_orders[0]
    envelope = trim(z for chain in seen.values() for z in chain)
    check(min(ratio.values())>=0 and max(ratio.values())==F(at(envelope,F(1))-local,n*n),"bounds")
    data = {name:describe(lines,local,n*n,source) for name,lines in
            (("shared",sequence[shared]),("best_direction",sequence[best]),("all",envelope))}
    return dict(permutations=len(all_orders),distinct=len(seen),frequency=dict(Counter(returns)),
                first_receiver=target.index(1)+1 if 1 in target else None,
                maximizing=best,vertex_min=min(ratio.values()),vertex_max=ratio[best],
                vertex_mean=sum(ratio.values())/len(ratio),strict_live=sum(v>PRICE for v in ratio.values()),
                strict_cold=sum(v>7*PRICE for v in ratio.values()),
                histogram=dict(Counter(ratio.values())),tables=root([sequence[q] for q in all_orders]),
                source_change=source,local=F(local,n*n),**data)


def panel(pair,rates,before,reverse):
    a,b = [prepare(group,rates) for group in pair]
    check([root(sorted(group)) for group in pair]==before["keys"],"paired keys")
    records = [summarize(tape,len(a["times"])) for w,tape in a["grid"]]
    returns = [x[SLOT][1] for x,last in records]
    source = F(sum(g-PRICE*(b+r) for x,(g,b,r,j) in records),len(records))
    grid = before["grid"]
    check(source==F(grid["source_gain"])-PRICE*F(grid["source_cost"]),"source bill")
    tapes = [tape for w,tape in b["grid"]]
    tables = {}
    for delay in (DELAYS[::-1] if reverse else DELAYS):
        target = [int(pos>SLOT) for pos in placement(a["times"],b["times"],delay)]
        row = tables[delay] = sweep(returns,target,tapes,source,reverse)
        previous = grid["delays"][str(delay)]
        check(row["first_receiver"]==previous["first_receiver"],"delivery")
        for label,item in row["shared"]["fees"].items():
            check(item["best"]==F(previous["return"]["fee"][label]["values"][-1]),"shared gain")
    return tables
