import json
from .run import HERE
from .window import ARMS
from ..direct_flight_cooperate.game import score


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(panels,name):
    paths = [p["methods"][name] for p in panels]
    costs = totals([*score(v["record"]),*v["record"][1:4],v["calls"],v["scans"],v["conflicts"],v["skipped"]]
                   for v in paths)
    positions = [0]*4
    for v in paths:
        for e,k in v["events"]:
            positions[(e//8)%4] += 1
    delta = [score(v["record"])[1]-score(p["methods"]["gate"]["record"])[1]
             for p,v in zip(panels,paths,strict=True)]
    return [costs,positions,sum(d>0 for d in delta),sum(d<0 for d in delta)]


def overlap(a,b):
    older = {(e//384,k):e for e,k in a["events"]}
    newer = {(e//384,k):e for e,k in b["events"]}
    shared = older.keys()&newer.keys()
    return [len(older),len(newer),len(shared),sum(older[k]%8==newer[k]%8 for k in shared)]


def report():
    results = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        data = results[role]["observed"]
        print(role,data["price"],results[role]["physical"])
        for key,start in (("old",0),("old",1),("new",0)):
            panels = data[key][start:1 if key=="old" and start==0 else None]
            print(key,start,totals([p["common_calls"],p["common_scans"],p["support"]] for p in panels))
            for name in ARMS:
                print(name,summary(panels,name))
        for name in ("gate","local","matched","local0","matched0"):
            print("repeated",name,totals(overlap(a["methods"][name],b["methods"][name])
                  for a,b in zip(data["old"][1:],data["new"],strict=True)))


if __name__=="__main__":
    report()
