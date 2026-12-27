"""Every prediction precedes its optional current read. No replay state is shared."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from time import perf_counter_ns
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,acquire,reason,order,decide,digest,query,UNSUPPORTED
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import classify,loss
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_graph.edges import CELLS,owner,summarize as count_table,predict
from ..direct_cancel_graph.replay import PANELS,allowed,compare
from ..direct_cancel_reduce.tree import reduce_tables
from .blend import CENTERS,METHODS,State,combine,objective,optimum,identity,geometry


ORDERS = ("fixed","reverse")
RATES = ("never","quarter","all")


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
    tables,counts,numbers = {},Counter(),{}
    for name,cells in allcells.items():
        own = list(map(count_table,cells))
        check(encoded(own)==encoded(baseline["panels"][name]["trained"]),"reconstructed")
        totals,traffic = reduce_tables(own,0,2)
        tables[name] = list(zip(own,totals,strict=True))
        counts[name] = traffic["wire"]
        numbers[name] = {flight for cell in cells for flight,day in cell}
    return dict(details=len(records),status=reads,wire=counts),tables,numbers


def schedule(fx,reverse,tables):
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
            left,right = tables[name][c]
            a,b = predict(case,left),predict(case,right)
            streams[name,c].append((where,k,u,case,a,b))
            billed["rows"] += 1
    return {key:sorted(rows,key=lambda v:(v[0],v[1])) for key,rows in streams.items()},billed


def send(tools,case):
    def fetch(x):
        v = query(tools,x)
        check(v is not None,"reply")
        return v
    y,events = decide(case.base,order(case.keys,"date",{}),fetch,False)
    check(y!=UNSUPPORTED and len(events)>0,"reference")
    return y,len(events)


def write_number(h,v):
    for x in (v.numerator,v.denominator):
        width = (abs(x).bit_length()+8)//8
        h.update(width.to_bytes(4,"big")+x.to_bytes(width,"big",signed=True))


def select(fx,reverse,tables):
    start = perf_counter_ns()
    streams,cost = schedule(fx,reverse,tables)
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
                state = State()
                h.update(encoded([orientation,rate,name,c,len(rows)]))
                for i,(_,k,u,case,a,b) in enumerate(rows if orientation=="fixed" else reversed(rows)):
                    xs = state.weights()
                    # a,b and all x exactly define all forecasts before any label.
                    for v in (*a,*b,*(xs[r] for r in METHODS)):
                        write_number(h,v)
                    bill["rows"] += 1
                    buy = rate=="all" or rate=="quarter" and i%4==0
                    if buy:
                        y,n = send(fx.tools,case)
                        bill["labels"] += 1
                        bill["status"] += n
                        state.observe(a,b,y)
                    else:
                        y,n = None,0
                    h.update(encoded([y,n]))
                    stream.append((k,u,a,b,xs,y,n))
                graphs[name,c] = stream
                for key,n in state.exception.items():
                    bill["different_after_"+key] += n
            traces[orientation,rate] = graphs
    return dict(commitment=h.hexdigest(),setup=cost,bills=bills),traces,dict(prep_ns=prep,online_ns=perf_counter_ns()-start)


def stream_score(stream,labels,users):
    values = Counter()
    rows = []
    for k,u,a,b,xs,y,n in stream:
        true = labels[k]
        check(y is None or y==true,"truth")
        values["tasks"] += 1
        values["status"] += n
        values["labels"] += int(y is not None)
        c,g = geometry(a,b,true)
        rows.append((c,g,xs,y is not None))
        left = loss(a,true)
        users[u]["tasks"] += 1
        for rule in METHODS:
            x = xs[rule]
            pred = combine(a,b,x)
            where = classify(pred)
            current = left+objective(c,g,x)
            check(current==loss(pred,true),"quadratic")
            values[rule] += current
            values[rule+"/hits"] += int(where==true)
            values[rule+"/false"] += int(where=="confirm" and true!="confirm")
            users[u][rule] += current
    C = sum(c for c,g,xs,ok in rows)
    G = sum(g for c,g,xs,ok in rows)
    best = optimum(C,G)
    oracle = values["local"]+objective(C,G,best)
    values["oracle"] += oracle
    for key in CENTERS:
        rule = "ridge_"+key
        observed = [(c,g,xs[rule]) for c,g,xs,ok in rows if ok]
        audit = identity(observed,key)
        Co = sum((c for c,g,x in observed),F(0))
        Go = sum((g for c,g,x in observed),F(0))
        shift = objective(Co,Go,optimum(Co,Go))-objective(Co,Go,best)
        missing = sum((objective(c,g,xs[rule])-objective(c,g,best) for c,g,xs,ok in rows if not ok),F(0))
        regret = values[rule]-oracle
        check(regret==audit["observed"]+shift+missing and shift<=0,"omitted term")
        for field,v in dict(**audit,regret=regret,shift=shift,missing=missing).items():
            values[rule+"/"+field] += v
    return values


def summarize(groups,labels):
    total,users = Counter(),defaultdict(Counter)
    details = []
    differences = defaultdict(list)
    for (name,c),stream in sorted(groups.items()):
        part = stream_score(stream,labels,users)
        total.update(part)
        n = part["tasks"]
        for rule in ("ridge_zero","ridge_half"):
            for ref in ("local","dense","mid","gd"):
                differences[rule+"/"+ref].append(part[rule]-part[ref])
        details.append(dict(panel=name,cell=c,tasks=n,loss={k:q(part[k]/n) for k in METHODS}))
    n = total["tasks"]
    out = {}
    for rule in METHODS:
        vals = [row[rule]/row["tasks"] for row in users.values()]
        gain = min(total[k] for k in ("local","dense","mid"))-total[rule]
        cap = q(gain/total["status"]) if gain>0 and total["status"] else None
        row = dict(loss=q(total[rule]/n),macro=q(sum(vals)/len(vals)),hits=total[rule+"/hits"],
                   false=total[rule+"/false"],vs_best_static=q(gain),cap=cap,
                   accounts=compare([v[rule]-v["dense"] for v in users.values()]))
        if rule.startswith("ridge_"):
            row["identity"] = {field:q(total[rule+"/"+field]) for field in
                               ("observed","bound","surplus","regret","shift","missing","curvature")}
        out[rule] = row
    return dict(accounts=len(users),tasks=n,labels=total["labels"],status=total["status"],metrics=out,
                oracle=q(total["oracle"]/n),comparisons={k:compare(v) for k,v in differences.items()},receivers=details)


def score(fx,reverse,numbers,traces):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        tag = partition(case.keys)
        if tag!="mixed":
            check(not numbers[tag]&{x for x,day in values},"excluded numbers")
        labels[k] = y
        audit["details"] += 1
        audit["status"] += len(values)
        audit[tag] += 1
    results = {}
    for (orientation,rate),graphs in traces.items():
        for group,panels in (("all",("full",)),("unseen",("0","1"))):
            part = {k:v for k,v in graphs.items() if k[0] in panels}
            results[orientation+"/"+rate+"/"+group] = summarize(part,labels)
    return dict(audit=audit,panels=results)
