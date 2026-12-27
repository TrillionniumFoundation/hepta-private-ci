"""Train with cached public status readings. No held account enters these loops."""
from collections import Counter
from fractions import Fraction as F
from struct import pack,unpack
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import digest,account_split,order,decide
from ..direct_cancel_read.replay import inspect,sample
from ..direct_cancel_graph.edges import CELLS,owner,validate_account,summarize,merge,transfer
from ..direct_cancel_graph.replay import PANELS,allowed
from ..direct_cancel_reduce.tree import reduce_tables
from ..direct_cancel_memory.memory import conditional
from ..direct_cancel_cells.model import loss
from ..direct_cancel_value.replay import q
from .trees import MASKS,OFF,catalogue,choose


Q = 1<<19


def channel(fmt,values,stamp,bill,kind):
    request = pack(">I",stamp)
    response = request+pack(">"+fmt,*values)
    echoed = response[:4]
    received = unpack(">"+fmt,response[4:])
    receipt = pack(">I",stamp)
    check(request==echoed==receipt and tuple(values)==received,"message")
    bill[kind] += len(request)+len(response)+len(receipt)
    return received


def train_records(fx,reverse,ref):
    train,_ = account_split(fx.accounts)
    records = []
    reads = 0
    for k,u in sample(fx,train,reverse):
        _,case,issue,values,y = inspect(fx,u,k)
        check(not issue,"training record")
        records.append((k,u,case,values,y))
        reads += len(values)
    check(len(records)==ref["details"] and reads==ref["status"],"training charges")
    return records


def split(records,name,ref):
    pilot = [{} for c in CELLS]
    tasks = [[] for c in CELLS]
    full = [{} for c in CELLS]
    for k,u,case,values,y in records:
        i = owner(u)
        keep = {p:v for p,v in values.items() if allowed(p,name)}
        full[i].update(keep)
        if not validate_account(u):
            pilot[i].update(keep)
        elif len(keep)==len(values):
            where = digest("cancel-online-order-v1/"+k)
            tasks[i].append((where,k,case,keep,y))
    for rows in tasks:
        rows.sort(key=lambda x:x[:2])
    check(sum(map(len,tasks))==ref["overlap"]["validation_tasks"],"validation")
    for tables,field in ((pilot,"pilot"),(full,"trained")):
        check(encoded(list(map(summarize,tables)))==encoded(ref[field]),"earlier pilot")
    return pilot,tasks,list(map(len,full))


def distribute(own,bill,phase):
    delivered = [dict() for c in CELLS]
    for i in CELLS:
        for j in CELLS:
            if i!=j:
                row,cost = transfer(own[j],phase*64+8*i+j)
                bill["exchange"] += cost
                delivered[i][j] = row
    return delivered


def sync_clock(tasks,bill):
    counts = [len(rows) for rows in tasks]
    saved = [counts[0]]+[channel("H",[counts[i]],80+i,bill,"schedule")[0] for i in OFF]
    n = max(saved)
    for i in OFF:
        check(channel("H",[n],88+i,bill,"schedule")== (n,),"rounds")
    return n


def observed(i,mask):
    return 0 if ((1<<i)>>1)&mask else mask


