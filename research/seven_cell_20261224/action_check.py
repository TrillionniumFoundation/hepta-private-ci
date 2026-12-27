"""Exact paired Brier comparisons on the archived task ledger. No model refitting."""
from fractions import Fraction
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path

from action_study import ARMS, BASE, EXPERT, PARTS, Q, ensure

HERE = Path(__file__).resolve().parent


def pair(cost, i, j):
    # Positive advantage means the challenger i improves on control j.
    delta = [Fraction(r[2+j]-r[2+i], r[1]*Q**2) for r in cost]
    total = sum(delta)
    sign = (total > 0) - (total < 0)
    remaining = abs(total)
    removed = 0
    for d in sorted((d*sign for d in delta),reverse=True):
        if remaining <= 0:
            break
        removed += 1
        remaining -= d
    return dict(advantage=float(total/len(cost)), wins=sum(d>0 for d in delta),
                ties=sum(d==0 for d in delta), losses=sum(d<0 for d in delta),
                min_deletions_to_erase=removed if removed<len(cost) else None)


def inspect():
    score = json.loads((HERE/"action_score.json").read_bytes())
    raw = gzip.decompress((HERE/"action_statistics.json.gz").read_bytes())
    ensure(sha256(raw).hexdigest()==score["ledger_sha256"],"loss ledger")
    data = json.loads(raw)
    ensure(data["columns"]==["task_digest","n",*ARMS],"loss columns")
    results, keys = {}, []
    for teacher, rows in data["teachers"].items():
        keys.append([r[0] for r in rows])
        s = score["teachers"][teacher]
        n = sum(r[1] for r in rows)
        ensure(len(rows)==len(set(keys[-1]))==114 and n==s["steps"],"task counts")
        ensure(all(len(r)==len(ARMS)+2 and type(r[1]) is int and r[1]>0 and
                   all(type(a) is int and 0<=a<=r[1]*Q**2 for a in r[2:]) for r in rows),"bounds")
        ts = {}
        for i,name in enumerate(ARMS):
            val = sum(Fraction(r[i+2], r[1]*Q**2) for r in rows)
            ts[name]=val
            z = s["scores"][name]
            u = sum(r[i+2] for r in rows)
            ensure(u==z["steps_q44"] and u/(n*Q**2)==z["step_brier"]
                   and abs(val/len(rows)-z["task_brier"])<1e-14, "score")
        for field, names in (("soft15",PARTS),("soft21",EXPERT)):
            cheapest = min(names,key=ts.get)
            lag = ts[field]-ts[cheapest]
            ensure(s["aggregate"][field]["best"]==cheapest and
                   abs(lag-s["aggregate"][field]["regret"])<1e-12 and
                   lag<=2*math.log(len(names))+len(rows)/Q,"bound")
        comparisons = {a:pair(rows,ARMS.index("soft21"),ARMS.index(a)) for a in (*BASE,"0000","0123")}
        failed = [a for a in comparisons if ts["soft21"]>=ts[a]]
        ensure(s["primary_failed_against"]==failed,"primary")
        results[teacher] = comparisons
    ensure(len(keys)==3 and all(set(o)==set(keys[0]) for o in keys),"shared tasks")
    ensure(all(o==keys[0] for o in keys)==score["same_order"],"order")
    ensure(score["primary_pass"]==all(d["advantage"]>0 for v in results.values() for d in v.values()),
           "overall")
    return results


if __name__=="__main__":
    print(json.dumps(inspect(),indent=2,sort_keys=True))
