from collections import Counter
from statistics import median
from .quick import CODECS
from .run import HERE
from .batches import MODES
from ..direct_flight_deadline.retire import KEYS
import json


def summary(results,clocks,role,key,mode,start=1):
    group = slice(1,None) if start else slice(0,1)
    rows = clocks[role]["pricing"][key][mode][group]
    panels = results[role]["observed"]["panels"][group]
    services = [p["methods"][key][mode] for p in panels]
    fields = sum((Counter(p["fields"]) for p in services),Counter())
    saved = sum(p["saved"] for p in services)
    totals = dict(support=sum(p["pure"] for p in services),frames=fields["frames"],
                  occupied=fields["occupied"],saved=saved,
                  assembly=[sum(v) for v in zip(*(r["assembly"] for r in rows),strict=True)])
    for field in ("all","quotes"):
        matrix = {}
        for k in CODECS:
            matrix[k] = [sum(v) for v in zip(*(r[field][k] for r in rows),strict=True)]
        stages = [matrix[k][1]+matrix[k][3] for k in CODECS]
        difference = stages[3]-stages[2]
        matrix.update(cpu=stages,extra=difference,
                      threshold=1e9*saved/difference if difference>0 else None)
        totals[field] = matrix
    delta = [sum(r["all"]["ordinal_fast"][1::2])-sum(r["all"]["literal_fast"][1::2])
             for r in rows]
    totals["slower"] = sum(v>0 for v in delta)
    totals["range"] = [min(delta),median(delta),max(delta)]
    return totals


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for file in ("time.json","time_repeat.json"):
        times = json.loads((HERE/file).read_bytes())
        for role in ("original","exchanged"):
            for key in KEYS:
                for mode in MODES:
                    for start in (0,1):
                        print(file,role,key,mode,start,summary(data,times,role,key,mode,start))


if __name__=="__main__":
    report()
