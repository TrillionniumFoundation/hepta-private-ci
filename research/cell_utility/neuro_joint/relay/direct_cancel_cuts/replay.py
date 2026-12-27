"""All permanent cut masks in a single replay. Only after forecasting open scores."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_cells.model import loss
from ..direct_cancel_value.replay import partition
from ..direct_cancel_graph.replay import PANELS
from ..direct_cancel_graph.edges import CELLS,merge,summarize
from ..direct_cancel_memory.memory import observe,conditional
from ..direct_cancel_online.replay import ORDERS,write_number
from ..direct_cancel_sync.replay import fit,schedule,select as reference
from .trees import optimize,structural


def panel(tools,rows,tables,order,old,h):
    live = [dict(local) for local,tab in tables]
    own = [summarize({}) for i in CELLS]
    previous = list(own)
    seq = [items if order=="fixed" else items[::-1] for items in rows]
    clocks = max(map(len,seq))
    traces = [[] for i in CELLS]
    stats = Counter(turns=clocks)
    for i in range(clocks):
        for c in CELLS:
            if len(seq[c])<=i:
                continue
            _,k,u,case = seq[c][i]
            a,b,base = old[c][i]
            check((k,u)==(a,b),"request")
            table = merge([tables[c][1]["dense"],own[c]])
            baseline = conditional(case,table,live[c])
            check(baseline==base["dense",0,"local"],"local")
            out = []
            cache = {}
            bit = (1<<c)>>1
            for mask in range(128):
                excluded = 0 if mask&bit else mask
                if excluded not in cache:
                    donors = [previous[j] for j in CELLS if j!=c and not ((1<<j)>>1)&excluded]
                    cache[excluded] = conditional(case,merge([table,*donors]),live[c])
                out.append(cache[excluded])
                for v in out[-1]:
                    write_number(h,v)
            check(out[0]==base["dense",8,"status"],"timely")
            traces[c].append((k,baseline,out))
            y,events,n = observe(tools,case,live[c])
            h.update(encoded([y,n,len(events)]))
            added = {k:v for k,v in events if k not in live[c]}
            check(len(added)==n,"new")
            live[c].update(added)
            own[c] = merge([own[c],summarize(added)])
            stats["fresh"] += n
            stats["rows"] += 1
        if (i+1)%8==0:
            previous = list(own)
    return traces,dict(calls=stats,epochs=clocks//8,failed_bytes=602*(clocks//8),
                       timely_bytes=644*(clocks//8))


def select(fx,reverse,tables,anchor,prior):
    t = now()
    graphs = structural()
    search = now()-t
    t = now()
    ref,old,_ = reference(fx,reverse,tables,anchor)
    check(ref==prior,"sync replay")
    previous = now()-t
    t = now()
    streams,prep = schedule(fx,reverse)
    check(prep==ref["setup"],"setup")
    setup = now()-t
    t = now()
    traces,bills = {},{}
    h = sha256()
    for order in ORDERS:
        parts = {}
        for name in PANELS:
            items = [streams.get((name,c),[]) for c in CELLS]
            check(any(items),"empty")
            tag = order+"/all/"+name
            h.update(encoded(tag))
            frozen = [old[order,"all"].get((name,c),[]) for c in CELLS]
            values,stats = panel(fx.tools,items,tables[name],order,frozen,h)
            bills[tag] = stats
            for k in ("rows","fresh","turns"):
                check(stats["calls"][k]==ref["bills"][tag]["calls"][k],"acquisition")
            for c,records in enumerate(values):
                if records:
                    parts[name,c] = records
        traces[order,"all"] = parts
    return dict(commitment=h.hexdigest(),setup=prep,bills=bills,graphs=graphs),traces,dict(
        search_ns=search,previous_ns=previous,setup_ns=setup,replay_ns=now()-t)


def totals(items,labels):
    sums = [F(0)]*128
    tasks = 0
    for stream in items.values():
        for k,base,out in stream:
            y = labels[k]
            b = loss(base,y)
            saved = {}
            tasks += 1
            for mask,p in enumerate(out):
                if p not in saved:
                    saved[p] = b-loss(p,y)
                sums[mask] += saved[p]
    return sums,tasks


def score(fx,reverse,numbers,traces,graphs,ref):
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
    panels = {}
    for (order,rate),items in traces.items():
        for group,names in (("all",("full",)),("unseen",("0","1")),("side0",("0",)),("side1",("1",))):
            part = {k:v for k,v in items.items() if k[0] in names}
            panels[order+"/"+rate+"/"+group] = totals(part,labels)
    results = optimize(graphs,panels)
    for tag,(sums,n) in panels.items():
        row = ref["panels"][tag]
        check(n==row["tasks"],"task count")
        metrics = row["metrics"]
        for form in ("tree","star"):
            base = metrics[f"{form}/8/ok/partial"][0]
            values = [metrics[f"{form}/8/off{i}/partial"][0] for i in CELLS[1:]]
            check(results[tag]["timely"]==base and results[tag][form]["gains"]==values,"protocol")
    return dict(audit=audit,panels=results)