"""Necessary conditions using the locked A/B choices only. No reads of any C scores."""
from itertools import product
import json

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest

STARTS = ("X","L1")
YEARS = list(range(2013,2025))
GROUPS = [YEARS[j:j+3] for j in range(0,12,3)]
MENU = range(4)


def possible():
    archive = recorded("fremont_rank_lock.json")
    lock = digest(wire(archive))
    check(lock==recorded("fremont_rank_verified.json")["book"])
    view = {s:{y:archive["years"][str(y)]["search"][s] for y in YEARS} for s in STARTS}
    report = {}
    for s,data in view.items():
        bounds = {"K"+str(k):[y for y in YEARS[3:] if data[y]["choices"][k]!=data[y]["gepa"]]
                  for k in MENU}
        bounds["any_k"] = sorted({y for subset in bounds.values() for y in subset})
        bounds["any_accepted"] = [y for y in YEARS[3:] if len(data[y]["accepted"])>1]
        check(set(bounds["any_k"])<=set(bounds["any_accepted"]))
        report[s] = bounds

    def change(s,i,p,q):
        return any(view[s][y]["choices"][p]!=view[s][y]["choices"][q] for y in GROUPS[i])

    def both(i,p,q):
        return all(change(s,i,p,q) for s in STARTS)

    eligible = []
    for tail in product(MENU,repeat=3):
        path = (1,*tail)
        moves = list(zip(path[:-1],tail,strict=True))
        if any(abs(p-q)>1 or p!=q and not both(i,p,q) for i,(p,q) in enumerate(moves)):
            continue
        live = [both(i+1,p,q) for i,(p,q) in enumerate(moves)]
        consecutive = live[1] and (live[0] or live[2])
        copies = {s:[k for k in MENU if not any(change(s,i,k,path[i]) for i in (1,2,3))]
                  for s in STARTS}
        eligible.append(dict(path=path,steps=live,copies=copies,possible=consecutive and not any(copies.values())))
    # We may count paths whose required inequalities conflict. Never rule one in on this basis.
    return dict(lock=lock,search=report,paths=eligible,inheritance_possible=any(v["possible"] for v in eligible),
                ge7_possible=all(len(v["any_accepted"])>=7 for v in report.values()))


if __name__=="__main__":
    print(json.dumps(possible(),sort_keys=True,indent=2))
