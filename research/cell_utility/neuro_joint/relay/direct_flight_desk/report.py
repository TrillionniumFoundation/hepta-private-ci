import json
from .run import HERE
from .transit import KINDS
from ..direct_flight_cooperate.game import score
from ..direct_flight_deadline.retire import KEYS


def get(p,k,r,i):
    part = p["methods"][k]
    return part["methods"][r][i-1] if r in KINDS else part[r]


def totals(rows):
    return [sum(c) for c in zip(*rows,strict=True)]


def summary(panels,k,r,i):
    items = [get(p,k,r,i) for p in panels]
    result = totals([*score(item[:5]),*item[1:]] for item in items)
    compare = [score(p["methods"][k]["full"]) for p in panels]
    delta = totals([v[j]-b[j] for j in range(1,4)] for v,b in
                   zip((score(item[:5]) for item in items),compare,strict=True))
    pairs = [score(item[:5])[2]-b[2] for item,b in zip(items,compare,strict=True)]
    return result,delta,[min(pairs),max(pairs),sum(a>0 for a in pairs),sum(a<0 for a in pairs)]


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        for key in KEYS:
            for name in ("full","unicast","external",*KINDS):
                for i in (range(1,8) if name in KINDS else (0,)):
                    print(role,key,name,i,summary(panels[:1],key,name,i),
                          summary(panels[1:],key,name,i))
            for file in ("time.json","time_repeat.json"):
                observations = json.loads((HERE/file).read_bytes())[role]["pricing"][key]
                print(file,key,{kind:totals(v[1:]) for kind,v in observations.items()})


if __name__=="__main__":
    report()