def simulate(pilot,tasks,mode,reverse,dense,clock,bill):
    local = list(map(dict,pilot))
    seq = [rows[::-1] if reverse else rows for rows in tasks]
    sums = [{m:F(0) for m in MASKS} for c in CELLS]
    increments = [summarize({}) for i in CELLS]
    rows = list(map(summarize,pilot))
    if mode=="static":
        delivered = distribute(rows,bill,4)
    else:
        delivered = [{j:summarize({}) for j in CELLS if j!=i} for i in CELLS]
    prefix = Counter()
    for t in range(clock):
        for i in CELLS:
            if t>=len(seq[i]):
                continue
            _,_,case,answers,y = seq[i][t]
            base = rows[i] if mode=="static" else merge([dense[i],increments[i]])
            benchmark = loss(conditional(case,base,local[i]),y)
            cache = {}
            for m in MASKS:
                mask = observed(i,m)
                if mask not in cache:
                    donors = [v for j,v in delivered[i].items() if not ((1<<j)>>1)&mask]
                    table = merge([base,*donors])
                    cache[mask] = benchmark-loss(conditional(case,table,local[i]),y)
                sums[i][m] += cache[mask]
            if mode=="dynamic":
                # Use the original local stopping rule and only the reached prefix.
                def fetch(p):
                    return local[i][p] if p in local[i] else answers[p]
                label,events = decide(case.base,order(case.keys,"date",{}),fetch)
                check(label==y,"stopping")
                new = {k:v for k,v in events if k not in local[i]}
                local[i].update(new)
                increments[i] = merge([increments[i],summarize(new)])
                prefix["orders"] += 1
                prefix["fresh"] += len(new)
        if mode=="dynamic" and (t+1)%8==0:
            phase = 100+(1<<16)*int(reverse)+(t+1)//8
            delivered = distribute(increments,bill,phase)
    return sums,prefix


def send_scores(rows,bill):
    summed = {m:F(0) for m in MASKS}
    exact = {m:F(0) for m in MASKS}
    for i,row in enumerate(rows):
        kept = [m for m in MASKS if m==observed(i,m)]
        words = [round(row[m]*Q) for m in kept]
        if i:
            check(len(kept)==42,"mask count")
            words = channel("42i",words,96+i,bill,"scores")
        wire = dict(zip(kept,words,strict=True))
        for m in MASKS:
            check(row[m]==row[observed(i,m)],"same contribution")
            summed[m] += F(wire[observed(i,m)],Q)
            exact[m] += row[m]
    check(max(abs(summed[m]-exact[m]) for m in MASKS)<=F(4,Q),"worst error")
    return summed,exact


def tell(idx,bill):
    check(0<=idx<1890,"code")
    for j in OFF:
        check(channel("H",[idx],112+j,bill,"assign")== (idx,),"consistent")


def panel(codes,pilot,tasks,sizes):
    choices = dict(shape=0)
    costs = {"shape":{}}
    volume = Counter()
    reported = [sizes[0]]+[channel("H",[sizes[i]],120+i,volume,"sizes")[0] for i in OFF]
    scores = {m:-(8-m.bit_count())*sum(reported[j] for j in OFF if m&(1<<(j-1))) for m in MASKS}
    choices["volume"] = choose(codes,scores)
    tell(choices["volume"],volume)
    costs["volume"] = volume
    diagnostics = {}
    for mode in ("static","dynamic"):
        bill = Counter()
        if mode=="dynamic":
            clock = sync_clock(tasks,bill)
            dense,initial = reduce_tables(list(map(summarize,pilot)),0,1)
            bill["pilot"] += initial["wire"]
        else:
            clock = max(map(len,tasks))
            dense = None
        a,x = simulate(pilot,tasks,mode,False,dense,clock,bill)
        if mode=="dynamic":
            b,z = simulate(pilot,tasks,mode,True,dense,clock,bill)
            a = [{m:(l[m]+r[m])/2 for m in MASKS} for l,r in zip(a,b,strict=True)]
            x.update(z)
        wire,exact = send_scores(a,bill)
        idx = choose(codes,wire)
        tell(idx,bill)
        exact_idx = choose(codes,exact)
        choices[mode] = idx
        costs[mode] = bill
        best = min(exact[m] for m in codes[exact_idx][1])
        got = min(exact[m] for m in codes[idx][1])
        check(0<=best-got<=F(8,Q),"regret")
        diagnostics[mode] = dict(exact=exact_idx,optimum=q(best),achieved=q(got),prefix=x,
                                 error=q(max(abs(exact[m]-wire[m]) for m in MASKS)))
    return dict(indices=choices,trees={k:codes[v][0][-1] for k,v in choices.items()},
                costs=costs,diagnostics=diagnostics,sizes=sizes,counts=list(map(len,tasks)))


def fit(fx,reverse,baseline):
    records = train_records(fx,reverse,baseline)
    codes = catalogue()
    return {name:panel(codes,*split(records,name,baseline["panels"][name])) for name in PANELS}