"""Separate the weighting and target effects and apply the published group criteria."""
from collections import Counter
import json

from weekly_verify import read_json,require


def compare():
    runs = read_json("exchangeable_trials.json")
    total = {}
    rows = []
    loads = Counter()
    limits = Counter()
    for i,v in enumerate(runs["groups"]):
        w,g = divmod(i,10)
        require((w,g)==(v["wave"],v["group"]),"rows")
        s = v["results"]
        least = min(t["loss"] for t in s.values())
        limits["loss"] += least
        limits["wins"] += least<s["G_original"]["loss"]
        older = read_json(f"coverage_results{w}.json")["groups"][g]
        for k in ("slow","S"):
            s[k] = older[k]
        require(len({item["reads"] for item in s.values()})==1,"quota")
        for k,item in s.items():
            total.setdefault(k,Counter()).update(item)
        loads.update(dict(v["weight_counts"]))
        rows.append(s)
    require(len(rows)==30 and sum(loads.values())==7770,"coverage")
    effects = {}
    for name in ("G","H","flat"):
        effects[name] = {}
        for key in ("loss","hits"):
            a,b,c,d = [total[name+"_"+tag][key] for tag in ("original","weight","center","both")]
            effects[name][key] = dict(weight=b-a,center=c-a,joint=d-a,interaction=d-b-c+a)
    vs = {}
    for name in total:
        deltas = [s[name]["loss"]-s["G_original"]["loss"] for s in rows]
        vs[name] = dict(wins=sum(d<0 for d in deltas),ties=sum(d==0 for d in deltas),
                        periods=[sum(deltas[k:k+10]) for k in (0,10,20)])
    cand = total["H_both"]
    checks = {k:cand["loss"]<total[k]["loss"] and cand["hits"]>=total[k]["hits"]
              for k in ("G_original","S","flat_original","slow","H_original")}
    checks.update(wins=vs["H_both"]["wins"]>=24,periods=max(vs["H_both"]["periods"])<0)
    return dict(total=total,changes=effects,versus_G=vs,checks=checks,passed=all(checks.values()),
                train_histogram=sorted(loads.items()),oracle=limits)


if __name__=="__main__":
    print(json.dumps(compare(),sort_keys=True,indent=2))
