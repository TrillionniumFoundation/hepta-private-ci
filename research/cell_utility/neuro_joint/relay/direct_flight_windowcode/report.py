from collections import Counter
from statistics import median
import json
from .run import HERE
from .meter import KEYS,MODES
from ..direct_flight_cooperate.game import score


def stats(panels,key,mode):
    rows = [p["methods"][key][mode] for p in panels]
    record = [sum(x) for x in zip(*([*score(r["record"]),*r["record"][1:4]] for r in rows),strict=True)]
    saved = [r["saved"] for r in rows]
    info = sum((Counter(r["fields"]) for r in rows),Counter())
    return record,dict(info),[sum(saved),min(saved),median(saved),max(saved)]


def runtime(rows,saved):
    clocks = sum((Counter(c) for c in rows),Counter())
    out = {}
    for kind in ("cpu","wall"):
        fields = [clocks[side+"_"+action+"_"+kind]
                  for side in ("old","new") for action in ("encode","decode")]
        excess = sum(fields[2:])-sum(fields[:2])
        out[kind] = fields+[excess,(1e9*saved/excess if excess>0 else None)]
    return out


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        for key in KEYS:
            for mode in MODES:
                record,fields,saved = stats(panels[1:],key,mode)
                print(role,key,mode,stats(panels[:1],key,mode),record,fields,saved)
                for file in ("time.json","time_repeat.json"):
                    rows = json.loads((HERE/file).read_bytes())[role]["pricing"][key][mode][1:]
                    print(file,runtime(rows,saved[0]))


if __name__=="__main__":
    report()
