"""Prequential, receiver-local gating, followed by an independent outcome replay."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import loss
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_graph.replay import PANELS,compare
from ..direct_cancel_graph.edges import CELLS,summarize,merge
from ..direct_cancel_online.replay import ORDERS,write_number
from ..direct_cancel_memory.memory import conditional,observe
from ..direct_cancel_memory.replay import fit,schedule
from ..direct_cancel_outside.tree import Network
from .projection import Book,AMOUNTS,ARMS,CATEGORIES
from ..direct_cancel_allowance.replay import BASES,FAULTS,HORIZON,PRICE


MODES = tuple((m,i) for m in ARMS for i in range(len(AMOUNTS)))


def panel(tools,rows,tables,order,h):
    train = [local for local,tabs in tables]
    live = list(map(dict,train))
    isolated = list(map(summarize,train))
    own = [summarize({}) for i in CELLS]
    links = {f:Network("tree",8,f,"partial") for f in FAULTS}
    accts = {f:[Book() for c in CELLS] for f in FAULTS}
    seq = [items if order=="fixed" else items[::-1] for items in rows]
    traces = [[] for i in CELLS]
    clocks = max(map(len,seq))
    check(clocks//8<=HORIZON,"service limit")
    stats = Counter(turns=clocks)
    for i in range(clocks):
        for c in CELLS:
            if len(seq[c])<=i:
                continue
            _,k,u,case = seq[c][i]
            base = {}
            for form in ("isolated","ring","dense"):
                prior = isolated[c] if form=="isolated" else tables[c][1][form]
                base[form+"/train"] = conditional(case,prior,train[c])
                row = merge([prior,own[c]])
                base[form+"/local"] = conditional(case,row,live[c])
            p = base["dense/local"]
            own_dense = merge([tables[c][1]["dense"],own[c]])
            for arm in BASES:
                for x in base[arm]:
                    write_number(h,x)
            sent,cache = {},{}
            for fault,link in links.items():
                tab = merge([own_dense,link.remote[c]])
                remote = conditional(case,tab,live[c])
                forecasts = accts[fault][c].forecast(p,remote,cache)
                sent[fault] = remote,forecasts
                for x in remote:
                    write_number(h,x)
                for m in MODES:
                    for x in forecasts[m][0]:
                        write_number(h,x)
            traces[c].append((k,base,sent))
            y,events,n = observe(tools,case,live[c])
            h.update(encoded([y,n,len(events)]))
            for a in accts.values():
                a[c].confirm(y)
            added = {k:v for k,v in events if k not in live[c]}
            check(n==len(added),"new keys")
            live[c].update(added)
            own[c] = merge([own[c],summarize(added)])
            stats["fresh"] += n
            stats["rows"] += 1
        if (i+1)%8==0:
            for link in links.values():
                link.apply((i+1)//8,own)
    return traces,dict(calls=stats,fees={f:link.finish() for f,link in links.items()})


def select(fx,reverse,tables,prior):
    t = now()
    streams,prep = schedule(fx,reverse)
    check(prep==prior["setup"],"schedule")
    setup = now()-t
    t = now()
    traces,bills = {},{}
    h = sha256()
    for order in ORDERS:
        for name in PANELS:
            tag = order+"/all/"+name
            h.update(encoded(tag))
            rows = [streams.get((name,c),[]) for c in CELLS]
            data,stats = panel(fx.tools,rows,tables[name],order,h)
            traces[order,name] = data
            bills[tag] = stats
            for key in ("fresh","turns","rows"):
                check(stats["calls"][key]==prior["bills"][tag]["calls"][key],"purchases")
    return dict(commitment=h.hexdigest(),setup=prep,bills=bills),traces,dict(setup_ns=setup,replay_ns=now()-t)


def audit_cell(records,labels):
    controls = Counter()
    panels = {f:{k:Counter(gain=F(0),draw=F(0),gap=F(0)) for k in MODES} for f in FAULTS}
    for k,base,sent in records:
        y = labels[k]
        for name,p in base.items():
            controls[name] += loss(p,y)
        p = base["dense/local"]
        initial = loss(p,y)
        checked = {}
        for fault,(remote,forecasts) in sent.items():
            for m,i in MODES:
                r,diag = forecasts[m,i]
                if r not in checked:
                    checked[r] = initial-loss(r,y)
                value = checked[r]
                row = panels[fault][m,i]
                row["gain"] += value
                row["draw"] = max(row["draw"],-row["gain"])
                check(row["draw"]<=AMOUNTS[i],"prefix safety")
                if diag is not None:
                    active,corrected,fallback,gap = diag
                    row[active] += 1
                    row["corrected"] += int(corrected)
                    row["fallback"] += int(fallback)
                    row["closer"] += int(gap>0)
                    row["gap"] += gap
                    delta = value-checked[forecasts["fine",i][0]]
                    row["benefit"] += int(delta>0)
                    row["harm"] += int(delta<0)
    return controls,panels


def summarize_cell_group(members,fees):
    totals = {a:sum((v[a] for v,w in members),F(0)) for a in BASES}
    best = sum((min(v[k] for k in BASES) for v,w in members),F(0))
    isolated = sum((min(v[k] for k in BASES[:2]) for v,w in members),F(0))
    output = {}
    show = dict(controls={k:q(v) for k,v in totals.items()},best=q(best),isolated=q(isolated))
    for f in FAULTS:
        output[f] = arms = {}
        by_receiver = [F(b,2) for bill in fees for b in bill[f]["load"]]
        wire = sum(bill[f]["wire"] for bill in fees)
        check(sum(by_receiver)==wire and len(by_receiver)==len(members),"incidence")
        for key in MODES:
            m,i = key
            vals = [v[f][key] for t,v in members]
            gains = [v["gain"] for v in vals]
            g = sum(gains,F(0))
            net = [x-PRICE*b for x,b in zip(gains,by_receiver,strict=True)]
            after = totals["dense/local"]-g
            cap = max(t["draw"] for t in vals)
            metrics = [q(g),q(cap),wire,q(sum(net,F(0))),q(best-after),q(isolated-after),
                       *compare([-v for v in gains]),*compare([-v for v in net])]
            if m=="project":
                other = [v[f]["fine",i]["gain"] for t,v in members]
                diff = [x-y for x,y in zip(gains,other,strict=True)]
                metrics.extend([q(sum(diff,F(0))),q(min(diff)),*compare([-v for v in diff]),
                                q(sum((v["gap"] for v in vals),F(0)))])
                metrics.extend(sum(v[k] for v in vals) for k in
                               CATEGORIES+("corrected","fallback","closer","benefit","harm"))
            arms[f"{m}/{i}"] = metrics
    show["faults"] = output
    return show


def score(fx,reverse,numbers,traces,bills,old):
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
    out = {}
    for order in ORDERS:
        prefix = order+"/all/"
        cells = {name:[audit_cell(v,labels) for v in traces[order,name]] for name in PANELS}
        for group,names in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            tag = prefix+group
            members = [r for n in names for r in cells[n]]
            fees = [bills[prefix+n]["fees"] for n in names]
            row = summarize_cell_group(members,fees)
            previous = old["panels"][tag]
            check(previous["controls"]==row["controls"],"same controls")
            for f,arms in row["faults"].items():
                for i in range(len(AMOUNTS)):
                    base = previous["faults"][f]["floor/"+str(i)]
                    check(arms["coarse/"+str(i)]==base[:12],"segment")
            out[tag] = row
    return dict(panels=out,audit=audit)