"""Paired city and per-station exposures. Never pool scores across incompatible budgets."""
from collections import Counter
import json

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest


PAIRS = [("R",v) for v in ("old","M8","reserve","E_M8","E_R","boost","T","local","X","percentile")]
PAIRS.extend([("T","old"),("q_A16","q_X"),("q_M8","q_A16"),("q_A16","q_boost"),("q_M8","q_boost")])


def compare(table,a,b):
    check(a.startswith("q_")==b.startswith("q_"))
    def diff(k):
        return [(-1 if i%3==1 else 1)*(x-y) for i,(x,y) in enumerate(zip(
                       table[k]["scores"][a],table[k]["scores"][b],strict=True))]
    rows = {k:diff(k) for k in sorted(table)}
    def group(cls):
        data = {}
        for k,items in rows.items():
            target = data.setdefault(cls(k),[0]*6)
            for j,v in enumerate(items):
                target[j] += v
        return data
    site = group(lambda k:k[:-5])
    year = group(lambda k:int(k[-4:]))
    block = group(lambda k:(int(k[-4:])-2016)//2)
    total = group(lambda k:0)[0]
    check(all(x[2]==0 for x in year.values()))
    if a.startswith("q_"):
        check(all(x[2]==0 for x in rows.values()))
    positive = sum(t[1]>0 for t in rows.values())
    negative = sum(t[1]<0 for t in rows.values())
    base = total[0]>=0 and total[1]>0
    strict = (base and len(rows)>=40 and positive>=35 and sum(t[1]>0 for t in site.values())>=4
              and len(block)==5 and all(t[1]>0 for t in block.values()))
    external = base and len(block)==5 and all(t[1]>=0 for t in block.values())
    return dict(strict=strict,external=external,joint=base,all=total,win=positive,lose=negative,
                ties=len(rows)-positive-negative,year=year,block=block,site=site,
                worst=min(rows.items(),key=lambda r:r[1][1]),best=max(rows.items(),key=lambda r:r[1][1]))


def summarize():
    result = recorded("metro_scored.json")
    verification = recorded("metro_verify.json")
    check(digest(wire(result))==verification["verified"])
    table = result["records"]
    labels = sorted(next(iter(table.values()))["scores"])
    check(all(labels==sorted(row["scores"]) for row in table.values()))
    pair = {a+"-"+b:compare(table,a,b) for a,b in PAIRS}
    sums = {k:[sum(t["scores"][k][j] for t in table.values()) for j in range(6)] for k in labels}
    verdict = dict(R=pair["R-old"]["strict"],T=pair["T-old"]["strict"],
                   family=all(pair["R-"+k]["joint"] for k in ("M8","reserve")),
                   external=all(pair["R-"+k]["external"] for k in ("E_M8","E_R","boost")))
    verified = recorded("metro_review.json")["terms"]
    cost = {}
    for label in ("rog","pocket"):
        train = recorded(f"metro_train_{label}.json")
        test = recorded(f"metro_run_{label}.json")
        def total(seq):
            return [sum(q[i] for q in seq) for i in range(2)]
        def stats(raw):
            r = {k:raw[k] for k in ("inputs","boost")}
            for k in ("features_and_actions","M8","R"):
                r[k] = total([t[k] for t in raw["search"].values() if t])
            return r
        cost[label] = dict(first=stats(train),repeat=stats(test["rebuild"]),predict=test["action"])
    return dict(verify=verification,missing=result["missing"],days=result["days"],
                sums=sums,verdict=verdict,pairs=pair,fit=verified,ns=cost)


if __name__=="__main__":
    print(json.dumps(summarize(),sort_keys=True,separators=(",",":")))
