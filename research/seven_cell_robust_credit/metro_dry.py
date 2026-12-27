"""No city measurements. Check tie order, empty sites, budget, time and adapter equivalence."""
from itertools import product
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from deferred_check import wire
from grow_learn import threshold
from grow_reserve import points
from grow_stage import boost
from hour_numeric import Kernel
from metro_apply import predictions
from metro_fit import MENU,search
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def exercise(api,lib):
    reports = []
    for j in range(4):
        flags,raw,train,library,req = {},{},{},{},{}
        year = 2016+j
        for i in range(5):
            key = f"S{i}_{year}"
            def season(month):
                return [[f"{year}-{month:02}-{d:02}T{h:02}",(i+h*d+month*17)%300 if j else 0]
                        for d,h in product(range(1,27),range(24)) if h!=d+i]
            before = season(5)
            raw[key] = before,{s:(3*x+33*i)%83 for s,x in before}
            train[key] = dict(cut=threshold(before))
            library[key] = sorted(points(before,api).values())
            flags[key] = [int(j==1 or (i+k+j)%3==0 and j>=2) for k in range(8)]
            if j!=3 or i!=3:
                req[key] = season(9)
        model = flags,library,train
        entry,_ = search(year,raw,model,api,lib)
        teacher,_ = boost(train,raw,api)
        info = dict(years={str(year):entry})
        result,_ = predictions(req,info,model,teacher,api)
        ids = result["positions"]
        for k,rows in req.items():
            for name in ("M8","R"):
                chosen = entry["search"][name]["policy"]
                check(ids[k]["E_"+name]==ids[k][chosen])
            if j<=1:
                check(all(ids[k][m]==list(range(len(rows)*j)) for m in ("boost","old","X",*MENU)))
        reports.append(dict(action=digest(wire(result)),search=digest(wire(entry)),
                            tasks=sum(map(len,req.values())),audit=result["allocated"]))
    return reports


if __name__=="__main__":
    api = Kernel(Path(sys.argv[1]))
    try:
        with threadpool_limits(limits=1):
            print(json.dumps(exercise(api,engine(Path(sys.argv[2]))),sort_keys=True,indent=2))
    finally:
        api.close()
