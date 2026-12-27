"""Rebuild actions from the archived CSV, a dense 15-minute clock and order statistics."""
from bisect import bisect_right
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from decimal import Decimal
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import recorded
from grow_review import example,lower
from scale_audit import check
from settle_split_check import digest


IDS = [100009426,100009427,100009428,100010017,100010022]
MENU = ["M8","reserve","R","T","percentile","local"]
NAMES = ["X","A16","A8","A4","D4","S8"]


def dense(folder,manifest,key,letter):
    site,y = map(int,key.split("_"))
    tag = key+letter
    raw = (folder/(tag+".csv")).read_bytes()
    header,*lines = raw.decode("ascii").replace('"',"").splitlines()
    check(header=="id,date,counts,status")
    i = "ABC".index(letter)
    lo = datetime(y,1+i*4,1)
    hi = datetime(y,5+i*4,1) if i<2 else datetime(y+1,1,1)
    size = (hi-lo).days*96
    slots = [[] for _ in range(size)]
    flags = Counter()
    for s,d,x,k in (line.split(",") for line in lines):
        stamp = datetime.strptime(d,"%Y-%m-%dT%H:%M:%S.%f")
        a = int((stamp-lo)/timedelta(minutes=15))
        check(site==int(s) and lo+timedelta(minutes=15*a)==stamp and 0<=a<size)
        flags[k] += 1
        value = None
        if x and k in {"0","4","8","16"}:
            v = Decimal(x)
            if 0<=v==int(v):
                value = int(v)
        slots[a].append((value,k=="0"))
    ok = [row[0] if len(row)==1 and row[0][0] is not None else None for row in slots]
    series,clean = {},set()
    for j in range(0,size,4):
        chunk = ok[j:j+4]
        if None not in chunk:
            total = sum(x for x,u in chunk)
            if total<=10**6:
                series[j] = total
                if all(u for x,u in chunk):
                    clean.add(j)
    data,origin,parts = {},[],[[] for _ in range(8)]
    for a,y in series.items():
        b = a-672
        if b in series:
            stamp = lo+timedelta(minutes=15*a)
            g = stamp.hour//6+(0 if stamp.weekday()<5 else 4)
            row = (stamp.strftime("%Y-%m-%dT%H"),series[b],y)
            if b in clean and a in clean:
                origin.append(len(data))
            parts[g].append(row)
            data[stamp] = (g,row)
    check(dict(rows=len(lines),size=len(raw),sha256=digest(raw),duplicates=sum(len(r) for r in slots if len(r)>1),
               missing=slots.count([]),valid_quarters=size-ok.count(None),source=flags,hours=len(series),
               pairs=list(map(len,parts)),raw_pairs=len(origin),tasks=digest(wire(parts)))==manifest[tag])
    return data,origin,parts


def passed(groups,count):
    return all(len(g)>=count for g in groups)


def chosen(rows,n,cut):
    errors = [abs(y-x) for _,x,y in rows]
    ids = [int((2*j+1)*len(rows)/(2*n)) for j in range(n)]
    return sum(errors[j]>=21 for j in ids)>=cut


def features(rows):
    return np.array([[x,r/4096,m/4096,*flags] for s,x,y,r,m,flags,g,d in rows],np.float64)


def predicted(fit,rows):
    return np.rint(fit.predict(features(rows))*10**6).astype(np.int64).tolist()


def learn(rows):
    return HistGradientBoostingRegressor(max_iter=32,max_leaf_nodes=7,min_samples_leaf=32,
                l2_regularization=1.0,early_stopping=False,random_state=0,learning_rate=.1,
                loss="squared_error").fit(features(rows),np.array([r[2] for r in rows],np.float64))


