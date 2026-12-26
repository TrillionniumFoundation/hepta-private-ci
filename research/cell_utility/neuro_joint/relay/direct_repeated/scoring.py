"""Post-lock terminal scoring and paired task uncertainty."""
from fractions import Fraction as F
import math
import numpy as np
from .study import bit,IDS,TEACHERS,FEE,check


def price(v):
    return F(str(v)) if type(v) in (float,int) and math.isfinite(v) else None


def accounting(path,rows,leader):
    route = [rows[i][t] for t,i in enumerate(path)]
    change = [a!=b for a,b in zip((leader,*path[:-1]),path,strict=True)]
    result = {}
    for scope,start in (("all",0),("fourth",3)):
        events = route[start:]
        result[scope] = dict(solved=sum(bit(ep) for ep in events),switches=sum(change[start:]))
        for field in ("agent_cost","user_cost"):
            charges = [price(x.get(field)) for x in events]
            result[scope][field] = None if None in charges else sum(charges)
    return result


def average(items):
    names = items[0][1].keys()
    return {k:None if any(row[k] is None for _,row in items)
            else sum(w*row[k] for w,row in items) for k in names}


def per_task(tasks,runs,leader):
    records = []
    for key in sorted(tasks):
        panel = tasks[key]
        row = {}
        for name,policy in runs[key].items():
            arms = [(w,accounting(path,panel,leader)) for path,w in policy]
            row[name] = {s:average([(w,item[s]) for w,item in arms]) for s in ("all","fourth")}
        by_teacher = [row[t]["all"]["solved"] for t in TEACHERS]
        row["oracle"] = dict(task=max(by_teacher),
                             turn=sum(max(bit(panel[i][t]) for i in IDS) for t in range(4)),
                             fourth=max(bit(panel[i][3]) for i in IDS))
        records.append(row)
    return records


def totals(values,reference):
    metrics = {}
    for field in ("solved","switches","agent_cost","user_cost"):
        data = [r[field] for r in values]
        metrics[field] = sum(data) if None not in data else None
    deltas = [a["solved"]-b["solved"] for a,b in zip(values,reference,strict=True)]
    gain,fee = sum(deltas),metrics["switches"]
    check(all(r["switches"]==0 for r in reference),"leader")
    metrics.update(gain=gain,net10=gain-FEE*fee,positive=sum(d>0 for d in deltas),
                   negative=sum(d<0 for d in deltas),ties=deltas.count(0),
                   switch_price=gain/fee if fee and gain>0 else None)
    return metrics


def summarize(records):
    out = dict(tasks=len(records),policy={},ceiling={})
    for name in records[0]:
        if name=="oracle":
            continue
        out["policy"][name] = {s:totals([t[name][s] for t in records],[t["leader"][s] for t in records])
                               for s in ("all","fourth")}
    for key in ("task","turn","fourth"):
        out["ceiling"][key] = sum(t["oracle"][key] for t in records)
    out["ceiling"]["static"] = {s:max(out["policy"][name][s]["solved"] for name in TEACHERS)
                                for s in ("all","fourth")}
    return out


def bootstrap(groups,rng):
    # A complete task is the resampling unit even for the four-call score.
    names = ("primary","greedy","ignore","placebo","mixture","unkeyed")
    settings = [(name,mode) for name in names for mode in ("all","fourth")]
    count = sum(map(len,groups))
    draws = np.zeros((20000,len(settings)))
    for rows in groups:
        differences = np.asarray([[float(r[n][s]["solved"]-r["leader"][s]["solved"])
                                    for n,s in settings] for r in rows])
        index = rng.integers(len(rows),size=(20000,len(rows)))
        draws += differences[index].sum(axis=1)
    out = {}
    for i,(name,mode) in enumerate(settings):
        z = np.sort(draws[:,i]/(count*(4 if mode=="all" else 1)))
        out[name+"_"+mode] = [round(float(z[k]),8) for k in (499,19500)]
    return out
