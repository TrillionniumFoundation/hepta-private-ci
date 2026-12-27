from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import classify,loss
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_graph.replay import PANELS,compare
from ..direct_cancel_online.replay import ORDERS,RATES,write_number
from ..direct_cancel_memory.memory import TOPOLOGY,observe,conditional
from ..direct_cancel_memory.replay import fit,schedule,select as reference
from .transport import Link,CELLS,merge,summarize,INTERVALS,ARMS


def panel(tools,rows,tables,order,rate,old,h):
    prior = {t:[tab[t] for local,tab in tables] for t in TOPOLOGY}
    train = [local for local,tab in tables]
    live = list(map(dict,train))
    own = [summarize({}) for i in CELLS]
    links = {(t,s):Link(prior[t],t,s) for t in TOPOLOGY for s in INTERVALS}
    seq = [items if order=="fixed" else items[::-1] for items in rows]
    clocks = max(map(len,seq))
    traces = [[] for i in CELLS]
    stats = Counter(turns=clocks)
    for i in range(clocks):
        for c in CELLS:
            if len(seq[c])<=i:
                continue
            _,k,u,case = seq[c][i]
            record = old[c][i]
            check((k,u)==record[:2],"same request")
            out = {}
            for t in TOPOLOGY:
                out[t,0,"train"] = record[2][t,0,"train"]
                row = merge([prior[t][c],own[c]])
                for s,m in ARMS:
                    tab = merge([row,links[t,s].remote[m][c]]) if s else row
                    pred = conditional(case,tab,live[c])
                    out[t,s,m] = pred
                    if not s:
                        check(pred==record[2][t,1,"live"],"local forecast")
                    for val in pred:
                        write_number(h,val)
            traces[c].append((k,u,out))
            stats["rows"] += 1
            if rate=="all" or i%4==0:
                y,events,n = observe(tools,case,live[c])
                check((y,len(events),n)==record[5:],"same purchased prefix")
                h.update(encoded([y,n,len(events)]))
                added = {k:v for k,v in events if k not in live[c]}
                check(len(added)==n,"new reads")
                live[c].update(added)
                own[c] = merge([own[c],summarize(added)])
                stats["fresh"] += n
                stats["labels"] += 1
        for link in links.values():
            link.finish(i+1,own)
    # Only after the last decision. These are outside-policy diagnostics.
    training = set().union(*(set(x) for x in train))
    occurrences = Counter(k for c in CELLS for k in live[c] if k not in train[c])
    check(sum(occurrences.values())==stats["fresh"],"read accounting")
    stats.update(unique=len(occurrences),new_unique=len(set(occurrences)-training),
                 also_training=sum(n for k,n in occurrences.items() if k in training),
                 repeated=sum(n-1 for n in occurrences.values()))
    fees = {t+"/"+str(s):link.bill for (t,s),link in links.items()}
    return traces,dict(calls=stats,fees=fees)


def select(fx,reverse,tables,anchor):
    t = now()
    ref,old,_ = reference(fx,reverse,tables)
    check(ref==anchor,"memory replay")
    previous = now()-t
    t = now()
    streams,prep = schedule(fx,reverse)
    check(prep==ref["setup"],"setup")
    setup = now()-t
    t = now()
    traces,bills = {},{}
    h = sha256()
    for order in ORDERS:
        for rate in RATES[1:]:
            parts = {}
            for name in PANELS:
                items = [streams.get((name,c),[]) for c in CELLS]
                if not any(items):
                    continue
                tag = order+"/"+rate+"/"+name
                h.update(encoded(tag))
                frozen = [old[order,rate].get((name,c),[]) for c in CELLS]
                values,stats = panel(fx.tools,items,tables[name],order,rate,frozen,h)
                bills[tag] = stats
                for k in ("rows","labels","fresh"):
                    check(stats["calls"][k]==ref["bills"][tag].get(k,0),"acquisition")
                for c,records in enumerate(values):
                    if records:
                        parts[name,c] = records
            traces[order,rate] = parts
    return dict(commitment=h.hexdigest(),setup=prep,bills=bills),traces,dict(
        previous_ns=previous,setup_ns=setup,replay_ns=now()-t)


def totals(items,labels,fees):
    cells,users = defaultdict(Counter),defaultdict(Counter)
    total,hits,wrong = Counter(),Counter(),Counter()
    for (name,c),stream in items.items():
        for k,u,out in stream:
            y = labels[k]
            cells[name,c]["n"] += 1
            users[u]["n"] += 1
            for arm,p in out.items():
                v = loss(p,y)
                decision = classify(p)
                cells[name,c][arm] += v
                users[u][arm] += v
                total[arm] += v
                hits[arm] += int(y==decision)
                wrong[arm] += int(y!="confirm" and decision=="confirm")
    n = sum(x["n"] for x in cells.values())
    bought = sum(x["calls"]["fresh"] for x in fees)
    rows = {}
    for (t,s,m),v in total.items():
        base = t,0,"local"
        gain = total[base]-v
        vs_static = total[t,0,"train"]-v
        extra = sum(x["fees"][t+"/"+str(s)]["sync"] for x in fees) if s else 0
        diffs = [(r[t,s,m]-r[base])/r["n"] for r in cells.values()]
        rows[t+"/"+str(s)+"/"+m] = dict(loss=q(v/n),hits=hits[t,s,m],false=wrong[t,s,m],
             macro=q(sum(r[t,s,m]/r["n"] for r in users.values())/len(users)),
             gain=q(gain),static=q(vs_static),content=q(total[t,s,"volume"]-v) if s else None,
             added=extra,cap=q(gain/extra) if gain>0 and extra else None,
             cells=compare(diffs),worst=q(max(diffs)),best=q(min(diffs)))
    return dict(metrics=rows,tasks=n,accounts=len(users),calls=bought)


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
    results = {}
    for (order,rate),graphs in traces.items():
        for group,panels in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            part = {k:v for k,v in graphs.items() if k[0] in panels}
            if part:
                prefix = order+"/"+rate+"/"
                fees = [bills[prefix+t] for t in panels if prefix+t in bills]
                results[prefix+group] = totals(part,labels,fees)
    return dict(audit=audit,panels=results)
