"""Post-score accounting, no refit. Only supports matched predictions retained on disk."""
import json
from pathlib import Path
import sys

from room_data import HERE, Q, TEST, check, digest, items
from room_vote import PRICE


def audit(path,archive,name):
    data = [(x,z,int(line[-1])) for x,z,line in items(archive,name)]
    index = json.loads((HERE/"room_frozen.json").read_bytes())["files"][name]["records"]
    scores = json.loads((HERE/"room_score.json").read_bytes())["primary"]["panels"][name]
    scores = scores["prices"][str(PRICE)]["scores"]
    preds = {}
    for arm in ("first","two","forget"):
        k = f"{name}-{PRICE}-{arm}.json"
        buf = (path/k).read_bytes()
        check(digest(buf)==index[k]["pin"],"frozen")
        preds[arm] = json.loads(buf)
    def make():
        return dict(pairs=0,minutes=0,positive=0,skip=0,late=0,saved=0,quality=0,paid=0,reuse=0,
                    singleton=0,switch=0)
    by = {x:make() for x in range(8)}
    for j in range(0,len(data),2):
        item = data[j:j+2]
        group = by[item[0][0]]
        purchase = preds["two"][j][1]
        group["pairs"] += 1
        group["skip"] += 1-purchase
        group["singleton"] += int(len(item)==1)
        group["switch"] += int(item[0][2]!=item[-1][2])
        group["minutes"] += len(item)
        if purchase:
            check(preds["two"][j:j+2]==preds["first"][j:j+2],"common plan")
        elif len(item)==2:
            group["late"] += preds["two"][j+1][1]
        for t,(_,_,y) in enumerate(item,j):
            group["positive"] += y
            e = {k:(p[t][0]-Q*y)**2 for k,p in preds.items()}
            saved = preds["first"][t][1]-preds["two"][t][1]
            group["saved"] += saved
            group["quality"] += e["two"]-e["first"]
            group["paid"] += e["two"]-e["first"]-Q*PRICE*saved
            group["reuse"] += e["forget"]-e["two"]
    total = {k:sum(g[k] for g in by.values()) for k in make()}
    check(total["reuse"]==scores["forget"]["cost_q44"]-scores["two"]["cost_q44"],"reuse")
    check(total["paid"]==scores["two"]["cost_q44"]-scores["first"]["cost_q44"],"difference")
    check(total["quality"]==scores["two"]["brier_q44"]-scores["first"]["brier_q44"],"quality")
    for r in [*by.values(),total]:
        check(r["saved"]==r["skip"]-r["late"],"fee")
        r["break_even_frozen"] = r["quality"]/(Q*Q*r["saved"]) if r["saved"] else None
        r["contribution"] = r["paid"]/(Q*Q*len(data))
    return dict(total=total,first_state=by)


if __name__=="__main__":
    print(json.dumps({k:audit(Path(sys.argv[2]),sys.argv[1],k) for k in TEST},
                     sort_keys=True,indent=2))
