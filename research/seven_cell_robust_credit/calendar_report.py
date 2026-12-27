"""Verify six linked annual releases against the precommitted transfer rules."""
from collections import Counter
import json

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest

SITES = ("100010018","100010019","100057316","100057319","100057320")
CONTROLS = ("E0","local","B0","random0","frozen","M8","M4","A16","F","R","N","boost")
EXTRA = ("X","parent")
YEARS = range(2020,2026)


def diff(rec,arm,base):
    a,b = [rec["scores"][k] for k in (arm,base)]
    check(a[2]==b[2])
    return b[0]-a[0],a[1]-b[1]


def compare(sites,arm,base):
    v = {k:diff(t,arm,base) for k,t in sites.items()}
    return [sum(x for x,y in v.values()),sum(y for x,y in v.values()),
            sum(x>0 for x,y in v.values()),sum(t["replaced"][base] for t in sites.values())
            if arm=="H0" else None]


def locked(y,last):
    stage,data = [recorded(f"calendar_{k}{y}.json") for k in ("stage","release")]
    check(data["year"]==stage["year"]==y and data["stage"]==digest(wire(stage)))
    check(stage["ab"]==digest(wire(recorded(f"calendar_ab{y}.json"))))
    check(data["observed"]==digest(wire(recorded(f"calendar_c{y}.json"))))
    check(stage["prior"]==(None if not last else digest(wire(last))))
    if last:
        check(stage["incoming"]==last["next"])
    else:
        check(all(x==stage["models"]["anchor"]["code"] for x in stage["incoming"].values()))
    for k,v in stage["incoming"].items():
        tag = k+"0" if k in data["index"] else k
        check(v==stage["models"][tag]["code"])
    for k,pos in data["index"].items():
        check(data["next"][k]==stage["models"][k+str(pos)]["code"])
    check(data["next"]["parent"]==stage["incoming"]["H"])
    check(data["next"]["local"]==stage["models"]["H"+str(data["search"]["H"]["gepa"])]["code"])
    expected = {f"{key}_{y}" for key in SITES}
    check(set(data["sites"]).isdisjoint(data["missing"]) and set(data["sites"])|set(data["missing"])==expected)
    review = recorded(f"calendar_review{y}.json")
    check(review["release"]==digest(wire(data)) and review["choices"]==data["choices"])
    check(review["year"]==y)
    return stage,data,review["units"]


def transfer(stage,data,v):
    x,y = [stage["models"][k] for k in ("H0","parent")]
    a,b,c,d = v
    tests = dict(code=x["code"]!=y["code"],model_or_step=x["model"]!=y["model"] or x["code"][3]!=y["code"][3],
                 B=x["positions"]!=y["positions"],C=d>0,loss=a>0,hits=b>=0,sites=c>=3)
    return tests


def report():
    sequence,last,consecutive,longest = {},None,0,0
    units,bill = Counter(),Counter()
    per_site = Counter({k:0 for k in SITES})
    blocks = [0]*3
    fixed = [0]*3
    all_sites = {}
    for year in YEARS:
        stage,data,checks = locked(year,last)
        last = data
        units.update(checks)
        records = data["sites"]
        results = {k:compare(records,"H0",k) for k in CONTROLS+EXTRA}
        for k,t in records.items():
            per_site[k.split("_")[0]] += diff(t,"F","M8")[0]
        v = compare(records,"F","M8")[:3]
        blocks[(year-2020)//2] += v[0]
        for i,x in enumerate(v):
            fixed[i] += x
        billed = dict(hours=sum(t["hours"] for t in records.values()),
                      reads=sum(t["scores"]["H0"][2] for t in records.values()),
                      trials=len(records),missing=len(data["missing"]),
                      H=data["search"]["H"]["info"]["calls"],E=data["search"]["E"]["info"]["calls"],
                      B_adjust=stage["calls"]["calendar"]["adjust"],C_adjust=data["adjust"],admit=data["admit"])
        bill.update(billed)
        checks = None
        if year>2020:
            checks = transfer(stage,data,results["parent"])
            consecutive = consecutive+1 if all(checks.values()) else 0
            longest = max(longest,consecutive)
            all_sites.update(records)
        sequence[year] = dict(carried=stage["incoming"]["H"],selected=data["index"],
                              local=data["search"]["H"]["gepa"],cost=billed,vs=results,
                              fixed_F_vs_M8=v,tests=checks)
    pooled = {k:compare(all_sites,"H0",k) for k in CONTROLS+EXTRA}
    worst = {k:min([*diff(r,"H0",k),key] for key,r in all_sites.items()) for k in pooled}
    passes = {k:pooled[k][0]>0 and pooled[k][1]>=0 for k in CONTROLS}
    no_regress = all(sequence[y]["vs"]["E0"][0]>=0 for y in YEARS if y>2020)
    fixed_pass = fixed[2]>=21 and sum(x>0 for x in per_site.values())>=4 and min(blocks)>0 and fixed[1]>=0
    check(bill["trials"]+bill["missing"]==30 and units["scores"]==36*bill["hours"])
    check(units["paid"]==36*bill["reads"] and units["ranks"]==35*bill["hours"])
    return dict(years=sequence,cost=bill,review=units,labels=["saved","hit_gain","wins","replaced"],
                transfers=pooled,worst_station_year=worst,comparisons=passes,
                longest=longest,finite=longest>=2,no_regression_E=no_regress,
                passed=longest>=2 and no_regress and all(passes.values()),untested=last["next"]["H"],
                fixed=dict(F_vs_M8=fixed,site_saved=per_site,block_saved=blocks,passed=fixed_pass))


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
