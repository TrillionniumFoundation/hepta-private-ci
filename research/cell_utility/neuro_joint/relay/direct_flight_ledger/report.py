from collections import Counter
import json
from .run import HERE
from .projection import METRICS,sign


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(panels,key):
    cases = [p[key] for p in panels]
    out = dict(stats=dict(sum((Counter(c["stats"]) for c in cases),Counter())),
               groups=sum(c["groups"] for c in cases))
    for metric in METRICS:
        rows = [c["projection"][metric] for c in cases]
        item = {k:sum(r[k] for r in rows) for k in ("wrong","total","endpoint","changes","reversals")}
        item["max"] = max(r["max"] for r in rows)
        a,b = (totals([r[k] for r in rows]) for k in ("exact","projected"))
        item["combined"] = [[i,x,y] for i,(x,y) in enumerate(zip(a,b,strict=True))
                            if sign(x)!=sign(y)]
        out[metric] = item
    return out


def report():
    archive = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            panels = archive[role]["observed"]["panels"][start:end]
            for key in ("local","matched"):
                print(role,start,key,summary(panels,key))
                for file in ("time.json","time_repeat.json"):
                    times = json.loads((HERE/file).read_bytes())[role]["method"][key][start:end]
                    print(file,{k:totals([t[k] for t in times]) for k in ("execute","expand","project")})


if __name__=="__main__":
    report()
