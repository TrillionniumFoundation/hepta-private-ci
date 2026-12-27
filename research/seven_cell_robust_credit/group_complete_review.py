"""Separate new observations, a wider menu, and the weight used to rank the evidence."""
from collections import Counter
import json

from group_credit_review import MENU,WEIGHTS,bounds,evidence,fidelity,lineage
from price_memory_review import FIXED,check,load,pin,summary,total
from week_share_review import ARMS,cases


def expanded(label):
    groups = evidence(label)
    stats = Counter()
    for wave in range(3):
        obj = load(f"group_complete_{label}{wave}.json")
        check(obj["code"]==pin("group_complete.py") and obj["parent"]==pin(f"group_credit_{label}{wave}.json"))
        check(obj["wave"]==wave and obj["label"]==label and obj["hia"]==1980 and len(obj["groups"])==10)
        for g,v in zip(groups[10*wave:10*wave+10],obj["groups"],strict=True):
            m = len(g["accepted"])
            check(v["calls"]==g["calls"] and v["unique"]==18*74+m*37 and v["calls"]-v["unique"]==1184)
            check(v["completion"]==(18-m)*37 and v["keys"]==1998*28 and len(v["trace"])==64)
            check(set(v["added"])==set(MENU)-set(g["tail"]))
            check(all(type(x)==int and 0<=x<=37000000 for x in v["added"].values()))
            for k in ("unique","calls","completion","keys"):
                stats[k] += v[k]
            g["R"] = g["picks"][5]
            g["tail"].update(v["added"])
            g["accepted"] = list(MENU)
            g["picks"] = v["picks"]
            g.update(F=v["F"],V=v["V"])
    for wave in range(3):
        block = groups[10*wave:10*wave+10]
        for g in block:
            order = [g["best"]]+[a for a in MENU if a!=g["best"]]
            g["local"] = {a:sum(g["early"][a])+g["tail"][a] for a in order}
            g["peers"] = {a:sum(sum(h["early"][a]) for h in block if h is not g) for a in order}
            check(min(order,key=g["local"].get)==g["F"] and min(order,key=g["tail"].get)==g["V"])
            check(len(g["picks"])==11)
            for k in WEIGHTS:
                z = {a:(10-k)*6*g["local"][a]+k*g["peers"][a] for a in order}
                check(min(order,key=z.get)==g["picks"][k])
    return groups,stats


def report(label):
    groups,stats = expanded(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda a:(total(rows,a,0),-total(rows,a,1),a))
    for g,r in zip(groups,rows,strict=True):
        r["E"] = r[g["best"]]
        for a in ("F","V","R"):
            r[a] = r[g[a]]
        for k in WEIGHTS:
            r[k] = r[g["picks"][k]]
    others = ("F","V",best)
    cheapest = min(others,key=lambda a:total(rows,a,0))
    most = max(others,key=lambda a:total(rows,a,1))
    for r in rows:
        r["hard"] = [r[cheapest][0],r[most][1]]
    def test(a):
        x = summary(rows,a,"E")
        l,h = total(rows,a,0),total(rows,a,1)
        ok = x["passed"] and all(l<total(rows,b,0) and h>=total(rows,b,1) for b in ("G","hard"))
        return dict(groups=x["groups"],total=[l,h],passed=ok)
    by_weight = {k:test(k) for k in WEIGHTS}
    baseline = ("E","G",best,"R","F","V")
    return dict(passed=by_weight[5]["passed"],billing=stats,reference={a:[total(rows,a,j) for j in (0,1,2)] for a in baseline},
                weights=by_weight,against={a:summary(rows,5,a) for a in baseline},
                changes=sum(g["picks"][5]!=g["R"] for g in groups),all_limit=bounds(rows,groups,"accepted","hard"),
                choice_limit=bounds(rows,groups,"picks","hard"),errors=fidelity(rows,groups),inherit=lineage(rows,groups))


if __name__=="__main__":
    print(json.dumps({v:report(v) for v in ("retention","coverage")},sort_keys=True,indent=2))
