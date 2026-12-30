"""Check binomial decisions, ties, and the limits of transfer using exact arithmetic."""
import json
from math import comb
from pathlib import Path
from fractions import Fraction
import sys

sys.dont_write_bytecode=True
import numpy as np
from calibrate import ARMS, BUDGETS, HERE, check, digest, file, masks
from diagnose import CAL


def verify_family(cal):
    rows=cal["candidates"]
    check(len(rows)==210)
    check(set((v["score"],v["threshold_40"]) for v in rows)==
          {(k,t) for k in ARMS for t in [-40,*range(41)]})
    checks=0
    for item in rows:
        n,k=item["accepted"],item["errors"]
        for target in (1,5,10):
            numer=sum(comb(n,i)*target**i*(100-target)**(n-i) for i in range(k+1))
            passes=n>0 and 4200*numer<=100**n
            check(passes==(target in item["passing_targets"]))
            checks+=1
    for target in BUDGETS:
        chosen=cal["entries"][str(target)]["rules"]
        for name in (*ARMS,"automatic"):
            candidates=[x for x in rows if (name=="automatic" or x["score"]==name) and
                        target in x["passing_targets"]]
            winner=sorted(candidates,key=lambda e:(-e["accepted"],ARMS.index(e["score"]),-e["threshold_40"]))
            check(chosen[name]==(winner[0] if winner else None))
    return checks


def guard(study,percent):
    out={}
    for arm,mask in study["fixed"][str(percent)]["arms"].items():
        if arm=="conformal" or not mask["accepted"]:
            continue
        n=study["cohort"]["count"]
        required=max(Fraction(0),Fraction(mask["errors"],n)-Fraction(percent*mask["accepted"],100*n))
        out[arm]=dict(necessary_empirical_tv_if_source_satisfies_target=float(required),
                      exact=[required.numerator,required.denominator])
    return out


def tie_and_counterexample(cal):
    # Same input scores in both hypothetical domains, only the label changes.
    p=np.eye(10)*.85+.015
    q=np.eye(10)*.80+.02
    choice=cal["entries"]["5"]
    decisions,_=masks(q,p,choice["rules"],choice["conformal_threshold"])
    prediction=p.argmax(1)
    good=np.arange(10)
    bad=(good+1)%10
    check(np.array_equal(np.bincount(good),np.bincount(bad)))
    check(np.all(prediction==good) and np.all(prediction!=bad))
    check(all(decisions[name].all() for name in ("joint_margin","automatic")))
    # Identical bottom-rank calibration scores at the threshold must remain inside.
    m=(1797+1)*5//100
    scores=np.arange(1798,dtype=float)
    missed=sum(int(scores[i] < np.sort(np.delete(scores,i))[m-1]) for i in range(len(scores)))
    check(missed==m)
    scores[:m+1]=0
    tied=sum(int(scores[i] < np.sort(np.delete(scores,i))[m-1]) for i in range(len(scores)))
    check(tied<=m)
    return dict(counterexample=dict(n=10, both_accept=10, label_marginals_equal=True,
                                    input_scores_identical=True, original_errors=0, shifted_errors=10),
                rank_example=dict(n_including_new=1798, distinct_misses=missed,
                                  tied_misses=tied,maximum=m))


def run():
    cal=json.loads(file(HERE/"CALIBRATION.json",CAL))
    result=json.loads((HERE/"RESULTS.json").read_bytes())
    file(HERE/"diagnose.py",result["script"])
    file(HERE/"calibrate.py",cal["script"])
    fixed=result["semeion"]["fixed"]["5"]["arms"]
    tested=0
    for name,row in result["semeion"]["equal_count_5"].items():
        check(row["k"]==fixed[name]["accepted"] and row["errors"]==fixed[name]["errors"])
        for other,pair in row["comparisons"].items():
            expected=result["semeion"]["ranking"][other]["by_budget"][str(row["k"])]
            check(expected["errors"]==pair["errors"] and row["k"]==expected["accepted"])
            check(0<=pair["shared_errors"]<=min(pair["errors"],row["errors"]))
            tested+=1
    return dict(scope="post hoc verification, no new fitting",family_checks=verify_family(cal),
                equal_counts=tested,domain_diagnostics={str(k):guard(result["semeion"],k) for k in BUDGETS},
                controls=tie_and_counterexample(cal),sources={p:digest((HERE/p).read_bytes())
                                                      for p in ["RESULTS.json","check.py"]})


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