def m8(row):
    return min(4096000000,row[3]+row[4]//8)


def ordering(panel,calibration):
    dates = defaultdict(lambda:defaultdict(list))
    costs = {}
    valid = {}
    for k,rows in panel.items():
        f,sorted_b = calibration[k]
        for row in rows:
            t = row[0]
            key = (k,t)
            costs[key] = row[2]
            a = m8(row)
            quant = 1000000*bisect_right(sorted_b,a)//len(sorted_b)
            valid[key] = f[row[6]]
            dates[t[:10]][k].append((key,a,quant))
    returns = {k:set() for k in ["old",*MENU]}
    returns["old"] = {key for key,v in valid.items() if v}
    used = defaultdict(Counter)
    for d,places in sorted(dates.items()):
        count = {k:sum(valid[q[0]] for q in series) for k,series in places.items()}
        volume = sum(count.values())
        ranked = lambda v:(-v[1],v[0])
        pct = lambda v:(-v[2],-v[1],v[0])
        for arm in MENU:
            free = {}
            reserved = []
            high = []
            for k,series in places.items():
                top = sorted(series,key=ranked)
                retain = count[k] if arm=="local" else 3*count[k]//4 if arm in ("R","reserve") else 0
                reserved.extend(top[:retain])
                free.update({v[0]:v for v in top[retain:]})
                limit = {"R":4,"T":1}.get(arm,0)
                if not retain and used[arm][k]<limit and top[0][2]>=900000:
                    high.append(top[0])
            additions = sorted(high,key=pct)[:volume-len(reserved)]
            for q in additions:
                del free[q[0]]
            result = reserved+additions+sorted(free.values(),key=pct if arm=="percentile" else ranked)[:volume-len(reserved)-len(additions)]
            keys = {q[0] for q in result}
            check(len(keys)==volume)
            used[arm].update(k for k,t in keys)
            returns[arm].update(keys)
    return returns,costs


def verify_selector(key,table,panel,calibration):
    plans,losses = ordering(panel,calibration)
    days = sorted({t[:10] for k,t in losses})
    parts = {d:i for i in range(10) for d in days[len(days)*i//10:len(days)*(i+1)//10]}
    sizes = [0]*10
    paid = [0]*10
    measures = [[0]*10 for _ in NAMES]
    for z,loss in losses.items():
        i = parts[z[1][:10]]
        sizes[i] += 1
        paid[i] += z in plans["old"]
        for j,name in enumerate(MENU):
            measures[j][i] += 20 if z in plans[name] else loss
    check(sizes==table["parts"] and paid==table["caps"] and measures==table["loss"])
    check({k:digest(wire(sorted(plans[k]))) for k in MENU}==table["mask"])
    terms = Counter()
    for origin in ("M8","R"):
        report = table["search"][origin]
        track = iter(report["call_order"])
        transcript = []
        def take(label,start,stop):
            name,ids = next(track)
            check(name==label and sorted(ids)==list(range(start,stop)))
            seq = measures[NAMES.index(name)]
            transcript.append([name,ids,[seq[i] for i in ids]])
            return sum(seq[start:stop])
        first = NAMES[MENU.index(origin)]
        shortlist = [first]
        tested = {first}
        valid = [take(first,6,10)]
        for parent,new in report["moves"]:
            check(parent in shortlist and new not in tested)
            base = take(parent,0,6)
            prev = measures[NAMES.index(parent)]
            step = 1 if sum(prev[:6:2])>=sum(prev[1:6:2]) else -1
            order = [NAMES[(NAMES.index(parent)+i*step)%6] for i in range(1,6)]
            check(new==next(k for k in order if k not in tested))
            tested.add(new)
            if take(new,0,6)<base:
                valid.append(take(new,6,10))
                shortlist.append(new)
        check(len(tested)==6 and next(track,None) is None and digest(wire(transcript))==report["trace"])
        check(shortlist==report["accepted"] and report["best"]==shortlist[valid.index(min(valid))])
        check(MENU[NAMES.index(report["best"])]==report["policy"])
        for name,items in (("calls",[1]*10),("ranked",sizes),("reads",paid)):
            number = sum(items[a] for _,idx in report["call_order"] for a in idx)
            check(number==report[name])
            terms[origin+"_"+name] += number
    return terms


def training(inputs,model):
    ref = recorded("metro_ab.json")
    check(model["source"]==digest(wire(ref)))
    metadata,calibration,trees,missing = {},{},{},{}
    terms = Counter()
    for year in range(2016,2026):
        samples = {}
        for site in IDS:
            k = f"{site}_{year}"
            _,_,a = dense(inputs,ref,k,"A")
            bdata,_,b = dense(inputs,ref,k,"B")
            why = [q for q in ("A","B","dates") if {"A":not passed(a,3),"B":not passed(b,5),
                   "dates":len({t.date() for t in bdata})<10}[q]]
            if why:
                missing[k] = why
                continue
            use = [int(chosen(ga,3,2) and chosen(gb,5,4)) for ga,gb in zip(a,b,strict=True)]
            cut = lower([r[1] for g,r in bdata.values() if r[1]>0] or [0])
            sample = example(bdata,cut)
            distribution = sorted(map(m8,sample))
            tree = learn(sample)
            metadata[k] = dict(flags=use,cut=cut,count=len(sample),quantiles=digest(wire(distribution)),
                              tree=digest(wire(predicted(tree,sample))))
            trees[k] = tree
            calibration[k] = use,distribution
            samples[k] = sample
            terms["fit_positions"] += len(sample)
        table = model["years"][str(year)]
        if samples:
            terms.update(verify_selector(year,table,samples,calibration))
        else:
            check(table is None)
    check(missing==model["missing"] and metadata==model["sites"])
    return trees,calibration,terms


if __name__=="__main__":
    info = recorded("metro_fitted.json")
    with threadpool_limits(limits=1):
        trees,calibration,counts = training(Path(sys.argv[1]),info)
    print(json.dumps(dict(verified=digest(wire(info)),terms=counts,models=len(trees)),indent=2,sort_keys=True))
