"""Apply identical accounting with and without automatic collection."""
from statistics import median
import json
from .run import HERE
from .batches import VARIANTS,MODES,DEMAND,totals
from ..direct_flight_deadline.retire import KEYS


def profile(rows,name):
    p = [q["profile"][name] for q in rows]
    packet = totals(q["packet"] for q in p)
    packet[3] = max(q["packet"][3] for q in p)
    result = dict(packet=packet)
    if name in DEMAND:
        result.update(access=[totals(q["access"][i] for q in p) for i in range(2)],
                      peers=[totals(q["counts"][i] for q in p) for i in range(8)],
                      cache_object=max(q["cache_object"] for q in p),
                      single=max(q["single"] for q in p))
    return result


def summary(items,rows):
    saved = sum(q["saved"] for q in items)
    result = dict(saved=saved,prices=sum(q["prices"] for q in items),
                  frames=sum(q["frames"] for q in items),order=totals(q["order"] for q in rows),
                  profile={n:profile(rows,n) for n in VARIANTS})
    for variant in ("auto","held"):
        result[variant] = table = {}
        reference = "literal_"+variant
        for name in VARIANTS:
            key = name+"_"+variant
            diff = [q[key][1]-q[reference][1] for q in rows]
            table[name] = dict(times=totals(q[key] for q in rows),excess=sum(diff),
                               slower=sum(d>0 for d in diff),median=median(diff),
                               rate=1e9*saved/sum(diff) if sum(diff)>0 else None)
    return result


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for file in ("time.json","time_repeat.json"):
        clock = json.loads((HERE/file).read_bytes())
        print(file,clock["total"],clock["final_cleanup"])
        all_rows,all_items = [],[]
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            for key in KEYS:
                for mode in MODES:
                    rows = clock[role]["pricing"][key][mode]
                    items = [p["methods"][key][mode] for p in panels]
                    print(role,key,mode,"old",summary(items[:1],rows[:1]),
                          "shuffled",summary(items[1:],rows[1:]))
                    all_rows.extend(rows)
                    all_items.extend(items)
        print("all",summary(all_items,all_rows))


if __name__=="__main__":
    report()
