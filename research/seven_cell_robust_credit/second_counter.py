"""Predeclared Second Avenue transfer with an extra later Fremont year."""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from day_grid_source import CASES, SITES, key
from daycenter import Kernel, SLOPES, features, measured, slope_table, train
from daycenter_choose import NAME, START, TOKEN, translated
from fremont_daily import IMAGE, budget, check, engine, fingerprint, optimize, tasks, wire

HERE = Path(__file__).resolve().parent
METHODS = {"transfer":(1005,1567),"shared":(1415,1415),"keep":(0,1567),"free":(2069,1567)}


def parse(path,site,year,phase):
    check(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    lines = csv.reader(raw.decode("ascii").splitlines())
    check(next(lines) == ["date", SITES[site][1]])
    times = [datetime(year,m,1) for m in (1,5,9)]+[datetime(year+1,1,1)]
    i = "ABC".index(phase)
    lo,hi = times[i:i+2]
    seen = defaultdict(list)
    for date, value in lines:
        hour = datetime.fromisoformat(date)
        check(lo<=hour<hi and hour.minute==hour.second==hour.microsecond==0)
        seen[hour].append(value)
    data = {}
    for t,values in seen.items():
        if len(values)==1 and re.fullmatch(r"[0-9]+(?:\.0+)?",values[0]):
            y = int(Fraction(values[0]))
            if y<=10**6:
                data[t] = y
    days = defaultdict(list)
    months = set()
    groups = Counter()
    for time in sorted(data):
        lag = time - timedelta(hours=168)
        if lag not in data:
            continue
        j = time.hour + 24*int(time.weekday()>=5)
        days[time.date().isoformat()].append((time.hour,j,data[lag],data[time]))
        groups[j] += 1
        months.add(time.month)
    rows = [(day,[t[:3] for t in values],[t[3] for t in values]) for day,values in days.items()]
    n = sum(groups.values())
    complete = n>=2000 and len(groups)==48 and len(months)==4 and (phase!="B" or len(rows)>=10)
    meta = dict(bytes=len(raw), sha256=sha256(raw).hexdigest(), pairs=n, days=len(rows),
                valid=len(data), months=sorted(months), groups=[groups[i] for i in range(48)],
                duplicates=sum(len(v) for v in seen.values() if len(v)>1),
                missing=int((hi-lo)/timedelta(hours=1))-len(seen),
                invalid=sum(len(v)==1 for v in seen.values())-len(data),
                complete=complete, tasks=fingerprint(rows))
    return rows,meta


def learn(k, source, module, site, year):
    (a,ma),(b,mb) = [parse(source/(key(site,year,p)+".csv"),site,year,p) for p in "AB"]
    rec = dict(a=ma,b=mb,available=ma["complete"] and mb["complete"])
    if not rec["available"]:
        return rec
    pre,post = train(a), train(a+b)
    blocks = tasks(b)
    views = [features(part,pre) for part in blocks]
    def loss(token,i):
        return measured(views[i],[SLOPES[NAME[token]]]*48,k,True)["loss"]
    rec["fit"] = fingerprint([pre,post])
    rec["search"] = {}
    rec["policy"] = weights = slope_table(post,k)
    for label,(u,v) in METHODS.items():
        weights[label] = [u]*24+[v]*24
    for start in START:
        which,z = optimize(module,year,TOKEN[start],loss,"E")
        tr = translated(z)
        rec["search"][start] = dict(name=NAME[which],evidence=tr,bill=budget(blocks,tr["trace"]))
        weights["E_"+start] = weights[NAME[which]]
    return rec


def secure(folder, phases):
    expected = {key(site,y,p)+".csv" for site,y in CASES for p in phases}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()}==expected)


def choose(native,source,wheel):
    secure(source,"AB")
    pins = json.loads((HERE/"second_ab.json").read_bytes())
    for site,year in CASES:
        for p in "AB":
            n = key(site,year,p)
            data = (source/(n+".csv")).read_bytes()
            check(len(data)==pins[n]["bytes"] and sha256(data).hexdigest()==pins[n]["sha256"])
    k = Kernel(native)
    module = engine(wheel)
    records = {key(s,y,""):learn(k,source,module,s,y) for s,y in CASES}
    return dict(cases=records,gepa=IMAGE,calls=k.calls)


def apply(native,source,target):
    secure(source,"AB")
    secure(target,"C")
    locked = json.loads((HERE/"second_lock.json").read_bytes())
    k = Kernel(native)
    results = {}
    for site,y in CASES:
        name = key(site,y,"")
        rec = locked["cases"][name]
        if rec["available"]:
            a,ma = parse(source/(name+"A.csv"),site,y,"A")
            b,mb = parse(source/(name+"B.csv"),site,y,"B")
            check(ma == rec["a"] and mb == rec["b"])
            pre,post = train(a), train(a+b)
            check(rec["fit"] == fingerprint([pre,post]))
            weights = slope_table(post,k)
            for label,(u,v) in METHODS.items():
                weights[label] = [u]*24+[v]*24
            for start in START:
                choice = rec["search"][start]["name"]
                weights["E_"+start] = weights[choice]
            check(rec["policy"] == weights)
        c,mc = parse(target/(name+"C.csv"),site,y,"C")
        item = dict(c=mc,available=mc["complete"] and rec["available"])
        if item["available"]:
            view = features(c,post)
            scores = {n:measured(view,w,k,True) for n,w in weights.items()}
            check(len({(v["fees"],v["labels"]) for v in scores.values()})==1)
            for start in START:
                check(scores["E_"+start] == scores[rec["search"][start]["name"]])
            item["scores"] = scores
        results[name] = item
    return dict(cases=results,calls=k.calls,lock=fingerprint(locked))


if __name__=="__main__":
    native,phase,source,resource = sys.argv[1:]
    check(phase in ("ab","c"))
    run = choose if phase=="ab" else apply
    sys.stdout.buffer.write(wire(run(Path(native),Path(source),Path(resource))))
