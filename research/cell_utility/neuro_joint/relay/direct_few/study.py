from statistics import mean

import numpy as np

from ..direct_telecom.freeze import PRIMARY
from ..direct_moments.replay import tick,delta
from ..teacher_transfer.scoring import group
from ..teacher_transfer.streams import histories,interleave,target_rows
from ..model import check
from .wire import calibrate,cold,distribute,ridge


BUDGETS = (8,16,32)
SUPPORT = 32
SEED = 24123119
DRAWS = 20000
CONTROLS = ("frozen","task","full")
TRANSFER = ("frozen","shift","flipped","affine")


def partition(table,reverse,n):
    keys = sorted(table)
    check(len(keys)==114 and n in BUDGETS,"task roster")
    middle = keys[32:-32]
    support = (keys[::-1] if reverse else keys)[:n]
    check(len(middle)==50 and set(middle).isdisjoint(support),"overlap")
    train = {k:table[k] for k in support}
    test = {k:table[k] for k in middle}
    blocks = [[] for _ in range(8)]
    counts = []
    for i,k in enumerate(support):
        items = interleave(train[k])
        counts.append(len(items))
        blocks[i%8].extend((x,y,i) for x,y in items[:SUPPORT])
    arrays = []
    for rows in blocks:
        check(0<len(rows)<=512,"endpoint size")
        x,y,i = zip(*rows,strict=True)
        arrays.append((np.stack(x),np.array(y,"<f4"),np.array(i)))
    check(sum(len(np.unique(ids)) for x,y,ids in arrays)==n,"support coverage")
    x,y,ids,_,evaluation = target_rows(test,set(histories(train).tolist()))
    check(evaluation["eligible_tasks"]==50,"empty target")
    labels,indices = (np.concatenate(v) for v in zip(*(b[1:] for b in arrays),strict=True))
    split = dict(used=len(labels),available=sum(counts),support=n,
                 calls=int(labels.sum()),rate=float(group(labels,indices).mean()),
                 owner=[len(t) for t in blocks],evaluation=evaluation,query_rate=float(group(y,ids).mean()))
    return arrays,(np.c_[np.ones(len(x)),x],y,ids),split


def fitted(blocks,models):
    clocks = {}
    def timed(label,fn,*args):
        t = tick()
        state,cost = fn(*args)
        clocks[label] = delta(t,tick())
        return state,cost
    ledger = {}
    base = {}
    for method in ("task","event"):
        base[method],ledger[method] = timed(method,calibrate,blocks,method)
    for method,width in (("full",321),("history",17)):
        base[method],ledger[method] = timed(method,ridge,blocks,width)
    single,admission = timed("plain",cold,blocks)
    if single is not None:
        base["plain"] = single
    check(ledger["full"]["upload"]==ledger["history"]["upload"]==admission["credit"],"row credits")
    paths = {}
    y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
    a = np.concatenate([np.c_[np.ones(len(x)),x] for x,_,_ in blocks])
    def objective(q):
        return float(group((q-y)**2,ids).mean())
    audit = {}
    for name,states in models.items():
        key = name+"/"
        state,cost = timed(key+"preload",distribute,states[PRIMARY])
        check(ledger.setdefault("preload",cost)==cost,"same install")
        paths[name] = record = dict(frozen=state)
        for method in TRANSFER[1:]:
            record[method],cost = timed(key+method,calibrate,blocks,method,state)
            check(ledger.setdefault(method,cost)==cost,"same fees")
        t = tick()
        p = np.clip(a@state,0.,1.)
        b,s = record["affine"]
        losses = dict(affine=objective(b+s*p),shift=objective(p+record["shift"][0]),
                      task=objective(base["task"][0]))
        for arm in ("shift","task"):
            check(losses["affine"]<=losses[arm]+1.e-7,"affine projection")
        audit[name] = dict(losses=losses,slope=float(s),intercept=float(b),shift=float(record["shift"][0]))
        clocks[key+"audit"] = delta(t,tick())
    check(ledger["shift"]==ledger["task"]==ledger["event"]==ledger["flipped"],"same scalar cost")
    return base,paths,ledger,admission,audit,clocks


def metrics(p,y,ids):
    q = np.clip(p,0.,1.)
    loss = group((q-y)**2,ids)
    return dict(brier=float(loss.mean()),hit=float(group((q>.5)==y,ids).mean()),
                calls=float(group(q>.5,ids).mean())),loss


def compare(diffs):
    check(diffs.shape==(50,len(CONTROLS)),"grouped differences")
    draw = np.random.default_rng(SEED).integers(0,len(diffs),(DRAWS,len(diffs)))
    changes = diffs[draw].mean(axis=1)
    lo,hi = np.quantile(changes,[.025/36,1-.025/36],axis=0)
    return {k:dict(delta=float(d.mean()),interval=[float(l),float(h)],wins=int((d<0).sum()),
                   losses=int((d>0).sum())) for k,d,l,h in zip(CONTROLS,diffs.T,lo,hi,strict=True)}


def evaluate(base,paths,query):
    a,y,ids = query
    metrics_by_arm,loss = {},{}
    for name,w in dict(base,constant=np.array([.5])).items():
        metrics_by_arm[name],loss[name] = metrics(a[:,:len(w)]@w,y,ids)
    values,scores = {},[]
    for name,state in paths.items():
        prediction = np.clip(a@state["frozen"],0.,1.)
        b,s = state["affine"]
        raw = dict(frozen=prediction,shift=prediction+state["shift"][0],
                   flipped=prediction+state["flipped"][0],affine=b+s*prediction)
        data = values[name] = {}
        losses = {}
        for arm,p in raw.items():
            data[arm],losses[arm] = metrics(p,y,ids)
        scores.append(np.column_stack([losses["shift"]-(losses[k] if k in losses else loss[k]) for k in CONTROLS]))
    for method in TRANSFER:
        metrics_by_arm[method] = {key:mean(v[method][key] for v in values.values())
                                  for key in ("brier","hit","calls")}
    return dict(scores=metrics_by_arm,detail=values,contrasts=compare(np.mean(scores,axis=0)))


def panel(table,reverse,n,models):
    t = tick()
    blocks,query,metadata = partition(table,reverse,n)
    t1 = tick()
    base,paths,ledger,status,audit,timings = fitted(blocks,models)
    t2 = tick()
    result = evaluate(base,paths,query)
    t3 = tick()
    result.update(split=metadata,ledger=ledger,plain=status,training=audit)
    return result,dict(setup=delta(t,t1),fit=delta(t1,t2),evaluate=delta(t2,t3),details=timings)
