from fractions import Fraction as F
from itertools import permutations
from prefix import root
from ..direct_poll_floor.compact import encode,deployment
from ..direct_poll_tree.optimize import build
from ..direct_poll_probe.logs import observe,prepare,SLOT,summarize,placement,feed
from ..direct_poll_cover.audit import PRICE,RISKS,sample_bound
from ..direct_repeated.study import check


def provisional(worlds,bill,reverse):
    keys = sorted(worlds,reverse=reverse)
    start,nodes,_ = build([(int(i==0),worlds[i,j][1]) for i,j in keys])
    buckets = {node:{} for node in nodes}
    for i,j in keys:
        state = start
        mismatch,tape = worlds[i,j]
        for op,choices,reply in tape:
            b,r = choices[0][1:3]
            check(all(c[1:3]==(b,r) for c in choices),"shared bill")
            branch = buckets[state].setdefault((b,r) if bill else (),[False,0])
            branch[0] |= i==0
            if mismatch:
                branch[1] |= 1<<j
            if reply is not None:
                state = state.children[reply]
    unsafe = {}
    for node,items in buckets.items():
        mask = 0
        for shared,bits in items.values():
            if shared:
                mask |= bits
        unsafe[node] = mask
    return start,nodes,unsafe


def optimum(tree,demand):
    start,nodes,unsafe = tree
    val = {}
    for node in reversed(nodes):
        best = node.decision = None
        if not demand&unsafe[node]:
            spend = node.bill+node.weight
            for k,(gain,m) in enumerate(node.outcomes):
                objective = node.weight*gain-PRICE*spend,-spend
                if best is None or objective>best:
                    best,node.decision = objective,k
        if node.children and all(val[c] is not None for c in node.children.values()):
            objective = tuple(map(sum,zip(*(val[c] for c in node.children.values()),strict=True)))
            if best is None or objective>best:
                best,node.decision = objective,-1
        val[node] = best
    if val[start] is None:
        return None
    return val[start],encode(start)


def score(worlds,solution,bill,threshold,local):
    objective,table = solution
    obs = {}
    calls = []
    for key,(mismatch,tape) in worlds.items():
        history,b,r,g = observe(tape,table=table)
        calls.append((key,b,r,g))
        obs[key] = (history,b,r) if bill else (history,)
    shared = {v for (i,j),v in obs.items() if i==0}
    detected = 0
    power = [0]*5
    net,wire,rounds = [0]*5,[0]*5,[0]*5
    for (i,j),b,r,g in calls:
        if obs[i,j] not in shared:
            check(worlds[i,j][0],"detect only mismatch")
            detected |= 1<<j
            power[i] += 1
        net[i] += g-PRICE*(b+r)
        wire[i] += b
        rounds[i] += r
    check(objective==(net[0],-wire[0]-rounds[0]),"encoded payoff")
    for (i,j),(mismatch,trace) in worlds.items():
        if mismatch:
            check((obs[i,j] not in shared)==bool(detected&(1<<j)),"distinct mismatch")
    rate = min(power[1:])
    gain = [F(v,5)-local for v in net]
    fee = PRICE*F(wire[0]+rounds[0],5)
    B = 1-(1-threshold)*F(rate,5)
    approvals = []
    for risk in RISKS:
        n = sample_bound(B,risk)
        approvals.append(None if n is None else dict(n=n,spent=fee*n,net=gain[0]*n))
    return dict(gain=gain,cost=fee,bytes=F(wire[0],5),rounds=F(rounds[0],5),detected=detected,
                power=power[1:],minimum=rate,worst=min(gain),approval=approvals,
                table=deployment([(F(1),gain,table)]))


def frontier(worlds,bill,threshold,local,reverse=False):
    tree = provisional(worlds,bill,reverse)
    options = []
    indices = []
    for demand in range(32):
        solution = optimum(tree,demand)
        if solution is None:
            indices.append(None)
            continue
        row = score(worlds,solution,bill,threshold,local)
        check(demand&row["detected"]==demand,"coverage")
        if row not in options:
            options.append(row)
        indices.append(options.index(row))
    best = []
    for required in range(3):
        candidates = [k for k,v in enumerate(options) if v["minimum"]>=required]
        best.append(max(candidates,key=lambda k:(options[k]["gain"][0],-options[k]["cost"]),default=None))
    return dict(options=options,lookup=indices,best=best,nodes=len(tree[1]))


def study(groups,rates,previous,cover,reverse):
    a,b = [prepare(g,rates) for g in groups]
    symbols = tuple(summarize(t,len(a["times"]))[0][SLOT][1] for _,t in a["grid"])
    patterns = [symbols,*sorted(set(permutations(symbols))-{symbols})]
    target = [int(k>SLOT) for k in placement(a["times"],b["times"],0)]
    check(len(patterns)==5 and len(symbols)==5,"rare symbol")
    worlds = {(i,j):(symbol!=symbols[j],feed((bytes([symbol]),),t,target))
              for i,pattern in enumerate(patterns)
              for j,(symbol,(w,t)) in enumerate(zip(pattern,b["grid"],strict=True))}
    prior = previous["records"]
    fixed = max((F(v["net"][0]),k) for k,v in prior.items() if k.startswith("fixed/"))
    old = F(prior["policy/0"]["net"][0])
    out = dict(base=F(previous["base"]),old=old,fixed=fixed)
    for key in ("log","bill"):
        arm = out[key] = frontier(worlds,key=="bill",F(previous["threshold"]),out["base"],reverse)
        levels = [arm["options"][k] for k in arm["best"]]
        cheap = cover[key]["details"]["classes"][0]
        check(levels[0]["gain"][0]==old,"same optimal upper")
        check(levels[2]["gain"][0]>=F(cheap["net"]) and levels[2]["cost"]>=F(cheap["gross"]),
              "minimum charge versus maximum payoff")
        for name,prior_rate,prior_gain in cover[key]["matches"]:
            check(levels[2]["gain"][0]>=F(prior_gain),"known resolving controls")
    return out
