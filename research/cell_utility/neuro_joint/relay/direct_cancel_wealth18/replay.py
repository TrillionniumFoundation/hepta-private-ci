"""Receiver-local paid updates from the frozen four endpoint streams."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_value.replay import q,partition
from ..direct_cancel_memory.replay import schedule
from ..direct_cancel_memory.memory import observe
from ..direct_cancel_ring_guard.replay import ORDERS,fit,select as previous_select,PANELS
from ..direct_cancel_endpoint_hull2.bounds import ARMS,bill
from ..direct_cancel_endpoint_hull2.replay import GROUPS as SCOPES
from .weights import Q,W,GROUPS,State,RULES,lattice


PRICE = F(1,100000)


def identifier(s):
    return "".join(str(i) for i in s)


def select(fx,reverse,baseline,sync,previous):
    training,tables,known = fit(fx,reverse,baseline)
    check(training==previous["training"],"pilot")
    old,records,_ = previous_select(fx,reverse,tables,sync)
    check(old==previous["choice"],"committed endpoints")
    streams,details = schedule(fx,reverse)
    check(details==old["setup"],"requests")
    h = sha256()
    traces,actions,reads = {},{},{}
    for order in ORDERS:
        for name in PANELS:
            tag = order+"/all/"+name
            series = []
            status = 0
            for c,history in enumerate(records[order,name]):
                rows = streams.get((name,c),[])
                if order=="reverse":
                    rows = rows[::-1]
                local = dict(tables[name][c][0])
                states = {s:State(len(s)) for s in GROUPS}
                horizon = {s:{rule:Counter(low=W,high=0,changes=0) for rule in RULES} for s in GROUPS}
                h.update(encoded([tag,c,len(rows)]))
                data = []
                for (k,base,sent),(_,u,account,case) in zip(history,rows,strict=True):
                    check(k==u,"schedule")
                    endpoints = [base["ring/local"],base["dense/local"],sent["dense",8][0],sent["ring",8][0]]
                    options = list(map(lattice,endpoints))
                    forecast = {s:states[s].forecast(tuple(options[i] for i in s)) for s in GROUPS}
                    h.update(encoded([options,[forecast[s] for s in GROUPS]]))
                    y,events,count = observe(fx.tools,case,local)
                    status += count
                    added = {x:v for x,v in events if x not in local}
                    check(len(added)==count,"charged")
                    local.update(added)
                    data.append((k,y,endpoints,options,forecast))
                    for s,st in states.items():
                        prior = st.w
                        st.settle(LABELS.index(y))
                        for rule,w in st.w.items():
                            summary = horizon[s][rule]
                            summary["low"] = min(summary["low"],min(w))
                            summary["high"] = max(summary["high"],max(w))
                            summary["changes"] += int(prior[rule]!=w)
                    h.update(encoded([y,count,[states[s].w for s in GROUPS]]))
                series.append(data)
                actions[tag+"/"+str(c)] = {identifier(s):{m:dict(v) for m,v in stats.items()}
                                            for s,stats in horizon.items()}
            traces[order,name] = series
            check(status==old["bills"][tag]["calls"]["fresh"],"information")
            reads[tag] = status
    return dict(prior=old["commitment"],commitment=h.hexdigest(),details=details,
                reads=reads,updates=actions),traces,known


def points(row,y):
    return sum((v-int(y==k)*Q)**2 for k,v in zip(LABELS,row,strict=True))


def assess(records,labels):
    original = [F(0)]*4
    single = [0]*4
    candidate = {(s,m):0 for s in GROUPS for m in RULES}
    largest = F(0)
    for k,y,endpoints,options,forecast in records:
        check(labels[k]==y,"feedback")
        for i in ARMS:
            single[i] += points(options[i],y)
            original[i] += loss(endpoints[i],y)
            for a,b in zip(endpoints[i],options[i],strict=True):
                largest = max(largest,abs(a-F(b,Q)))
        for s,m in candidate:
            candidate[s,m] += points(forecast[s][m],y)
    check(largest<=F(1,Q),"probability rounding")
    return len(records),original,single,candidate,largest


def panel(data,row):
    n = sum(x[0] for x in data)
    check(n==row["tasks"],"coverage")
    pure = [sum(x[2][i] for x in data) for i in ARMS]
    original = [sum(x[1][i] for x in data) for i in ARMS]
    charge = [bill(row,(i,)) for i in ARMS]
    errors = []
    for i in ARMS:
        check((original[i]*10**15)//1==row["floor"][i][i],"exact endpoint")
        err = F(pure[i],Q**2)-original[i]
        check(abs(err)<=F(4*n,Q),"loss rounding")
        errors.append(q(err))
    reports = {}
    for s in GROUPS:
        fee = bill(row,s)
        outcomes = {}
        for m in RULES:
            cost = sum(x[3][s,m] for x in data)
            gains = [F(v-cost,Q**2) for v in pure]
            net = [v-PRICE*(fee-c) for v,c in zip(gains,charge,strict=True)]
            receivers = []
            for i in ARMS:
                changes = [x[2][i]-x[3][s,m] for x in data]
                receivers.append([sum(z>0 for z in changes),sum(z==0 for z in changes),
                                  sum(z<0 for z in changes),min(changes)])
            paired = min(gains[i] for i in s)
            oracle = sum(min(x[2][i] for i in s) for x in data)
            outcomes[m] = dict(points=cost,gross=list(map(q,gains)),net=list(map(q,net)),
                               best=q(min(gains)),best_priced=q(min(net)),in_support=q(paired),
                               receiver_oracle=oracle-cost,receiver=receivers,
                               best_exact=q(min(original)-F(cost,Q**2)),
                               paid_exact=q(min(a+PRICE*(c-fee) for a,c in zip(original,charge,strict=True))-F(cost,Q**2)))
        reports[identifier(s)] = dict(bytes=fee,rules=outcomes)
    largest = max(x[4] for x in data)
    return dict(tasks=n,receivers=len(data),endpoint_points=pure,bytes=charge,
                max_error=[largest.numerator,largest.denominator],rounding=errors,supports=reports)


def score(fx,reverse,traces,known,rows):
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        side = partition(case.keys)
        if side!="mixed":
            check(not known[side]&{num for num,day in values},"excluded")
        labels[k] = y
        audit[side] += 1
        audit["status"] += len(values)
    out = {}
    for order in ORDERS:
        summaries = {n:[assess(s,labels) for s in traces[order,n]] for n in PANELS}
        for scope,names in SCOPES.items():
            key = order+"/all/"+scope
            out[key] = panel([x for n in names for x in summaries[n]],rows[key])
    return dict(audit=audit,panels=out)
