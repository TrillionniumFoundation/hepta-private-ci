"""Score the fixed two-factor decomposition. No future benchmark split is opened."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from division_fit import MODELS,PAIRS,PLAN,SEEDS
from gram_forecast import PHASES
from sense_prepare import HERE,check,digest,dump,put
from set_value_math import MASS
from set_value_score import actual
from set_value_surface import load_rows


def individual(rows,pred):
    points = []
    for j in range(5):
        returns = [actual(p[j],r[1]) for p,r in zip(pred,rows,strict=True)]
        group = F(sum(r[0]*v for r,v in zip(rows,returns,strict=True)),sum(r[0] for r in rows))
        false = sum(int(not r[1] and bool(p[j])) for p,r in zip(pred,rows,strict=True))
        missed = sum(int(bool(r[1]) and not p[j]) for p,r in zip(pred,rows,strict=True))
        points.append([sum(returns),returns.count(10000),str(group),false,missed])
    errs = [sum((MASS*int(r[1]==0)-p[j]*(1 if j==5 else 2))**2
                for p,r in zip(pred,rows,strict=True)) for j in (5,6,7)]
    return [points,errs]


def assess(gaps,p):
    return min(gaps[1:3])>=0 and gaps[0]>=(0 if p=="S" else 100)


def subtract(a,b):
    return [x-y for x,y in zip(a,b,strict=True)]


def describe(v):
    return [round(float(x),7) for x in v]


def examine(phase,rows,cases):
    n = len(rows)
    raw = {k:individual(rows,v) for k,v in cases.items()}
    summary = {}
    all_means = {}
    for method in MODELS:
        sample = [raw[f"{seed}_{method}"] for seed in SEEDS]
        means = {}
        for j,k in enumerate(PAIRS):
            cols = list(zip(*(a[0][j] for a in sample),strict=True))
            v = [sum(map(F,col))/len(sample) for col in cols]
            v[0] /= n
            means[k] = v
        all_means[method] = means
        delta = subtract(means["GP"],means["pool"])
        # First holds the member learner fixed, second the empty learner.
        first = subtract(means["GM"],means["LM"])
        second = subtract(means["LP"],means["LM"])
        interaction = subtract(subtract(means["GP"],means["LP"]),first)
        split = subtract(means["LM"],means["pool"])
        check([sum(t) for t in zip(first,second,interaction,split,strict=True)]==delta,"decomposition")
        brier = [round(sum(x[1][i] for x in sample)/(n*len(sample)*MASS**2),9) for i in range(3)]
        changes = [item[0][4][0]-item[0][0][0] for item in sample]
        summary[method] = dict(arms={k:describe(v) for k,v in means.items()},
                               effect=dict(factorization=describe(split),empty=describe(first),positive=describe(second),
                                           interaction=describe(interaction),all=describe(delta)),
                               exact_delta=list(map(str,delta)),mse=brier,paired=changes,
                               accept=assess(delta,phase),leads=all(means["GP"][0]>means[k][0] for k in PAIRS[1:4]))
    for source,other in [("extra","forest"),("forest","extra")]:
        gap = subtract(all_means[source]["GP"],all_means[other]["pool"])
        summary[source]["vs_other_pool"] = describe(gap)
    return dict(n=n,methods=summary),raw


def run(folder,analysis,dest):
    receipt = json.loads((HERE/"division_predict.json").read_bytes())
    check(receipt["fit"]==digest(HERE/"division_fit.json") and digest(HERE/"DIVISION_PLAN.md")==PLAN and
          receipt["source"]==digest(HERE/"division_predict.py") and receipt["choices"]==list(PAIRS),"locked")
    samples = {}
    for label,record in receipt["results"].items():
        check(digest(folder/label)==record["output"],"forecasts")
        samples[label] = json.loads((folder/label).read_bytes())
        check(sorted(samples[label])==list(PHASES),"restricted phases")
    check(len(samples)==16,"paired seeds")
    data,details = {},{}
    for p in PHASES:
        data[p],details[p] = examine(p,load_rows(analysis,p),{k:v[p] for k,v in samples.items()})
    put(dest,dump(dict(cells=PAIRS,order=["total","hits","macro","extra","missed"],rows=details)))
    passed = {k:all(r["methods"][k]["accept"] and (p=="S" or r["methods"][k]["leads"])
                    for p,r in data.items()) for k in MODELS}
    return dict(source=digest(Path(__file__)),forecast=digest(HERE/"division_predict.json"),
                order=PAIRS,order_mse=["pool","L","G"],rows=digest(dest),stages=data,passed=passed)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
