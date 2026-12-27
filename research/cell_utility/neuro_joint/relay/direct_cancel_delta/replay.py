"""Causal gradient controls replay the same local observation stream."""
from collections import Counter,defaultdict
from hashlib import sha256
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import classify,loss,key,category
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_graph.replay import compare
from ..direct_cancel_online.replay import ORDERS,RATES,write_number
from ..direct_cancel_memory.memory import TOPOLOGY,observe
from ..direct_cancel_memory.replay import fit,schedule,select as reference
from .gradient import ARMS,Row,predict


def select(fx,reverse,tables,bench,anchor):
    t = now()
    ref,prior,_ = reference(fx,reverse,tables)
    check(ref==anchor,"frozen replay")
    previous = now()-t
    t = now()
    streams,prep = schedule(fx,reverse)
    check(prep==ref["setup"],"details")
    setup = now()-t
    t = now()
    traces = {}
    bills = {}
    h = sha256()
    for order in ORDERS:
        for rate in RATES[1:]:
            parts = {}
            for (name,c),items in sorted(streams.items()):
                seq = items if order=="fixed" else reversed(items)
                stream = []
                billed = bills.setdefault(order+"/"+rate+"/"+name,Counter())
                train,tabs = tables[name][c]
                state = {top:{day:Row(row) for day,row in tabs[top].items()} for top in TOPOLOGY}
                live = dict(train)
                h.update(encoded([order,rate,name,c,len(items)]))
                for i,(item,old) in enumerate(zip(seq,prior[order,rate][name,c],strict=True)):
                    _,k,u,case = item
                    check((k,u)==old[:2],"order")
                    preds = {}
                    for top in TOPOLOGY:
                        preds[top,"static"] = old[2][top,0,"train"]
                        for arm in ARMS:
                            pred = predict(case,state[top],live,arm)
                            if arm in ("count","variable"):
                                check(pred==old[2][top,1,"live"],"exact advice")
                            preds[top,arm] = pred
                            for val in pred:
                                write_number(h,val)
                    stream.append((k,u,preds))
                    billed["rows"] += 1
                    if rate=="all" or i%4==0:
                        y,events,n = observe(fx.tools,case,live)
                        check((y,len(events),n)==old[5:],"bill")
                        billed["labels"] += 1
                        billed["fresh"] += n
                        h.update(encoded([y,n,len(events)]))
                        for pair,v in events:
                            if pair not in live:
                                live[pair] = v
                                for top in TOPOLOGY:
                                    state[top][key(pair[1],"period")].learn(category(v),bench)
                    else:
                        check(old[5] is None,"skip")
                for top in TOPOLOGY:
                    for row in state[top].values():
                        row.finish(bench)
                parts[name,c] = stream
            traces[order,rate] = parts
    for tag,bill in bills.items():
        check(all(v==ref["bills"][tag][k] for k,v in bill.items()),"same calls")
    check(bench.counts["single"]==bench.counts["batch_events"]==2*sum(b["fresh"] for b in bills.values()),"updates")
    return dict(commitment=h.hexdigest(),setup=prep,bills=bills,kernels=bench.counts),traces,dict(
        previous_ns=previous,setup_ns=setup,replay_ns=now()-t,**bench.costs)


def summarize(items,labels,n):
    cells,users = defaultdict(Counter),defaultdict(Counter)
    totals,hits,wrong = Counter(),Counter(),Counter()
    for (name,c),stream in items.items():
        for k,u,preds in stream:
            y = labels[k]
            cells[name,c]["n"] += 1
            users[u]["n"] += 1
            for arm,pred in preds.items():
                v = loss(pred,y)
                decision = classify(pred)
                cells[name,c][arm] += v
                users[u][arm] += v
                totals[arm] += v
                hits[arm] += int(y==decision)
                wrong[arm] += int(y!="confirm" and decision=="confirm")
    tasks = sum(v["n"] for v in cells.values())
    metrics = {}
    for (top,arm),value in totals.items():
        baseline = top,"static"
        diff = [(r[top,arm]-r[baseline])/r["n"] for r in cells.values()]
        gain = totals[baseline]-value
        metrics[top+"/"+arm] = dict(loss=q(value/tasks),hits=hits[top,arm],false=wrong[top,arm],
            users=q(sum(r[top,arm]/r["n"] for r in users.values())/len(users)),
            gain=q(gain),vs_counts=q(totals[top,"count"]-value),cap=q(gain/n) if n and gain>0 else None,
            cells=compare(diff),worst=q(max(diff)),best=q(min(diff)))
    for top in TOPOLOGY:
        check(metrics[top+"/variable"]==metrics[top+"/count"],"same metrics")
    return dict(metrics=metrics,tasks=tasks,accounts=len(users),calls=n)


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
                n = sum(bills.get(prefix+t,{}).get("fresh",0) for t in panels)
                results[prefix+group] = summarize(part,labels,n)
    return dict(audit=audit,panels=results)
