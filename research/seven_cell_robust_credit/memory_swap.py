"""Hold fitted trees fixed. Permute old calendar days while preserving day class and hour."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from london_index import sample,from_time
from memory_context import features
from memory_dev import matrix
from meter_source import HERE,check
from weekly_data import build
from weekly_enrich import fitted,values
from weekly_rank import priority

HEADS = ("old","median","wrong_day","slow","mixed","phase")
SHIFTS = list(product(range(5),range(2)))


def tables(weekday):
    groups = [np.flatnonzero(((weekday+np.arange(7))%7<5)==mask) for mask in (True,False)]
    order = []
    for a,b in SHIFTS:
        index = np.arange(7)
        for slots,k in zip(groups,(a,b),strict=True):
            index[slots] = np.roll(slots,k)
        check(sorted(index)==list(range(7)),"cycle")
        order.append(index)
    return order


def prepare(data,models,weekday):
    order = tables(weekday)
    designs = {name:[] for name in HEADS}
    base,prices,truth = [],[],[]
    for col,rows in data.items():
        m = models[col]
        price = m["p"]
        memories = [[] for _ in order]
        for offset in range(0,140,28):
            window = rows[offset:offset+28]
            values = [x for _,x,_ in window]
            base.append([int(x>m["shared"]["cut"]) for x in values])
            prices.append(price)
            truth.append([abs(x-y) for _,x,y in window])
            week = np.asarray(values).reshape(7,4)
            sets = []
            for past,permutation in zip(memories,order,strict=True):
                sets.append(features(values,past,price,weekday))
                past.append(week[permutation].ravel().tolist())
            for name in HEADS:
                designs[name].append(np.stack([v[name] for v in sets]))
    x = {name:np.stack(parts) for name,parts in designs.items()}
    check(np.all(x["phase"]==x["phase"][:,:1]),"day-class quantiles")
    check(all(np.all(rows[::5]==rows[::5,:1]) for rows in x.values()),"stage reset")
    return x,np.asarray(base),np.asarray(prices)[:,None],np.asarray(truth)


def compare(rows,reg,old,p,err,reference):
    n,r,width,d = rows.shape
    predicted = values("extra_direct",reg,rows.reshape(-1,d)).reshape(n,r,width)
    quota = old.sum(axis=1,keepdims=True)
    denom = 28*p+err.sum(axis=1,keepdims=True)
    summary = []
    canonical = None
    for s in range(r):
        bits = priority(predicted[:,s],old)>=28-quota
        check(np.array_equal(bits.sum(axis=1,keepdims=True),quota),"demand")
        cost = np.where(bits,p,err).sum(axis=1,keepdims=True)
        losses = (cost*1000000//denom).ravel()
        hits = (bits==(err>p)).sum(axis=1)
        if s==0:
            canonical = bits
            check(sha256(bits.astype("u1").tobytes()).hexdigest()==reference["actions"],"exact replay")
            check(int(losses.sum())==reference["loss"] and int(hits.sum())==reference["hits"],"score")
        switches = (bits&~canonical).sum(axis=1)
        check(np.all(switches[::5]==0),"no data before first week")
        def totals(v):
            return v.reshape(-1,5).sum(axis=0).tolist()
        summary.append(dict(loss=totals(losses),hits=totals(hits),swaps=totals(switches)))
    return summary


def evaluate(folder,w):
    check(w in range(4),"disclosed data")
    reference = json.loads((HERE/f"memory_dev{w}.json").read_bytes())
    first = from_time(w).date()
    pieces = []
    for g in range(10):
        a,b,c = [sample(folder,w,g,k) for k in ("A","B","C")]
        _,y,models = build([a,b],first)
        trained = matrix([(a,7),(b,42)],models,first)
        query,old,p,err = prepare(c,models,first.weekday())
        answers = {}
        for key in HEADS:
            reg = fitted("extra_direct",trained[key],y,32150+g)
            answers[key] = compare(query[key],reg,old,p,err,reference["groups"][g][key])
        pieces.append(answers)
    tables = {}
    record = sha256()
    for head in HEADS:
        table = {}
        for key in ("loss","hits","swaps"):
            col = np.array([[entry[key] for entry in group[head]] for group in pieces],dtype="<i8")
            record.update(col.tobytes())
            table[key] = col.sum(axis=0).tolist()
        tables[head] = table
    return dict(wave=w,shifts=SHIFTS,table=tables,commitment=record.hexdigest())


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]),int(sys.argv[2])),
                     sort_keys=True,separators=(",",":")))
