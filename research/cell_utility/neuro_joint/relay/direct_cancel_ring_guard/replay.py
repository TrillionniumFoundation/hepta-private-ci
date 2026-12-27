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
from ..direct_cancel_project.projection import Book,AMOUNTS,ARMS
from ..direct_cancel_allowance.replay import BASES,HORIZON,PRICE
from ..direct_cancel_pair_sum.schedule import JOINT,exchange,verify,check_plan
from ..direct_cancel_online.blend import combine


MODES = tuple((m,i) for m in ARMS for i in range(len(AMOUNTS)))
DIRECTIONS = ("ring","dense")
RULES = tuple((name,t) for name in DIRECTIONS for t in (0,8))
CHARGES = {"ring":368,"dense":644,"joint":828}


def panel(tools,rows,tables,order,h):
    train = [local for local,tabs in tables]
    live = list(map(dict,train))
    isolated = list(map(summarize,train))
    own = [summarize({}) for i in CELLS]
    joint,fee = exchange(isolated,JOINT,1<<20)
    verify(isolated,joint,fee,check_plan(JOINT))
    check(fee==CHARGES["joint"],"joint setup")
    prior_by_node = [dict(zip(DIRECTIONS,pair,strict=True)) for pair in joint]
    check(all(tables[i][1]==prior_by_node[i] for i in CELLS),"initialization")
    link = Network("tree",8,"ok","partial")
    accts = {f:[Book() for c in CELLS] for f in RULES}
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
                prior = isolated[c] if form=="isolated" else prior_by_node[c][form]
                base[form+"/train"] = conditional(case,prior,train[c])
                row = merge([prior,own[c]])
                base[form+"/local"] = conditional(case,row,live[c])
            for arm in BASES:
                for x in base[arm]:
                    write_number(h,x)
            sent,cache = {},{}
            for direction,s in RULES:
                rule = direction,s
                p = base[direction+"/local"]
                candidate = "dense" if direction=="ring" else "ring"
                if s:
                    tab = merge([prior_by_node[c][candidate],own[c],link.remote[c]])
                    remote = conditional(case,tab,live[c])
                else:
                    remote = base[candidate+"/local"]
                forecasts = accts[rule][c].forecast(p,remote,cache)
                sent[rule] = remote,forecasts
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
            link.apply((i+1)//8,own)
    return traces,dict(calls=stats,shared=fee,online=link.finish())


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
    by_method = {rule:{} for rule in RULES}
    for k,base,sent in records:
        y = labels[k]
        for name,x in base.items():
            controls[name] += loss(x,y)
        cache = {}
        for rule,(remote,forecasts) in sent.items():
            p = base[rule[0]+"/local"]
            estimates = dict(proposal=remote,half=combine(p,remote,F(1,2)))
            estimates.update({m+"/"+str(i):forecasts[m,i][0] for m,i in MODES})
            for key,r in estimates.items():
                if r not in cache:
                    cache[r] = loss(r,y)
                stat = by_method[rule].setdefault(key,Counter(loss=F(0),draw=F(0)))
                stat["loss"] += cache[r]
                stat["draw"] = max(stat["draw"],stat["loss"]-controls[rule[0]+"/local"])
                if key not in ("proposal","half"):
                    cap = AMOUNTS[int(key.split("/")[1])]
                    check(stat["draw"]<=cap,"prefix cap")
    return controls,by_method


def group(members,fees):
    totals = {a:sum((v[a] for v,w in members),F(0)) for a in BASES}
    best = sum((min(v[k] for k in BASES) for v,w in members),F(0))
    scores = {}
    for rule in RULES:
        direction,s = rule
        paid = sum(f["shared"]+(f["online"]["wire"] if s else 0) for f in fees)
        surcharge = {a:paid-CHARGES[a]*len(fees) for a in DIRECTIONS}
        cases = {}
        for k in members[0][1][rule]:
            losses = [v[rule][k]["loss"] for t,v in members]
            joint = sum(losses,F(0))
            cap = max(v[rule][k]["draw"] for t,v in members)
            summary = [q(joint),q(cap),q(best-joint)]
            for graph in DIRECTIONS:
                by_peer = [z-c[graph+"/local"] for z,(c,m) in zip(losses,members,strict=True)]
                gain = totals[graph+"/local"]-joint
                summary.extend([q(gain),q(gain-PRICE*surcharge[graph]),*compare(by_peer),q(max(by_peer))])
            cases[k] = summary
        scores[f"{direction}/{s}"] = dict(wire=paid,surcharge=surcharge,metrics=cases)
    return dict(controls={k:q(v) for k,v in totals.items()},best=q(best),rules=scores)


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
        for report,names in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            tag = prefix+report
            members = [r for n in names for r in cells[n]]
            fees = [bills[prefix+n] for n in names]
            report_row = group(members,fees)
            previous = old["panels"][tag]
            check(previous["controls"]==report_row["controls"],"control parity")
            check(report_row["rules"]["ring/8"]["metrics"]["proposal"][9]==
                  previous["faults"]["ok"]["all"][0],"dense update parity")
            out[tag] = report_row
    return dict(panels=out,audit=audit)