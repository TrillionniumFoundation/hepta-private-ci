"""Fit all assignments and corrections first, then freeze forecasts and replay audit."""
from collections import Counter,defaultdict
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,digest
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import key,category,loss
from ..direct_cancel_graph.edges import PERIODS,summarize
from ..direct_cancel_graph.replay import allowed,PANELS
from ..direct_cancel_scale.counts import owner
from ..direct_cancel_scale.replay import GROUPS,PRICE
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_bitmap.replay import select
from .observer import CELLS,SEEDS,NAMES,LIMIT,exchange,value


def assignment(u,n,seed):
    return owner(u,n) if not seed else digest(f"cancel-occurrence-v1/{seed}/"+u)[0]%n


def flatten(table):
    return [v for period in PERIODS for v in table[period]]


def errors(target,raw,result):
    diff = [v-t for v,t in zip(raw,target,strict=True)]
    final = [v-t for v,t in zip(flatten(result),target,strict=True)]
    return [sum(map(abs,diff)),sum(map(abs,final)),sum(diff),sum(final),
            sum(x<0 for x in raw),sum(x>LIMIT for x in raw)]


def learn(n,name,unique,accounts,keys,anchor):
    records = {p:v for p,v in unique.items() if allowed(p,name)}
    table = summarize(records)
    check(len(records)==anchor["unique"],"pooled")
    target = flatten(table)
    models = {"central":table}
    reports = {"central":[None,0,0,0,0,0,0,0]}
    profiles = {}
    for seed in SEEDS:
        cells = {u:assignment(u,n,seed) for u in accounts}
        work = {mode:[[0]*9 for i in range(n)] for mode in NAMES}
        distribution = Counter()
        for x,status in records.items():
            j = PERIODS.index(key(x[1],"period"))*3+category(status)
            votes = Counter(cells[u] for u in keys[x])
            for c,v in votes.items():
                distribution[v] += 1
                for mode in NAMES:
                    work[mode][c][j] += value(n,v,mode)
        profiles[seed] = [distribution[k] for k in range(1,max(distribution)+1)]
        for k,mode in enumerate(NAMES):
            phase = (((CELLS.index(n)*3+PANELS.index(name))*16+seed)*len(NAMES)+k)*64
            result,raw,cost,size = exchange(work[mode],mode,phase)
            arm = f"{seed}/{mode}"
            models[arm] = result
            reports[arm] = [cost,*errors(target,raw,result),size]
            if mode=="dense":
                check(sum(raw)==sum(distribution.values()),"local")
                if seed==0:
                    check(sum(raw)==anchor["counted"] and cost==anchor["wire"]["dense"],"baseline")
    return models,reports,profiles,{f for f,d in records}


def fit(fx,reverse,previous):
    accounts,_ = account_split(fx.accounts)
    keys,unique = defaultdict(set),{}
    records = sample(fx,accounts,reverse)
    total = 0
    for k,u in records:
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"pilot")
        for x,v in values.items():
            check(unique.setdefault(x,v)==v,"consistent")
            keys[x].add(u)
        total += len(values)
    check(total==LIMIT and len(records)==1312 and len(accounts)==333,"budget")
    count = Counter(map(len,keys.values()))
    meta = dict(details=len(records),status=total,observers=[count[k] for k in range(1,max(count)+1)])
    h = sha256()
    reports,models,known,profiles = {},{},{},{}
    for n in CELLS:
        anchor = previous["cases"][f"0/333/{n}"]
        for name in PANELS:
            tables,rows,observed,numbers = learn(n,name,unique,accounts,keys,anchor[name])
            h.update(encoded([n,name,tables]))
            models[n,name] = tables
            reports[f"{n}/{name}"] = rows
            profiles[f"{n}/{name}"] = observed
            check(known.setdefault(name,numbers)==numbers,"held exclusions")
    return dict(commitment=h.hexdigest(),reports=reports,profiles=profiles,meta=meta),models,known


def score(fx,reverse,known,training,observations):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,problem,values,y = inspect(fx,u,k)
        check(not problem,"audit")
        side = partition(case.keys)
        if side!="mixed":
            check(not known[side]&{f for f,d in values},"test numbers")
        audit[side] += 1
        audit["status"] += len(values)
        labels[k] = y
    totals = {(n,p):Counter() for n in CELLS for p in PANELS}
    memo = {}
    for (k,name,n),output in observations.items():
        y = labels[k]
        for arm,p in output.items():
            if (p,y) not in memo:
                memo[p,y] = loss(p,y)
            totals[n,name][arm] += memo[p,y]
    scores = {}
    for n in CELLS:
        for group,names in GROUPS.items():
            full = Counter()
            reports = []
            for name in names:
                full.update(totals[n,name])
                reports.append(training["reports"][f"{n}/{name}"])
            out = {"central":[q(full["central"]),None,None,None,0]}
            for seed in SEEDS:
                base = f"{seed}/dense"
                for mode in NAMES:
                    arm = f"{seed}/{mode}"
                    gain = full[base]-full[arm]
                    wire = sum(r[arm][0] for r in reports)
                    extra = wire-sum(r[base][0] for r in reports)
                    out[arm] = [q(full[arm]),q(gain),wire,q(gain-extra*PRICE),sum(r[arm][2] for r in reports)]
            scores[f"{n}/{group}"] = out
    return dict(audit=audit,scores=scores)
