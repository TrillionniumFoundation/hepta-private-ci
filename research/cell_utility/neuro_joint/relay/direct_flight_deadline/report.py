import json
from collections import Counter
from .retire import KEYS,RULES
from .run import HERE
from ..direct_flight_cooperate.game import score


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(cases,key,rule):
    selected = [p["methods"][key][rule] for p in cases]
    original = [p["methods"][key]["original"] for p in cases]
    gate = [p["methods"]["gate"][rule] for p in cases]
    money = totals([*score(v["record"]),*v["record"][1:4],*v["prices"],v["control"]] for v in selected)
    count = dict(sum([Counter(v["retired"]) for v in selected],Counter()))
    comparisons = [[score(v["record"])[1]-score(u["record"])[1] for v,u in zip(selected,z,strict=True)]
                   for z in (original,gate)]
    wins = [[sum(x>0 for x in row),sum(x<0 for x in row),sum(row)] for row in comparisons]
    return money,count,wins


def report():
    results = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        obs = results[role]["observed"]
        print(role,obs["calendar"])
        for start,end in ((0,1),(1,17)):
            for key in KEYS:
                for rule in RULES:
                    print(role,start,key,rule,summary(obs["panels"][start:end],key,rule))


if __name__=="__main__":
    report()
