"""Open previously exposed B/C/S outcomes only after every prediction artifact is bound."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from gram_forecast import PHASES,RULES
from gram_train import KINDS,LOCK,MODELS,SEEDS
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_math import MASS
from set_value_score import actual
from set_value_surface import load_rows


def metrics(rows,answers):
    wsum = sum(x[0] for x in rows)
    result = []
    for j in range(3):
        scores = [actual(item[j],r[1]) for r,item in zip(rows,answers,strict=True)]
        macro = F(sum(r[0]*s for r,s in zip(rows,scores,strict=True)),wsum)
        result.append([sum(scores),scores.count(10000),str(macro)])
    return result


def combined(values):
    return [sum(sum_scores)/len(values) for sum_scores in zip(*[list(map(F,line)) for line in values],strict=True)]


def report(entries,start,n):
    selected = [entries[k] for k in start]
    mean = combined([x[0] for x in selected])
    return dict(mean=[str(a) for a in mean],per_question=round(float(mean[0]/(n*10000)),8),
                hits=float(mean[1]),group_average=round(float(mean[2]/10000),8))


def gap(target,control,n,floor):
    diff = [F(x)-F(y) for x,y in zip(target["mean"],control["mean"],strict=True)]
    return dict(total=str(diff[0]),per_question=round(float(diff[0]/n),5),hits=str(diff[1]),
                macro=str(diff[2]),pass_all=diff[0]>=floor*n and min(diff[1:])>=0)


def compare(traces,phase,rows):
    n = len(rows)
    raw = {}
    predictions = {}
    calibration = {}
    for name,values in traces.items():
        raw[name] = metrics(rows,values)
        predictions[name] = [x[0] for x in values]
        calibration[name] = sum((pred[-1]-MASS*int(row[1]==0))**2 for pred,row in zip(values,rows,strict=True))
    prior = json.loads((HERE/f"set_value_{phase}.json").read_bytes())["totals"]
    for k,result in zip(RULES,raw["731_extra_raw"],strict=True):
        check(result==[prior[k]["total"],prior[k]["hits"],prior[k]["group_fraction"]],"older score")
    groups = {}
    for method in MODELS:
        def keys(kind):
            return [f"{k}_{method}_{kind}" for k in SEEDS]
        values = {kind:report(raw,keys(kind),n) for kind in KINDS}
        audit = {}
        for kind in ("raw","padded","identity"):
            changes = Counter()
            for a,b in zip(keys("dice"),keys(kind),strict=True):
                for m,t,row in zip(predictions[a],predictions[b],rows,strict=True):
                    if m!=t:
                        changes["all"] += 1
                        changes["zero"] += int(not m or not t)
                        x,y = actual(m,row[1]),actual(t,row[1])
                        changes["better" if x>y else "equal" if x==y else "worse"] += 1
                d = raw[a][0][0]-raw[b][0][0]
                changes["seed_plus" if d>0 else "seed_equal" if d==0 else "seed_minus"] += 1
            audit[kind] = dict(gap(values["dice"],values[kind],n,0 if phase=="S" else 100),
                               differences=changes)
        for k in KINDS:
            values[k]["empty_mse"] = round(sum(calibration[s] for s in keys(k))/(len(SEEDS)*n*MASS**2),10)
        groups[method] = dict(joint=values,paired=audit,
                              pass_all=all(audit[k]["pass_all"] for k in ("padded","identity")))
    return raw,dict(n=n,methods=groups)


def run(forecast,analysis,dest):
    receipt = json.loads((HERE/"gram_forecast.json").read_bytes())
    check(receipt["source"]==digest(HERE/"gram_forecast.py") and receipt["fit"]==digest(HERE/"gram_train.json")
          and LOCK==digest(HERE/"GRAM_PLAN.md"),"freeze")
    check(len(receipt["outputs"])==64,"seeds")
    traces = {}
    for k,r in receipt["outputs"].items():
        check(digest(forecast/k)==r["output"],"sealed predictions")
        traces[k] = json.loads((forecast/k).read_bytes())
        check(sorted(traces[k])==list(PHASES),"test scope")
    details,groups = {},{}
    for phase in PHASES:
        details[phase],groups[phase] = compare({k:x[phase] for k,x in traces.items()},phase,load_rows(analysis,phase))
    put(dest,dump(dict(methods=RULES,columns=["total","hits","macro"],rows=details)))
    return dict(code=digest(Path(__file__)),predictions=digest(HERE/"gram_forecast.json"),
                file=digest(dest),phases=groups,passed={m:all(g["methods"][m]["pass_all"]
                       for g in groups.values()) for m in MODELS})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
