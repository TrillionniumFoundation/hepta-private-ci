"""All costs are incremental to common support and the public task clock."""
import json
from .run import HERE
from .end import KEYS,RULES
from ..direct_flight_cooperate.game import score


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(cases,key,rule):
    selected = [p["methods"][key][rule] for p in cases]
    return totals([*score(v["record"]),*v["record"][1:4],*v["prices"],v["control"],
                   v["changed"],*(v["details"].get(k,0) for k in ("corrections","target_only","missed"))]
                  for v in selected)


def report():
    results = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        obs = results[role]["observed"]
        print(role,obs["extra"])
        for start,end in ((0,1),(1,17)):
            for key in KEYS:
                for rule in RULES:
                    print(role,start,key,rule,summary(obs["panels"][start:end],key,rule))


if __name__=="__main__":
    report()
