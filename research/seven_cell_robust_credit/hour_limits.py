"""Pre-C upper bound on attainable strictly improving station-years and cost review."""
from collections import Counter
import json

from fremont_reference import recorded
from hour_review import ORDER,SITES,names
from scale_audit import check


def maxima(tab):
    allowed = {code:item for code,item in tab.items() if "search" in item}
    def limit(f):
        active = sorted(k for k,v in allowed.items() if f(v))
        return dict(upper=len(active),can_reach_35=len(active)>=35,
                    stations={site:sum(k.startswith(site) for k in active) for site in SITES})
    return dict(observed=len(tab),available=len(allowed),
                same_quota=limit(lambda v:0<v["flags"]<8),
                old_zero=sum(v["flags"]==0 for v in allowed.values()),
                old_all=sum(v["flags"]==8 for v in allowed.values()),
                E_X=limit(lambda v:v["search"]["X"]!="A16"),
                E_A16=limit(lambda v:v["search"]["A16"]!="A16"),
                starts_differ=limit(lambda v:v["search"]["X"]!=v["search"]["A16"]),
                identical_starts=sum(v["search"]["X"]==v["search"]["A16"] for v in allowed.values()))


def costs(blocks):
    entries = []
    hours = 0
    for i in blocks:
        tab = recorded(f"hour_search{i}.json")
        for key,value in tab["sites"].items():
            if "missing" not in value:
                hours += sum(value["hours"])
                entries.append((str(i),key,value))
    clocks = {}
    for machine in ("rog","pocket"):
        raw = recorded(f"hour_search_{machine}.json")
        times = [raw[i][key] for i,key,_ in entries]
        clocks[machine] = {stage:[sum(r[stage][j] for r in times) for j in range(2)]
                           for stage in ("features","X","A16","exhaustive")}
    costs = {}
    for seed in ORDER[:2]:
        records = [v["search"][seed] for _,_,v in entries]
        costs[seed] = {k:sum(row[k] for row in records) for k in ("calls","positions","reads")}
        costs[seed]["selected"] = dict(Counter(row["best"] for row in records))
    return dict(usable=len(entries),hours=hours,search=costs,time_ns=clocks)


def run():
    rows = recorded("hour_review.json")
    book = {}
    blocks = []
    for i,tab in enumerate(rows["panels"][:5]):
        check(set(tab)==set(names(i)))
        blocks.append(maxima(tab))
        book.update(tab)
    main,supplement = costs(range(5)),costs([5])
    for metric in ("calls","positions","reads"):
        check(sum(p["search"][s][metric] for s in ORDER[:2] for p in (main,supplement))==
              rows["totals"][metric])
    return dict(panels=blocks,all_primary=maxima(book),time_columns=["wall_ns","cpu_ns"],
                cumulative=main,supplement=supplement)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
