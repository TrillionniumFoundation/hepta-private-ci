"""Policy histories isolated across modes. Reuse only identical read-only arithmetic."""
from collections import Counter,defaultdict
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
from ..direct_cancel_graph.edges import CELLS,merge,summarize
from ..direct_cancel_memory.memory import TOPOLOGY,observe,conditional
from ..direct_cancel_online.replay import ORDERS,write_number
from ..direct_cancel_sync.replay import fit,schedule,select as reference
from .tree import Diagnostic,Network,LINKS


def label(spec):
    return "/".join(map(str,spec))


def panel(tools,rows,tables,order,old,h):
    prior = {t:[tab[t] for local,tab in tables] for t in TOPOLOGY}
    live = [dict(local) for local,tab in tables]
    own = [summarize({}) for i in CELLS]
    links = {k:Network(*k) for k in LINKS}
    diagnostics = {k:Diagnostic(link) for k,link in links.items()}
    history = {s:[list(own)] for s in {k[1] for k in LINKS}}
    seq = [items if order=="fixed" else items[::-1] for items in rows]
    clocks = max(map(len,seq))
    traces = [[] for i in CELLS]
    stats = Counter(turns=clocks)
    overlap = Counter()
    for i in range(clocks):
        for c in CELLS:
            if len(seq[c])<=i:
                continue
            _,k,u,case = seq[c][i]
            a,b,base = old[c][i]
            check((k,u)==(a,b),"request")
            out = {}
            computed = {}
            for spec,link in links.items():
                form,s,fault,mode = spec
                state = link.remote[c]
                cache = tuple(state.items())
                if cache not in computed:
                    table = merge([prior["dense"][c],own[c],state])
                    computed[cache] = conditional(case,table,live[c])
                pred = computed[cache]
                timely = base["dense",s,"status"]
                if fault=="ok":
                    check(pred==timely,"prior parity")
                if pred!=timely:
                    overlap[label(spec)] += 1
                out[spec] = pred
                for val in pred:
                    write_number(h,val)
            traces[c].append((k,base,out))
            y,events,n = observe(tools,case,live[c])
            h.update(encoded([y,n,len(events)]))
            added = {k:v for k,v in events if k not in live[c]}
            check(len(added)==n,"new")
            live[c].update(added)
            own[c] = merge([own[c],summarize(added)])
            stats["fresh"] += n
            stats["rows"] += 1
        for s in history:
            if (i+1)%s==0:
                history[s].append(list(own))
        for spec,link in links.items():
            s = spec[1]
            if (i+1)%s==0:
                e = (i+1)//s
                link.apply(e,own)
                diagnostics[spec].check(e,history[s])
    fees = {label(k):dict(v.finish(),**diagnostics[k].ledger,changed=overlap[label(k)]) for k,v in links.items()}
    return traces,dict(calls=stats,fees=fees)


def select(fx,reverse,tables,anchor,prior):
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
            if not any(items):
                continue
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
    return dict(commitment=h.hexdigest(),setup=prep,bills=bills),traces,dict(
        previous_ns=previous,setup_ns=setup,replay_ns=now()-t)


def totals(items,labels,fees):
    cells = defaultdict(Counter)
    total = Counter()
    for (name,c),stream in items.items():
        for k,base,out in stream:
            y = labels[k]
            cache = {}
            cells[name,c]["n"] += 1
            for t in TOPOLOGY:
                v = loss(base[t,0,"local"],y)
                total[t] += v
                cells[name,c][t] += v
            for spec,p in out.items():
                if p not in cache:
                    cache[p] = loss(p,y)
                total[spec] += cache[p]
                cells[name,c][spec] += cache[p]
    rows = {}
    for spec in LINKS:
        form,s,fault,mode = spec
        timely = (form,s,"ok","strict")
        strict = (form,s,fault,"strict")
        star = ("star",s,fault,"partial")
        t = "dense"
        increment = total[t]-total[spec]
        difference = total[timely]-total[spec]
        wire = sum(x["fees"][label(spec)].get("wire",0) for x in fees)
        per_cell = [(r[spec]-r[t])/r["n"] for r in cells.values()]
        rows[label(spec)] = [q(increment),q(difference),q(total[strict]-total[spec]),
                             q(total[star]-total[spec]),wire,*compare(per_cell),
                             q(max(per_cell)),*[q(v) for v in per_cell]]
    return dict(metrics=rows,tasks=sum(v["n"] for v in cells.values()),calls=sum(x["calls"]["fresh"] for x in fees))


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
