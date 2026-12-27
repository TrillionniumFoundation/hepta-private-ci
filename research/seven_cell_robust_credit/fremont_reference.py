"""Independent reconstruction using a full hourly grid and direct calendar arithmetic."""
from collections import Counter
from datetime import datetime,timedelta
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

from deferred_check import HERE,wire
from scale_audit import check
from settle_split_check import digest

YEARS = range(2013,2025)
CAP = {"A":3,"B":5,"C":1}
SCHEDULE = ("A","B","C")
ARMS = ("selected","keep","read","train","pooled","panel","threshold")


def recorded(file):
    return json.loads((HERE/file).read_bytes())


def question(t):
    return digest(wire(["seattle-65db-xm6k-week-v1",t[0],t[1],20]))


def direct(root,year,phase):
    tag = str(year)+phase
    raw = (root/(tag+".csv")).read_bytes()
    check(recorded("fremont_source.json")[tag]=={"bytes":len(raw),"sha256":digest(raw)})
    start,end = [datetime(year+(m==13),m%12,1) for m in
                 [(1,5),(5,9),(9,13)][SCHEDULE.index(phase)]]
    hours = int((end-start)/timedelta(hours=1))
    grid = [None]*hours
    seen = Counter()
    header,*rows = raw.decode("ascii").splitlines()
    check(header.replace('"','')=="date,fremont_bridge")
    for row in rows:
        stamp,value = row.replace('"','').split(",")
        instant = datetime.strptime(stamp,"%Y-%m-%dT%H:%M:%S.%f")
        i = int((instant-start)/timedelta(hours=1))
        check(0<=i<hours and start+timedelta(hours=i)==instant)
        seen[i] += 1
        grid[i] = None
        if seen[i]==1 and re.fullmatch(r"[0-9]+(?:\.0+)?",value):
            y = int(Fraction(value))
            if y<=1000000:
                grid[i] = y
    groups = [[] for _ in range(8)]
    values = []
    for i,y in enumerate(grid):
        if y is None:
            continue
        instant = start+timedelta(hours=i)
        values.append([str(instant).replace(" ","T"),y])
        if i<168 or grid[i-168] is None:
            continue
        g = int(instant.isoweekday()>5)*4+i%24//6
        groups[g].append((instant.strftime("%Y-%m-%dT%H"),grid[i-168],y))
    copies = sum(c for c in seen.values() if c>=2)
    counts = [len(g) for g in groups]
    rep = dict(rows=len(rows),duplicated_rows=copies,absent_hours=hours-len(seen),
               invalid_singletons=len(rows)-copies-len(values),valid_hours=len(values),
               digest=digest(wire(values)),pairs=counts,hia=2*sum(counts))
    mode = f"fremont{year}"
    meta = recorded("fremont_b.json" if phase=="B" else "fremont_ac.json")["entries"][mode]
    check(not meta["missing"] and rep==meta["parts"][phase])
    n = CAP[phase]
    picks = [[g[int(Fraction(j,2*n)*len(g))] for j in range(1,2*n,2)] for g in groups]
    return groups,picks


def source(root,year,role):
    check(role in ("B","AC","ABC") and year in YEARS)
    mode = f"fremont{year}"
    sets = {p:direct(root,year,p) for p in role}
    table = {p:sets[p][1] for p in role}
    rows = []
    for i in range(8):
        rows.append([question(t) if t is not None else None for p in SCHEDULE
                     for t in (table[p][i] if p in table else [None]*CAP[p])])
    check(len({v for r in rows for v in r if v is not None})==8*sum(CAP[p] for p in role))
    if role=="ABC":
        check(digest(wire(rows))==recorded("fremont_join.json")[mode])
    else:
        meta = recorded("fremont_"+role.lower()+".json")["entries"][mode]
        check(digest(wire(rows))==meta["assignment"])
    if "B" in role:
        public = wire([mode,[v[3:8] for v in rows]])
        check(digest(public)==recorded("fremont_b.json")["entries"][mode]["public"])
    return rows,table,sets["C"][0] if "C" in sets else None


def amount(t):
    return abs(t[1]-t[2])


def decision(a,b):
    positive = [int(amount(t)>20) for t in a+b]
    candidate = int(sum(positive[:3])>=2)
    margin = candidate*(2*sum(positive[3:])-5)
    sequence = [t[1] for t in a+b]
    _,back = min((sum(int(x>z)!=u for x,u in zip(sequence,positive,strict=True)),-z)
                 for z in [-1,*sequence])
    rule = dict(selected=int(margin>2),keep=0,read=1,train=candidate,
                pooled=int(sum(positive)>=5),panel=int(sum(positive[3:])>=3),threshold=-back)
    return rule,margin


def score(q,rule):
    d = amount(q)
    return {k:[int(a==(d>20)),20 if a else d,a] for k,value in rule.items()
            for a in [int(q[1]>value) if k=="threshold" else value]}


def aggregate(views):
    return {k:[sum(t) for t in zip(*(v[k] for v in views),strict=True)] for k in ARMS}


def classify(rule,probe,whole):
    check(probe["selected"]==probe["read" if rule["selected"] else "keep"])
    if not rule["train"]:
        return "identical"
    follow = whole["read"][0]-whole["keep"][0]
    s = probe["keep"][1]-probe["read"][1]
    d = 1 if rule["selected"] else -1
    name = "adopt" if d==1 else "hold"
    if s==0:
        return name+"_loss_tie"
    good = "good" if s*d>0 else "wrong"
    period = "tie" if not follow else "good" if follow*d>0 else "wrong"
    return f"{name}_{good}_{period}"


def assess(root,year):
    ids,table,all_c = source(root,year,"ABC")
    cases = []
    for slot,(a,b,c,period) in enumerate(zip(table["A"],table["B"],table["C"],all_c,strict=True)):
        rule,margin = decision(a,b)
        probe = score(c[0],rule)
        entire = aggregate([score(t,rule) for t in period])
        kind = classify(rule,probe,entire)
        cases.append(dict(slot=slot,length=len(period),proposed=rule["train"],margin=margin,
                          adopted=rule["selected"],kind=kind,probe=probe,whole=entire))
    return dict(year=year,assignment=digest(wire(ids)),cases=cases)


if __name__=="__main__":
    root,role = sys.argv[1:]
    print(json.dumps({y:digest(wire(source(Path(root),y,role)[0])) for y in YEARS},sort_keys=True,indent=2))
