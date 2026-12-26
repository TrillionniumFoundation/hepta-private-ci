from statistics import mean

import numpy as np

from ..direct_few.study import partition
from ..direct_few.wire import affine,calibrate,cold,distribute,ridge,terms
from ..direct_telecom.freeze import PRIMARY
from ..direct_moments.replay import delta,tick
from ..teacher_transfer.scoring import group
from ..teacher_transfer.streams import histories,target_rows
from ..model import check
from .guard import audit,fit,probabilities


SEED = 24123123
DRAWS = 20000
CONTROLS = ("task","local","affine")
TRANSFER = ("frozen","shift","affine","local_affine","guard")
BASE = ("local","task","plain","full")


def filtered(table,n,reverse,query):
    keys = sorted(table)
    support = (keys[::-1] if reverse else keys)[:n]
    history = histories({k:table[k] for k in support})
    x,y,i,keep,details = target_rows({k:table[k] for k in keys[32:-32]},set(history.tolist()))
    a,t,j = query
    check(np.array_equal(x,a[:,1:]) and np.array_equal(y,t) and np.array_equal(i,j),"identical queries")
    check(keep.any(),"empty filtered sample")
    return keep,details


def local(blocks,w=None):
    rows = []
    for x,y,ids in blocks:
        if w is None:
            rows.append(group(y,ids).mean())
        else:
            n,z = terms("affine",x,y,ids,w)
            rows.append(affine(np.asarray(z)/n))
    return np.asarray(rows)


def learn(blocks,models):
    clocks = {}
    def timed(key,fn,*args):
        t = tick()
        result = fn(*args)
        clocks[key] = delta(t,tick())
        return result
    shared,variants,bill,reports = {},{},{},{}
    shared["task"],bill["task"] = timed("task",calibrate,blocks,"task")
    shared["local"] = timed("local",local,blocks)
    shared["plain"],bill["plain"] = timed("plain",cold,blocks)
    shared["full"],bill["full"] = timed("full",ridge,blocks,321)
    check(shared["plain"] is not None,"matching funded replay")
    for name,prior in models.items():
        prefix = name+"/"
        w,pay = timed(prefix+"preload",distribute,prior[PRIMARY])
        check(bill.setdefault("preload",pay)==pay,"residency")
        current = variants[name] = dict(frozen=w)
        for kind in ("shift","affine"):
            current[kind],pay = timed(prefix+kind,calibrate,blocks,kind,w)
            check(bill.setdefault(kind,pay)==pay,"fees")
        current["local_affine"] = timed(prefix+"local_affine",local,blocks,w)
        current["guard"],pay,proof = timed(prefix+"guard",fit,blocks,w)
        check(pay==bill["task"]==bill["shift"],"equal charge")
        bill["guard"] = pay
        reports[name] = timed(prefix+"audit",audit,current["guard"],proof)
    return shared,variants,bill,reports,clocks


def contrast(diffs):
    check(diffs.shape==(50,len(CONTROLS)),"sample shape")
    draws = np.random.default_rng(SEED).integers(0,50,(DRAWS,50))
    sampled = diffs[draws].mean(axis=1)
    ci = np.quantile(sampled,[.025/36,1-.025/36],axis=0)
    return {k:dict(delta=float(z.mean()),interval=interval.tolist(),wins=int((z<0).sum()),losses=int((z>0).sum()))
            for k,z,interval in zip(CONTROLS,diffs.T,ci.T,strict=True)}


def evaluate(shared,variants,query,keep):
    a,y,ids = query
    owner = ids%8
    def record(p):
        q = np.clip(p,0.,1.)
        loss = group((q-y)**2,ids)
        return dict(brier=float(loss.mean()),hit=float(group((q>.5)==y,ids).mean()),
                    clean_brier=float(group((q[keep]-y[keep])**2,ids[keep]).mean()),
                    clean_hit=float(group((q[keep]>.5)==y[keep],ids[keep]).mean())),loss
    raw = dict(task=np.full(len(y),shared["task"][0]),local=shared["local"][owner],
               plain=a@shared["plain"],full=a@shared["full"])
    scores,losses = {},{}
    for k in BASE:
        scores[k],losses[k] = record(raw[k])
    paths,diffs = {},[]
    for name,models in variants.items():
        p = np.clip(a@models["frozen"],0.,1.)
        b,s = models["local_affine"][owner].T
        q = dict(frozen=p,shift=p+models["shift"][0],local_affine=b+s*p,
                 guard=probabilities(p,models["guard"]),affine=probabilities(p,models["affine"]))
        detail,z = {},{}
        for k in TRANSFER:
            detail[k],z[k] = record(q[k])
        paths[name] = detail
        diffs.append(np.column_stack([z["guard"]-(z[k] if k in z else losses[k]) for k in CONTROLS]))
    for method in TRANSFER:
        scores[method] = {k:mean(t[method][k] for t in paths.values()) for k in scores["task"]}
    return dict(scores=scores,paths=paths,compared=contrast(np.mean(diffs,axis=0)))


def panel(table,reverse,n,models,old):
    start = tick()
    blocks,query,summary = partition(table,reverse,n)
    keep,detail = filtered(table,n,reverse,query)
    check(detail==summary["evaluation"] and summary==old["split"],"prior sample")
    before = tick()
    base,fits,bill,proofs,cost = learn(blocks,models)
    after = tick()
    result = evaluate(base,fits,query,keep)
    end = tick()
    for k in ("frozen","affine","task","shift","plain","full"):
        reference = old["scores"][k]
        observed = result["scores"][k]
        check(all(reference[m]==observed[m] for m in ("brier","hit")),"prior score "+k)
    check(bill["plain"]==old["plain"],"previous admission")
    for k in ("preload","shift","task","affine","full"):
        check(bill[k]==old["ledger"][k],"prior charge")
    result.update(ledger=bill,certificates=proofs,split=summary)
    clocks = dict(prepare=delta(start,before),fit=delta(before,after),evaluate=delta(after,end),steps=cost)
    return result,clocks
