import json
from collections import Counter
from .run import HERE
from .policy import KEYS,MODES
from ..direct_flight_cooperate.game import score


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def stats(panels,key,mode):
    rows = [p["methods"][key][mode] for p in panels]
    record = totals([*score(r["record"]),*r["record"][1:3],r["target_only"],r["missed"]] for r in rows)
    info = sum([Counter(r["info"]) for r in rows],Counter())
    return record,dict(info)


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        for key in KEYS:
            for r in MODES:
                print(role,key,r,stats(panels[:1],key,r),stats(panels[1:],key,r))
                for file in ("time.json","time_repeat.json"):
                    rows = json.loads((HERE/file).read_bytes())[role]["pricing"][key][r][1:]
                    print(file,dict(sum([Counter(c) for c in rows],Counter())))


if __name__=="__main__":
    report()
