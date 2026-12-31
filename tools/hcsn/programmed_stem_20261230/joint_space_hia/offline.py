"""Offline aggregate checks. Requires the prior sealed directory only."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math

D = Path(__file__).resolve().parent
OLD = D.parent/"joint_renewal_hia"


def check(v):
    if not v:
        raise ValueError("spatial receipt")


def verify():
    data = json.loads((D/"SPACE_REPLAY.json").read_text())
    times = json.loads((D/"TIMES.json").read_text())
    lock = (OLD/"REVIEW.sha256").read_bytes()
    check(hashlib.sha256(lock).hexdigest()==data["frozen"])
    for line in lock.decode().splitlines():
        signature,name = line.split("  ")
        check(hashlib.sha256((OLD/name).read_bytes()).hexdigest()==signature)
    prior = json.loads((OLD/"REPLAY.json").read_text())
    check(data["build"]==prior["build"]==times["build"])
    check(data["inputs"]==times["inputs"] and len(times["records"])==8)
    check(times["start"]["threads"]==times["end"]["threads"]==1)
    combined = {}
    total = dict(basis=0,steps=0,words=0,defects=0)
    K = data["scale"]
    check(K==10**21)
    for panel in prior["panels"]+data["panels"]:
        mode = panel["mode"]
        if mode=="half":
            continue
        m,L = panel["m"],panel["L"]
        check(m==9*L+5 and len(panel["runs"])==2)
        result = combined.setdefault(mode,{})
        new = mode in ("center","quadratic")
        if new:
            check(panel["checked_basis"]==m and panel["defect_cells"]==6*L*m)
            total["basis"] += m
            total["defects"] += panel["defect_cells"]
            check(panel["changes"]["changed"]<=panel["changes"]["active_rows"]==8*L+4)
        for r in panel["runs"]:
            check(r["steps"]==6*L and r["words"]==r["steps"]*(4*m+5))
            if new:
                total["words"] += r["words"]
                total["steps"] += r["steps"]
            check([x["k"] for x in r["metrics"]]==[L,3*L,6*L])
            for v in r["metrics"]:
                t = v["k"]
                check(v["native_deviation"]<=v["native_bound"])
                check(v["tv"]<=v["accumulated_tv_bound"]<=math.ceil(F(K*m*t,4*2**48)))
                check(v["reward_error"]<=v["reward_bound"]<=math.ceil(F(K*m*t*(t-1),8*2**48)))
                check(v["stored_bound"]+v["reward_bound"]-v["native_bound"] in (0,1))
                limit = K//(50 if L==4 else 100)
                check((v["native_bound"]<=limit)==v["native_bound_within_cap"])
                key = (panel["key"].split("_")[-2],L,r["initial"],t)
                check(key not in result)
                result[key] = v
    check(set(combined)=={"original","moment","center","quadratic"})
    check(total==dict(basis=708,steps=864,words=228960,defects=28080))
    q = combined["quadratic"]
    for mode,tab in combined.items():
        check(q.keys()==tab.keys() and len(tab)==36)
        summary = data["summary"][mode]
        deviation = [v["native_deviation"] for v in tab.values()]
        measures = [sum(deviation),max(deviation)]
        for L in (4,8):
            measures.append(max(v["native_bound"] for k,v in tab.items() if k[1]==L))
        check(summary["sum_max_coarse_fine"]==measures)
        check(summary["fit"]==sum(v["native_bound_within_cap"] for v in tab.values()))
        for relation,compare in [("worse",lambda a,b:a>b),("equal",lambda a,b:a==b)]:
            indices = [[f"{key[0]}_{key[1]}",*key[2:]] for key in sorted(tab)
                       if compare(q[key]["native_deviation"],tab[key]["native_deviation"])]
            check(indices==summary["quadratic_"+relation])
    return total


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
