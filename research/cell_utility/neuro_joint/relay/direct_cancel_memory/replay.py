"""Receiver-isolated causal replay and paired totals for the two fixed topologies."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,acquire,reason,digest
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import classify,loss,category
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_graph.edges import CELLS,owner,summarize as count_table,merge,transfer
from ..direct_cancel_graph.replay import PANELS,allowed,compare
from ..direct_cancel_reduce.tree import reduce_tables
from ..direct_cancel_online.replay import ORDERS,RATES,write_number
from .memory import Memory,TOPOLOGY,ARMS


def fit(fx,reverse,baseline):
    train,_ = account_split(fx.accounts)
    records = sample(fx,train,reverse)
    allcells = {k:[{} for i in CELLS] for k in PANELS}
    reads = 0
    for k,u in records:
        why,case,issue,answers,y = inspect(fx,u,k)
        check(not issue,"records")
        for x,status in answers.items():
            for name,cells in allcells.items():
                if allowed(x,name):
                    prev = cells[owner(u)].setdefault(x,status)
                    check(prev==status,"stable")
        reads += len(answers)
    check(len(records)==baseline["details"] and reads==baseline["status"],"training")
    tables,counts,numbers = {},{},{}
    for name,cells in allcells.items():
        own = list(map(count_table,cells))
        check(encoded(own)==encoded(baseline["panels"][name]["trained"]),"reconstructed")
        totals,traffic = reduce_tables(own,0,2)
        by_sender = []
        ring = 0
        for i in CELLS:
            donor,n = transfer(own[(i-1)%8],32+i)
            ring += n
            by_sender.append((cells[i],dict(dense=totals[i],ring=merge([own[i],donor]))))
        tables[name] = by_sender
        counts[name] = dict(dense=traffic["wire"],ring=ring)
        check(counts[name]==dict(dense=644,ring=368),"traffic")
        numbers[name] = {flight for cell in cells for flight,day in cell}
    return dict(details=len(records),status=reads,wire=counts),tables,numbers


def schedule(fx,reverse):
    _,held = account_split(fx.accounts)
    streams = defaultdict(list)
    billed = Counter()
    for k,u in sample(fx,held,reverse):
        case,issue = acquire(fx.tools,u,k,reason(k))
        check(not issue,"valid request")
        billed["details"] += 1
        tag = partition(case.keys)
        c = owner(u)
        where = digest("cancel-online-order-v1/"+k)
        for name in (("full",) if tag=="mixed" else ("full",tag)):
            streams[name,c].append((where,k,u,case))
            billed["rows"] += 1
    return {key:sorted(rows,key=lambda v:(v[0],v[1])) for key,rows in streams.items()},billed


def select(fx,reverse,tables):
    start = perf_counter_ns()
    streams,cost = schedule(fx,reverse)
    prep = perf_counter_ns()-start
    start = perf_counter_ns()
    h = sha256()
    traces,bills = {},{}
    for orientation in ORDERS:
        for rate in RATES:
            graphs = {}
            for (name,c),rows in sorted(streams.items()):
                stream = []
                bill = bills.setdefault(orientation+"/"+rate+"/"+name,Counter())
                state = Memory(*tables[name][c])
                h.update(encoded([orientation,rate,name,c,len(rows)]))
                for i,(_,k,u,case) in enumerate(rows if orientation=="fixed" else reversed(rows)):
                    forecasts,t,m = state.predict(case)
                    for arm in ARMS:
                        for x in forecasts[arm]:
                            write_number(h,x)
                    bill["rows"] += 1
                    bill["train_overlap"] += int(t>0)
                    bill["extra_overlap"] += int(m>0)
                    buy = rate=="all" or rate=="quarter" and i%4==0
                    if buy:
                        y,events,n,paid = state.purchase(fx.tools,case)
                        bill["labels"] += 1
                        bill["status"] += n
                        bill["fresh"] += paid
                        bill["suppressed"] += n-paid
                    else:
                        y,events,n,paid = None,[],0,0
                    h.update(encoded([t,m,y,n,paid,[category(v) for pair,v in events]]))
                    stream.append((k,u,forecasts,t,m,y,n,paid))
                check(count_table({k:v for k,v in state.live.items() if k not in state.train})==state.new,"counts")
                graphs[name,c] = stream
            traces[orientation,rate] = graphs
    return dict(commitment=h.hexdigest(),setup=cost,bills=bills),traces,dict(prep_ns=prep,online_ns=perf_counter_ns()-start)


def stats(items,labels):
    cells,users = defaultdict(Counter),defaultdict(Counter)
    total,hits,wrong,matched = Counter(),Counter(),Counter(),Counter()
    bill = Counter()
    for (name,c),stream in items.items():
        for k,u,forecasts,t,m,y,n,paid in stream:
            target = labels[k]
            check(y is None or y==target,"reference")
            bill.update(tasks=1,matched=int(m>0),status=n,fresh=paid,labels=int(y is not None))
            cells[name,c]["tasks"] += 1
            users[u]["tasks"] += 1
            for arm,pred in forecasts.items():
                cost = loss(pred,target)
                decision = classify(pred)
                total[arm] += cost
                hits[arm] += int(decision==target)
                wrong[arm] += int(decision=="confirm" and target!="confirm")
                cells[name,c][arm] += cost
                users[u][arm] += cost
                if m>0:
                    matched[arm] += cost
    return total,cells,users,hits,wrong,bill,matched


def tag(k):
    return "/".join(map(str,k))


def decompose(d,t):
    a,b,c,f = (d.get((t,u,r),F(0)) for u,r in ((0,"train"),(1,"train"),(0,"live"),(1,"live")))
    return dict(counts=a-b,keys=a-c,interaction=b+c-a-f,gain=a-f)


def summarize(items,labels):
    total,cells,users,hits,wrong,bill,matched = stats(items,labels)
    baseline = min(((t,0,r) for t in TOPOLOGY for r in ("none","train")),key=total.get)
    outcome,parts = {},{}
    for arm in ARMS:
        t,u,r = arm
        ref = t,0,"none" if r=="none" else "train"
        gain = total[ref]-total[arm]
        vs_best = total[baseline]-total[arm]
        def cap(g,k):
            return q(g/bill[k]) if g>0 and bill[k] else None
        def paired(group):
            return [(v[arm]-v[ref])/v["tasks"] for v in group.values()]
        diff = paired(cells)
        outcome[tag(arm)] = dict(total=q(total[arm]),loss=q(total[arm]/bill["tasks"]),
              macro=q(sum(row[arm]/row["tasks"] for row in users.values())/len(users)),
              hits=hits[arm],false=wrong[arm],gain=q(gain),vs_best=q(vs_best),
              cap=cap(gain,"status"),cap_fresh=cap(gain,"fresh"),best_fresh=cap(vs_best,"fresh"),
              cells=compare(diff),worst=q(max(diff)),best=q(min(diff)),users=compare(paired(users)))
    for t in TOPOLOGY:
        overall = decompose(total,t)
        hit = decompose(matched,t)
        miss = {k:v-hit[k] for k,v in overall.items()}
        check(miss["keys"]==miss["interaction"]==0,"attribution")
        for d in (overall,hit,miss):
            check(d["gain"]==d["counts"]+d["keys"]+d["interaction"],"sum")
        parts[t] = {k:{a:q(v) for a,v in d.items()} for k,d in (("all",overall),("hit",hit),("miss",miss))}
    return dict(metrics=outcome,effects=parts,accounts=len(users),receivers=len(cells),fixed=tag(baseline),**bill)


def score(fx,reverse,numbers,traces):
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
    for (orientation,rate),graphs in traces.items():
        for group,panels in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            part = {k:v for k,v in graphs.items() if k[0] in panels}
            if part:
                results[orientation+"/"+rate+"/"+group] = summarize(part,labels)
    return dict(audit=audit,panels=results)
