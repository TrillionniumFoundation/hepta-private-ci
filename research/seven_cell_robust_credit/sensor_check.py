"""Verify every charged action. Compare viable and hindsight-only policies."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from cache_audit import NAMES,check
from cache_tasks import HERE
from sensor_reference import N,host,prepare,route


def bound(rows,base):
    columns = []
    for bucket in rows:
        n = len(bucket)
        k = sum(abs(x-y)>20 for h,x,y in bucket)
        columns.append([(sum(abs(x-y) for h,x,y in bucket),n-k,0),(20*n,k,n)])
    trials = []
    for mask in product(range(2),repeat=8):
        score = [sum(v) for v in zip(*(column[t] for column,t in zip(columns,mask,strict=True)),strict=True)]
        trials.append(dict(mask="".join(map(str,mask)),loss=score[0],correct=score[1],reads=score[2]))
    def best(candidates):
        return min(candidates,key=lambda r:(r["loss"],-r["correct"],r["reads"]),default=None)
    allowed = [r for r in trials if r["reads"]<=base["reads"] and r["correct"]>=base["correct"]]
    return dict(best=best(trials),within=best(allowed),count=len(allowed),
                lower=sum(r["loss"]<base["loss"] for r in allowed))


def review(path,work):
    chrono,table,plan,probes = prepare(path)
    actual = json.loads((HERE/"sensor_owner.json").read_bytes())
    check(host(table,plan,"value")==actual)
    call = json.loads((HERE/"sensor_calls.json").read_bytes())
    check(call["cold_equal"] and (work/"first").read_bytes()==(work/"cold").read_bytes())
    report = call["one"]
    check(report["plan"]==plan and report["probes"]==probes)
    check(sha256((work/"first").read_bytes()).hexdigest()==report["trace"])
    total = Counter()
    stats = {}
    seen = set()
    with (work/"first").open("rb") as src:
        for stamp,i,h,x,y in chrono:
            key,slots,results = json.loads(src.readline())
            check(key==h and h not in seen)
            seen.add(h)
            check(slots=={m:route(m,t["grid"],i,x) for m,t in table.items()} and set(results)==set(table))
            for m,t in table.items():
                flags,cut = t["fixed"][slots[m]]
                expect = dict(zip(NAMES,flags+[int(x>cut)],strict=True))
                expect["pooled"] = int(x>t["cut"])
                for route_name,mask in t["cross"].items():
                    if m==route_name:
                        check(expect["loss"]==mask[slots[m]])
                    else:
                        expect[route_name] = mask[slots[route_name]]
                check(set(results[m])==set(expect))
                for name,expected in expect.items():
                    result = results[m][name]
                    check((type(result) is int and result==y) if expected else result is None)
                    total[m+"."+name] += int(expected)
                    r = stats.setdefault(m,{}).setdefault(name,Counter())
                    r["reads"] += int(expected)
                    r["correct"] += int(expected==(abs(x-y)>20))
                    r["loss"] += 20 if expected else abs(x-y)
        check(not src.read())
    check(len(seen)==report["tasks"]==8519 and len(total)==48)
    check(dict(total)==report["billing"] and report["total"]==sum(total.values())==report["bytes"]//4)
    old = json.loads((HERE/"cache_audit.json").read_bytes())["arms"]
    check(all(stats["clock"][k]==r for k,r in old.items()))
    base = old["threshold"]
    def better(r):
        return r["loss"]<base["loss"] and r["correct"]>=base["correct"] and r["reads"]<=base["reads"]
    bounds = {k:bound(t["parts"][2],base) for k,t in table.items()}
    cross = {k:{q:v["loss" if q==k else q] for q in N} for k,v in stats.items()}
    return dict(totals=stats,cross=cross,limits=bounds,tasks=len(seen),measured=report["total"],
                baseline=base,beats=[m+"."+name for m,d in stats.items() for name,r in d.items() if better(r)],
                owner=actual["transcript"],native_bits=len(seen)*(3+2+1))


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
