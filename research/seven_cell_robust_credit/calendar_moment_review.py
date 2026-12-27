"""Require agreement with direct sums, complete refits and the previous S1x10 trace."""
from collections import Counter
import json

from group_complete_review import expanded
from group_credit_review import bounds
from price_memory_review import FIXED,check,load,pin,summary,total
from week_share_review import ARMS,cases

LABELS = ("retention","coverage")
DEPTHS = ("R0","R3","R7")
METHODS = (*DEPTHS,"static","mean","offset")


def gather(label):
    groups,_ = expanded(label)
    rows,old = cases(label)
    account = Counter()
    changes = Counter()
    phases = []
    for i in range(3):
        v = load(f"calendar_moment_{label}{i}.json")
        d = load(f"calendar_direct_{label}{i}.json")
        check(v["code"]==pin("calendar_moment.py") and d["code"]==pin("calendar_direct.py"))
        check(v["weekly"]==pin("weekly_kernel.json") and v["kernel"]==pin("calendar_moment_kernel.json"))
        check(v["label"]==d["label"]==label and v["wave"]==d["wave"]==i)
        check(v["calls"]==1036000 and v["keys"]==362600 and v["checks"]["tests"]==1956)
        check(v["checks"]["valid"]==260 and v["parameters"]==d["parameters"] and len(d["parameters"])==10)
        check(v["artifacts"]["S1x10"]==old[i]["artifacts"]["S1x10"])
        check(set(v["artifacts"])==set(METHODS)|{"S1x10"} and set(d["proofs"])==set(METHODS))
        for arm in METHODS:
            entry = v["artifacts"][arm]
            check(entry["bytes"]==28*entry["nodes"]+48*4)
            check(d["proofs"][arm]=={k:entry[k] for k in ("trace","training")})
            check(d["changes"][arm]==v["changes"][arm])
            account[arm+"_bytes"] += entry["bytes"]
        check(d["changes"]["R0-R3"]==v["changes"]["R0-R3"])
        check(v["artifacts"]["static"]["training"]==v["artifacts"]["R7"]["training"])
        check(all(row["S1x10"]==v["groups"][j]["S1x10"] for j,row in enumerate(rows[10*i:10*i+10])))
        for j,(b,c) in enumerate(zip(v["groups"],d["results"],strict=True)):
            n = 10*i+j
            check(set(c)==set(METHODS) and len(b)==7)
            for arm in METHODS:
                check(b[arm]==c[arm] and len(b[arm])==3 and b[arm][2]==rows[n]["G"][2])
                rows[n][arm] = c[arm]
            g = groups[n]
            rows[n]["E"] = rows[n][g["best"]]
            rows[n]["F"],rows[n]["V"] = rows[n][g["F"]],rows[n][g["V"]]
        check(len(v["groups"])==10 and v["changes"]["R7"]==[0,0])
        for k,(x,y) in v["changes"].items():
            check(0<=x<=1850 and x<=y<=14*x)
            changes[k+"_weeks"] += x
            changes[k+"_swaps"] += y
        account.update(hia=v["calls"],keys=v["keys"],domain=v["checks"]["tests"])
        phases.append(v["changes"])
    return groups,rows,account,changes,phases

def inherit(rows,phases):
    values = [{a:[total(rows[i:i+10],a,k) for k in range(2)] for a in DEPTHS} for i in (0,10,20)]
    path = ["R0"]
    checks = []
    for i in (0,1):
        old = path[-1]
        l,h = values[i][old]
        candidates = [(loss,-hits,DEPTHS.index(k),k) for k,(loss,hits) in values[i].items()
                      if abs(DEPTHS.index(k)-DEPTHS.index(old))==1 and loss<l and hits>=h]
        new = min(candidates)[3] if candidates else old
        path.append(new)
        l,h = [a-b for a,b in zip(values[i+1][new],values[i+1][old],strict=True)]
        if old==new:
            delta = [0,0]
        else:
            key = "R0-R3" if "R0" in (old,new) else "R3"
            delta = phases[i+1][key]
        checks.append(dict(delta=delta,loss=l,hits=h,passed=delta[0]>0 and l<0 and h>=0))
    value = [sum(values[i][k][j] for i,k in enumerate(path)) for j in range(2)]
    best = all(value[0]<total(rows,k,0) and value[1]>=total(rows,k,1) for k in DEPTHS)
    return dict(path=path,checks=checks,value=value,passed=best and all(t["passed"] for t in checks))


def report(label):
    groups,rows,account,changes,phases = gather(label)
    best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    base = ("G","E","F","V","S1x10",best)
    low,high = min(base,key=lambda k:total(rows,k,0)),max(base,key=lambda k:total(rows,k,1))
    for g,r in zip(groups,rows,strict=True):
        g["new"] = METHODS
        r["hard"] = r[low][0],r[high][1]
    def view(a):
        x = summary(rows,a,"E")
        value = [total(rows,a,j) for j in range(3)]
        ok = x["passed"] and value[0]<total(rows,low,0) and value[1]>=total(rows,high,1)
        return dict(total=value,wins=x["groups"],delta=[-x["gain"][0],x["gain"][1]],
                    loss_by_phase=[-t[0] for t in x["periods"]],passed=ok)
    evidence = {a:view(a) for a in (*base,*METHODS)}
    contrasts = {a:summary(rows,"R7",a) for a in (*base,*METHODS) if a!="R7"}
    effective = all(contrasts[k]["gain"][0]>0 and contrasts[k]["gain"][1]>=0 for k in ("R0","offset"))
    return dict(comparison=evidence,main=contrasts,account=account,changes=changes,improves_controls=effective,
                passed=evidence["R7"]["passed"] and effective,inherit=inherit(rows,phases),
                capacity=bounds(rows,groups,"new","hard"))


if __name__=="__main__":
    print(json.dumps({label:report(label) for label in LABELS},sort_keys=True,indent=2))
