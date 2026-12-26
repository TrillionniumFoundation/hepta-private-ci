from statistics import median
from .run import HERE
from .batches import VARIANTS,MODES
from ..direct_flight_deadline.retire import KEYS
import json


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def summary(panels,rows,key,mode):
    items = [p["methods"][key][mode] for p in panels]
    saved = sum(q["saved"] for q in items)
    setup = totals(q["setup"][:8] for q in rows)
    result = dict(saved=saved,setup=setup,peak_table=max(r["setup"][8] for r in rows),
                  prices=sum(r["setup"][9] for r in rows))
    for variant in ("auto","held"):
        names = [name+"_"+variant for name in VARIANTS]
        cpu = [[q[n][1]+q[n][3] for n in names] for q in rows]
        pure = [c-a for a,b,c in cpu]
        charged = [v+r["setup"][1] for v,r in zip(pure,rows,strict=True)]
        result[variant] = dict(times={n:totals(r[n] for r in rows) for n in names},cpu=totals(cpu),
                               excess=[sum(pure),sum(charged)],
                               medians=[median(pure),median(charged)],
                               slower=[sum(v>0 for v in x) for x in (pure,charged)],
                               rates=[1e9*saved/sum(x) if sum(x)>0 else None for x in (pure,charged)])
    return result


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for file in ("time.json","time_repeat.json"):
        clock = json.loads((HERE/file).read_bytes())
        print(file,clock["total"],clock["final_cleanup"])
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            for key in KEYS:
                for mode in MODES:
                    rows = clock[role]["pricing"][key][mode]
                    print(role,key,mode,summary(panels[:1],rows[:1],key,mode),
                          summary(panels[1:],rows[1:],key,mode))


if __name__=="__main__":
    report()
