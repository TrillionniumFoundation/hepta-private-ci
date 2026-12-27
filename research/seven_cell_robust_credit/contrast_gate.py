"""Native decision step. Its private working directory contains no C result files."""
from hashlib import sha256
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest

PIN = "d95e00407664a58753c64039ea999d25e7cbc0acf3ba41f6c7ef1e22dae67d2c"
LABELS = ("retention","coverage")
MENU = tuple(f"{v}{j}x{n}" for v,j,n in product("SFM",range(2),(1,2,10)))
M = 37_000_000
WIDE = 18*M
MAX = 2**64-1


def forecast(x,y,p,k):
    return WIDE+(18*(x+y),36*y,2*p,54*y-18*x)[k]


def tests(ops):
    trace = sha256()
    count = 0
    for key,limits in [("context_key",(M,M,WIDE,3)),("pair_risk",(4*WIDE,4*WIDE,M,M))]:
        fn = ops[key]
        for args in product(*[(0,1,t-1,t,t+1,MAX) for t in limits]):
            x,y,p,k = args
            if any(a>b for a,b in zip(args,limits,strict=True)):
                expected = MAX
            elif key=="context_key":
                expected = forecast(x,y,p,k)
            else:
                expected = (x-y-36*(p-k))**2
            result = fn(*args)
            check(result==expected,"HIA limit")
            trace.update(result.to_bytes(8,"little"))
            count += 1
    return count,trace.hexdigest()


def unpack(label,w):
    a,b = [HERE/f"group_{k}_{label}{w}.json" for k in ("credit","complete")]
    owner,completion = [json.loads(f.read_bytes()) for f in (a,b)]
    check(completion["parent"]==digest(a),"parent")
    for v in (owner,completion):
        check(v["wave"]==w and v["label"]==label and len(v["groups"])==10,"panel")
    rows = []
    for original,extra in zip(owner["groups"],completion["groups"],strict=True):
        early = original["early"]
        late = original["tail"]
        check(set(late).isdisjoint(extra["added"]),"disjoint")
        late = dict(late,**extra["added"])
        check(set(early)==set(MENU)==set(late),"candidates")
        weeks = {k:(*early[k],late[k]) for k in MENU}
        check(all(len(q)==3 and all(type(x)==int and 0<=x<=M for x in q) for q in weeks.values()),
              "weekly losses")
        check(original["best"] in MENU,"engine")
        rows.append((original["best"],weeks))
    return rows,[digest(a),digest(b)]


def decide(label,w,native):
    rows,links = unpack(label,w)
    sums = [{k:sum(sum(q[k][t:t+2]) for _,q in rows) for k in MENU} for t in (0,1)]
    trace = sha256()
    keys = risks = 0
    decisions = []
    for winner,local in rows:
        metrics = []
        choices = []
        for rule in range(4):
            scores = []
            for t in (0,1):
                point = {}
                for k in MENU:
                    x,y = local[k][t:t+2]
                    p = sums[t][k]-x-y
                    v = native["context_key"](x,y,p,rule)
                    check(v==forecast(x,y,p,rule),"forecast")
                    point[k] = v
                    trace.update(v.to_bytes(8,"little"))
                    keys += 1
                scores.append(point)
            prior,current = scores
            err = {k:prior[k]-WIDE-36*local[k][2] for k in MENU}
            pairs = 0
            for a,b in combinations(MENU,2):
                cost = native["pair_risk"](prior[a],prior[b],local[a][2],local[b][2])
                check(cost==(err[a]-err[b])**2,"pair")
                trace.update(cost.to_bytes(8,"little"))
                risks += 1
                pairs += cost
            raw = sum(v*v for v in err.values())
            check(pairs==18*raw-sum(err.values())**2,"identity")
            metrics.append([pairs,raw,sum(map(abs,err.values()))])
            choices.append(min(MENU,key=lambda a:(current[a],a!=winner,MENU.index(a))))
        decisions.append(dict(metrics=metrics,picks=choices))
    total = [sum(g["metrics"][t][0] for g in decisions) for t in range(4)]
    shared = min(range(4),key=total.__getitem__)
    for g in decisions:
        m = g["metrics"]
        routes = []
        for k in range(5):
            values = [9*(4-k)*a[0]+k*(total[t]-a[0]) for t,a in enumerate(m)]
            routes.append(min(range(4),key=values.__getitem__))
        g.update(shared=shared,routes=routes,raw=min(range(4),key=lambda t:m[t][1]),
                 absolute=min(range(4),key=lambda t:m[t][2]))
    check(keys==1440 and risks==6120,"counts")
    return dict(label=label,wave=w,sources=links,keys=keys,pairs=risks,trace=trace.hexdigest(),groups=decisions)


if __name__=="__main__":
    opened = []
    try:
        hia = mapped(Path(sys.argv[1]),PIN,"contrast_gate",opened)
        checks = tests(hia)
        panels = [decide(label,w,hia) for label,w in product(LABELS,range(3))]
        print(json.dumps(dict(code=digest(Path(__file__)),kernel=PIN,checks=checks,panels=panels),
                         sort_keys=True,separators=(",",":")))
    finally:
        while opened:
            os.close(opened.pop())
