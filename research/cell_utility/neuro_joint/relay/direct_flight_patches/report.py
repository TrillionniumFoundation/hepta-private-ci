from fractions import Fraction as F
import json
from .run import HERE,ROLES,KEYS
from .score import NAMES


def entry(rows,method):
    return rows["vectors"][rows["ids"][method]]


def impact(rows,method,part):
    record = entry(rows,method)
    g = tuple(map(F,record["values"][0]))
    base = tuple(map(F,entry(rows,"double")["values"][0]))
    change = min(a-b for a,b in zip(g,base,strict=True))
    worst = max(F(q)-v for q,v in zip(rows["upper"],g,strict=True)) if part=="fit" else None
    fresh,loads,reuse,updates,clears = record["setup"]
    n = 16 if part=="fit" else 1
    return dict(gain=g,regret=worst,margin=change,all_fresh=change-n*fresh,
                reused=change-reuse,own_writes=change-reuse-16*updates,
                transfer=record["setup"])


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print(data["laws"],data["fields"],data["setup"])
    for role in ROLES:
        for key in KEYS:
            for view in ("clock","sizes"):
                for cut,panels in data[role][key][view].items():
                    print(role,key,view,cut)
                    if "unresolved" in panels:
                        print(panels)
                        continue
                    for part,rows in panels.items():
                        print(part,rows["frontiers"],rows["upper"])
                        for method in NAMES:
                            print(method,impact(rows,method,part),entry(rows,method)["values"])


if __name__=="__main__":
    report()
