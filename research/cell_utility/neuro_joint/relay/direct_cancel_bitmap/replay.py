"""Estimate count tables on training keys only. Audit held outcomes separately."""
from collections import Counter
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import reason,acquire,account_split
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_graph.edges import merge,summarize,predict
from ..direct_cancel_graph.replay import PANELS,allowed
from ..direct_cancel_cells.model import loss,key
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_scale.counts import owner
from ..direct_cancel_scale.replay import PRICE,GROUPS
from ..direct_cancel_online.replay import write_number
from .sketch import reduce,WIDTHS,TYPES,SEEDS,FIELDS,active,build


SIZES = (8,32)


def error(t,central):
    return sum(abs(t[p][j]-central[p][j]) for p,j in FIELDS)


def arm_name(m,seed,kind):
    return f"{m}/{seed}/{kind}"


def learn(records,n,name,anchor):
    local = [{} for i in range(n)]
    pooled = {}
    for u,status in records:
        subset = {k:v for k,v in status.items() if allowed(k,name)}
        local[owner(u,n)].update(subset)
        pooled.update(subset)
    central = summarize(pooled)
    dense = merge(list(map(summarize,local)))
    check(error(dense,central)==anchor["counted"]-anchor["unique"],"duplicate count")
    check(len(pooled)==anchor["unique"],"keys")
    prior = anchor["wire"]["dense"]
    models = {"central":central,"dense":dense}
    rows = {"central":[None,0],"dense":[prior,error(dense,central)]}
    for mi,m in enumerate(WIDTHS):
        seen = None
        for seed in SEEDS:
            _,bits = build(pooled,m,seed,None)
            for j,kind in enumerate(TYPES):
                phase = ((((SIZES.index(n)*3+PANELS.index(name))*3+mi)*16+seed)*3+j)*64
                table,(counts,mask),bill = reduce(local,m,seed,kind,phase)
                check(counts==dense,"counts")
                if seen is None:
                    seen = bill
                check(seen==bill,"same width and count")
                if kind!="scoped":
                    check(all(mask[x]==bits[x] for x in active(counts,m)),"pooled bits")
                label = arm_name(m,seed,kind)
                models[label] = table
                rows[label] = [bill["wire"],error(table,central)]
    return models,rows,{flight for flight,day in pooled}


def fit(fx,reverse,previous):
    train,_ = account_split(fx.accounts)
    records = []
    total = 0
    for k,u in sample(fx,train,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"training case")
        records.append((u,values))
        total += len(values)
    digest = sha256()
    reports,models,known = {},{},{}
    for n in SIZES:
        anchor = previous["cases"][f"0/333/{n}"]
        check(total==anchor["full"]["reads"] and len(records)==anchor["details"],"baseline")
        for name in PANELS:
            tables,rows,numbers = learn(records,n,name,anchor[name])
            check(known.setdefault(name,numbers)==numbers,"training numbers")
            digest.update(encoded([n,name,tables]))
            models[n,name] = tables
            reports[f"{n}/{name}"] = rows
    return dict(commitment=digest.hexdigest(),reports=reports),models,known


def select(fx,reverse,tables):
    _,held = account_split(fx.accounts)
    tasks = {}
    for k,u in sample(fx,held,reverse):
        c,err = acquire(fx.tools,u,k,reason(k))
        check(not err,"request")
        tasks[k] = c,partition(c.keys)
    h = sha256()
    cache,outputs = {},{}
    for k in sorted(tasks):
        case,side = tasks[k]
        condition = case.base,tuple(sorted(key(day,"period") for flight,day in case.keys))
        for name in ("full",) if side=="mixed" else ("full",side):
            for n in SIZES:
                rows = {}
                for arm,table in tables[n,name].items():
                    entry = condition,tuple(sorted(table.items()))
                    if entry not in cache:
                        cache[entry] = predict(case,table)
                    rows[arm] = cache[entry]
                    for val in rows[arm]:
                        write_number(h,val)
                outputs[k,name,n] = rows
    return dict(commitment=h.hexdigest(),details=len(tasks),distinct_inputs=len(cache)),outputs


def score(fx,reverse,known,training,observations):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,problem,values,y = inspect(fx,u,k)
        check(not problem,"audit")
        side = partition(case.keys)
        if side!="mixed":
            check(not known[side]&{f for f,d in values},"excluded")
        audit[side] += 1
        audit["status"] += len(values)
        labels[k] = y
    totals = {(n,p):Counter() for n in SIZES for p in PANELS}
    memo = {}
    for (k,name,n),output in observations.items():
        y = labels[k]
        for a,p in output.items():
            if (p,y) not in memo:
                memo[p,y] = loss(p,y)
            totals[n,name][a] += memo[p,y]
    scores = {}
    for n in SIZES:
        for group,names in GROUPS.items():
            full = Counter()
            reports = []
            for name in names:
                full.update(totals[n,name])
                reports.append(training["reports"][f"{n}/{name}"])
            out = {}
            for a,v in full.items():
                gain = full["dense"]-v
                wire = sum(r[a][0] for r in reports) if a!="central" else None
                extra = wire-sum(r["dense"][0] for r in reports) if wire is not None else None
                out[a] = [q(v),q(gain),q(full["central"]-v),wire,
                          q(gain-extra*PRICE) if extra is not None else None,sum(r[a][1] for r in reports)]
            scores[f"{n}/{group}"] = out
    return dict(audit=audit,scores=scores)