"""Independent time-grid and rank replay. No trigger, actor or selection side effects."""
from collections import Counter,defaultdict
import csv
from datetime import datetime,timedelta
from fractions import Fraction as F
import io
import json
from pathlib import Path
from statistics import median_low
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from calendar_fit import memory
from calendar_method import fit
from calendar_source import SITES
from day_transfer import context
from deferred_check import wire
from fremont_reference import recorded
from hour_search import NAMES,recover
from scale_audit import check
from settle_split_check import digest


def grid(p,site,year,reference):
    raw = p.read_bytes()
    check(digest(raw)==reference["sha256"] and len(raw)==reference["size"])
    data = defaultdict(list)
    for row in csv.DictReader(io.StringIO(raw.decode("ascii"))):
        t = datetime.fromisoformat(row["date"])
        check(t.year==year and 9<=t.month<=12 and row["id"]==site)
        data[t].append((row["counts"],row["status"]))
    values = {}
    for k in range(122*24):
        t = datetime(year,9,1)+timedelta(hours=k)
        a = []
        for j in range(4):
            x = data.get(t+timedelta(minutes=15*j),())
            if len(x)!=1 or x[0][1] not in ("0","4","8","16"):
                continue
            v,_,z = x[0][0].partition(".")
            if v.isdecimal() and not z.strip("0"):
                a.append(int(v))
        if len(a)==4 and sum(a)<=10**6:
            values[k] = sum(a)
    seq = [[(datetime(year,9,1)+timedelta(hours=k)).strftime("%Y-%m-%dT%H"),values[k-168],v]
           for k,v in values.items() if k-168 in values]
    check(len(values)==reference["hours"] and len(seq)==sum(reference["pairs"]))
    return seq


def baseline(request):
    history = {}
    raw,anchor,wide = [],[],[]
    for stamp,x in request:
        t = datetime.fromisoformat(stamp)
        past = [history[t-timedelta(days=i)] for i in range(1,29) if t-timedelta(days=i) in history
                and ((t-timedelta(days=i)).weekday()<5)==(t.weekday()<5)]
        b = (sum(abs(x-z) for z in past)*4096+16384*(x+20))//(len(past)+16)
        surprise = abs(x-median_low(past or [x]))
        raw.append(b)
        anchor.append(min(4096000000,b+512*surprise))
        wide.append(min(4096000000,b+1024*surprise))
        history[t] = x
    return dict(X=[v for _,v in request],A16=raw,M8=anchor,M4=wide)


