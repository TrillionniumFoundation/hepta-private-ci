"""Reconstruct scores, task blocking and mixture accounting from released task aggregates."""
import hashlib
import json
import math
from pathlib import Path
import random
import sys

BASE = Path(__file__).resolve().parent
ORDER = ("claude","gpt","mini","o4")
MODELS = ("local","airline","retail","both","role","adaptive","omit_airline","omit_retail")


def check(ok):
    if not ok:
        raise ValueError("aggregate check failed")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def average(terms):
    terms = list(terms)
    check(bool(terms))
    return math.fsum(terms)/len(terms)


def gains(v,i=0):
    return [v[i][j]-v[5][j] for j in range(3)]


def summary(blocks):
    if not blocks:
        return None
    return [average(gains(row)[j] for row in blocks) for j in range(3)]


def stats(trace,info):
    dims = info["dims"]
    check(dims["trials"] == 4*dims["tasks"] and dims["scored"] == sum(r[1] for r in trace))
    check(len(trace) == dims["tasks"]-dims["empty"])
    check([t[0] for t in trace] == sorted({t[0] for t in trace}))
    data = {}
    cumulative = [0.0]*8
    peak = -float("inf")
    for tid,n,scores in trace:
        check(type(tid) is int and 0<=tid<dims["tasks"] and type(n) is int and n>0 and len(scores)==8)
        for i,(loss,brier,error) in enumerate(scores):
            check(0<=loss<=math.log(128)+1e-13 and 0<=brier<=1 and 0<=error<=1)
            check(abs(n*error-round(n*error))<1e-8)
            cumulative[i] += loss
        x = cumulative[5]
        floor = min(cumulative[:4])
        bound = floor-math.log(math.fsum((.5 if j==0 else 1/6)*math.exp(floor-cumulative[j])
                                    for j in range(4)))
        check(x <= bound+1e-9)
        peak = max(peak,x-min(cumulative[j]+math.log(2 if j==0 else 6) for j in range(4)))
        data[tid] = scores
    check(abs(peak-info["info"]["peak_minus_bound"]) < 1e-9)
    z = [(3 if i==0 else 1)*math.exp(floor-cumulative[i]) for i in range(4)]
    check(max(abs(x/sum(z)-p) for x,p in zip(z,info["info"]["final"],strict=True))<1e-10)
    panels = list(data.values())
    d = summary(panels)
    ok = d[0]>0 and d[1]>0 and d[2]>=0
    signed = [gains(r)[0] for r in panels]
    return data,dict(n=len(data),positions=dims["scored"],pass_all=ok,
                     task_wins_ties_losses=[sum(x>0 for x in signed),signed.count(0.),sum(x<0 for x in signed)],
                     task_means={label:[average(r[i][j] for r in panels) for j in range(3)]
                                 for i,label in enumerate(MODELS)},
                     gains=d,first_ten=summary(panels[:10]),later=summary(panels[10:]),
                     minus_airline_minus_full=[average(gains(r,6)[j] for r in panels) for j in range(3)],
                     minus_retail_minus_full=[average(gains(r,7)[j] for r in panels) for j in range(3)],
                     max_regret_minus_limit=peak)


def score(root):
    run = json.loads((root/"transfer_run.json").read_bytes())
    check(run["plan"]=="1e699a75a410f0c418e3814cf52e51867f2db3d6" and
          run["metrics"]==["logloss","brier","error"] and tuple(run["predictors"])==MODELS)
    check(set(run["panels"])==set(ORDER) and not run["external_consumption"] and not run["settlement"])
    for n in ("transfer_input.py","transfer_sources.json","transfer_collect.py","transfer_forecast.py",
              "transfer_score.py","TRANSFER_PLAN.md"):
        check(digest(BASE/n) == run["scripts"][n])
    blocks, panels = {}, {}
    for k in ORDER:
        p = root/("transfer_"+k+".json")
        info = run["panels"][k]
        check(digest(p)==info["digest"] and p.stat().st_size == info["bytes"])
        blocks[k],panels[k] = stats(json.loads(p.read_bytes()),info)
    ids = sorted(set.intersection(*(set(v) for v in blocks.values())))
    check(ids)
    diffs = {k:[gains(blocks[k][g])[0] for g in ids] for k in ORDER}
    randomizer = random.Random(29137)
    draws = {k:[] for k in ORDER}
    for _ in range(2000):
        sample = [randomizer.randrange(len(ids)) for _ in ids]
        for k in ORDER:
            draws[k].append(average(diffs[k][i] for i in sample))
    for k in ORDER:
        seq = sorted(draws[k])
        panels[k]["descriptive_logloss"] = [seq[49],seq[1949]]
    return {"run":digest(root/"transfer_run.json"),"panels":panels,"common":len(ids),
            "all_pass":all(r["pass_all"] for r in panels.values()), "consumers":0}


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])),allow_nan=False,sort_keys=True,separators=(",",":")))
