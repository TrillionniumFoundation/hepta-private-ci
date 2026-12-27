"""Prequential, receiver-local gating, followed by an independent outcome replay."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from struct import pack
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
from ..direct_cancel_online.blend import combine
from ..direct_cancel_memory.memory import conditional,observe
from ..direct_cancel_memory.replay import fit,schedule
from ..direct_cancel_outside.tree import Network
from .limit import Account,AMOUNTS,GRID,MODES,geometry,savings


FAULTS = ("ok",)+tuple(f"off{i}" for i in CELLS[1:])
BASES = ("isolated/train","isolated/local","ring/train","ring/local","dense/train","dense/local")
HORIZON = 13
PRICE = F(1,100000)


def panel(tools,rows,tables,order,h):
    train = [local for local,tabs in tables]
    live = list(map(dict,train))
    isolated = list(map(summarize,train))
    own = [summarize({}) for i in CELLS]
    links = {f:Network("tree",8,f,"partial") for f in FAULTS}
    accts = {f:[Account() for c in CELLS] for f in FAULTS}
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
            sent = {}
            for fault,link in links.items():
                tab = merge([own_dense,link.remote[c]])
                remote = conditional(case,tab,live[c])
                weights = accts[fault][c].forecast(geometry(p,remote))
                sent[fault] = remote,weights
                for x in remote:
                    write_number(h,x)
                h.update(pack(">13H",*weights))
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
    panels = {f:[Counter(gain=F(0),draw=F(0)) for m in MODES] for f in FAULTS}
    for k,base,sent in records:
        y = labels[k]
        for name,p in base.items():
            controls[name] += loss(p,y)
        p = base["dense/local"]
        baseline = loss(p,y)
        checked = {}
        for f,(remote,weights) in sent.items():
            view = geometry(p,remote)
            for j,(m,w,result) in enumerate(zip(MODES,weights,panels[f],strict=True)):
                key = remote,w
                if key not in checked:
                    value = baseline-loss(combine(p,remote,F(w,GRID)),y)
                    check(value==savings(view,w,y),"independent Brier")
                    checked[key] = value
                result["gain"] += checked[key]
                result["draw"] = max(result["draw"],-result["gain"])
                if j>=3:
                    check(result["draw"]<=AMOUNTS[(j-3)%len(AMOUNTS)],"prefix")
                if p!=remote:
                    result["changed"] += 1
                    result["full"] += int(w==GRID)
                    result["zero"] += int(w==0)
                    result["weight"] += w
                    result["different"] += int(j>=8 and w!=weights[j-5])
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
        for j,m in enumerate(MODES):
            vals = [v[f][j] for t,v in members]
            gains = [v["gain"] for v in vals]
            g = sum(gains,F(0))
            cost = 0 if m=="local" else wire
            net = [x-(0 if m=="local" else PRICE*b) for x,b in zip(gains,by_receiver,strict=True)]
            after = totals["dense/local"]-g
            cap = max(t["draw"] for t in vals)
            metrics = [sum(v[k] for v in vals) for k in ("changed","full","zero","weight","different")]
            arms[m] = [q(g),q(cap),cost,q(sum(net,F(0))),q(best-after),q(isolated-after),
                       *compare([-v for v in gains]),*compare([-v for v in net]),*metrics,
                       *[q(x) for x in gains]]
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
            previous = old["panels"][tag]["metrics"]
            for f,arms in row["faults"].items():
                ref = previous[f"tree/8/{f}/partial"]
                check([arms["all"][j] for j in (0,2)]==[ref[i] for i in (0,4)],"service")
            out[tag] = row
    return dict(panels=out,audit=audit)