def rank(request,scores):
    indices = defaultdict(list)
    for i,(s,x) in enumerate(request):
        indices[s[:10]].append(i)
    out = []
    for items in indices.values():
        top = sorted(items,key=lambda i:(-int(scores[i]),i))
        out.extend(top[:len(items)//4])
    return sorted(out)


def restore(request,stage,mem):
    scores = baseline(request)
    _,anchor,x,_ = context(request)
    check(np.array_equal(scores["M8"],anchor))
    matrix = np.rint(x*1024).astype(np.int64)
    for name,rec in stage["models"].items():
        code = rec["code"]
        b = fit(code,mem)
        check(digest(wire(b.tolist()))==rec["model"])
        correction = np.zeros(len(anchor),np.int64)
        for j,v in enumerate(b):
            correction += v*matrix[:,j]
        correction = correction.clip(-2147483648000000,2147483648000000)
        delta = (correction*code[3]+262144)//524288
        scores[name] = (anchor+delta).clip(0,4096000000)
    return {name:rank(request,score) for name,score in scores.items()}


def choose(data,stage):
    follow = {}
    for tag in ("H","E"):
        a = data["search"][tag]
        info = a["info"]
        trace = []
        for name,ix in info["call_order"]:
            v = data["partial"][tag+str(NAMES.index(name))]
            trace.append([name,ix,[v[i] for i in ix]])
        check(info["trace"]==digest(wire(trace)))
        order,scores = recover("X",trace,info["moves"])
        check(order==info["accepted"] and info["calls"]==60+4*len(order))
        old = scores["X"]
        e = min(order,key=lambda k:sum(scores[k][6:]))
        check(e==info["best"] and a["gepa"]==NAMES.index(e))
        keep = []
        for name in order:
            q = [r-s for r,s in zip(old,scores[name],strict=True)]
            if min(sum(q[:6]),sum(q[6:]))<=0 or sum(z>0 for z in q)<5:
                continue
            low = min(F(sum(q[:6]),max(1,sum(old[:6]))),F(sum(q[6:]),max(1,sum(old[6:]))))
            keep.append((low,sum(q),name))
        h = max(keep,key=lambda r:r[:2])[2] if keep else "X"
        check(a["H"]==NAMES.index(h))
        follow[tag] = NAMES.index(h if tag=="H" else e)
    follow["B"] = stage["B"]["loss"].index(min(stage["B"]["loss"]))
    follow["random"] = 1+int(digest(wire(["calendar-f6484b50-random",data["year"]])),16)%5
    check(data["index"]==follow)
    for line,i in follow.items():
        check(data["next"][line]==stage["models"][line+str(i)]["code"])
    check(data["next"]["parent"]==stage["incoming"]["H"])
    pos = data["search"]["H"]["gepa"]
    check(data["next"]["local"]==stage["models"]["H"+str(pos)]["code"])


def review(year,original,trial):
    stage,data,reference = [recorded(f"calendar_{k}{year}.json") for k in ("stage","release","c")]
    job = trial/str(year)/"job"
    audit = {}
    for key,part in (("choices","choices"),("shown","shown"),("sealed","sealed")):
        blob = (job/part).read_bytes()
        check(data[key]==digest(blob))
        audit[key] = json.loads(blob)
    program = audit["choices"]
    check(data["stage"]==digest(wire(stage))==program["stage"])
    check(data["observed"]==digest(wire(reference)))
    current = program["actions"]
    mem,age = memory(year,original,trial)
    check(stage["inputs"]==age)
    seq = {}
    for site in SITES:
        key = f"{site}_{year}"
        name = key+"C"
        items = grid(trial/str(year)/"C"/(name+".csv"),site,year,reference[name])
        slots = {(datetime.fromisoformat(t).weekday()>=5,int(t[11:])//6) for t,x,y in items}
        if key not in stage["missing"] and len(slots)==8:
            seq[key] = items
        else:
            check(key in data["missing"])
    check(sorted(seq)==sorted(data["sites"])==sorted(audit["shown"]["requests"]))
    dates = sorted({t[:10] for rows in seq.values() for t,x,y in rows})
    times = {d:((j+1)*10-1)//len(dates) for j,d in enumerate(dates)}
    bill = {tag:[0]*10 for tag in current}
    votes = Counter()
    for key,items in seq.items():
        request = [[t,x] for t,x,y in items]
        cost = [abs(x-y) for t,x,y in items]
        check(request==audit["shown"]["requests"][key] and cost==audit["sealed"]["answer"][key])
        expected = restore(request,stage,mem)
        check(set(current)==set(expected)|{"boost"})
        v = data["sites"][key]
        check(v["hours"]==len(request))
        day = Counter(t[:10] for t,x in request)
        for tag,acts in current.items():
            chosen = set(acts[key])
            if tag!="boost":
                check(expected[tag]==acts[key])
                votes["ranks"] += len(request)
            check(acts[key]==sorted(chosen) and all(0<=j<len(request) for j in chosen))
            paid = Counter(request[j][0][:10] for j in chosen)
            check(all(paid[d]==day[d]//4 for d in day))
            total = sum(cost)+20*len(chosen)-sum(cost[i] for i in chosen)
            hits = sum(x<=20 for x in cost)+sum(1 if cost[j]>20 else -1 for j in chosen)
            check([total,hits,len(chosen)]==v["scores"][tag])
            check(len(chosen-set(current["H0"][key]))==v["replaced"][tag])
            for j,(s,x) in enumerate(request):
                bill[tag][times[s[:10]]] += 20 if j in chosen else cost[j]
            votes["scores"] += len(request)
            votes["paid"] += len(chosen)
    check(data["partial"]==bill)
    choose(data,stage)
    return dict(year=year,units=dict(votes),choices=data["choices"],release=digest(wire(data)))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(review(int(sys.argv[1]),*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
