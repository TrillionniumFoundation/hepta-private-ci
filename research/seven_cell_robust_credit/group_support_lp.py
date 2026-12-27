"""Numerical cross-check. Proof of the exclusions uses the separate exact-integer program."""
import json

from scipy.optimize import linprog

from group_support import report
from price_memory_review import check,load


def feasible(data,i):
    constraints = []
    for j,row in enumerate(data):
        if i==j:
            continue
        d = [v-u for v,u in zip(data[i],row,strict=True)]
        scale = max(1,max(map(abs,d)))
        constraints.append([x/scale for x in d]+[int(j<i)])
    fit = linprog([0,0,0,0,-1],A_ub=constraints,b_ub=[0]*len(constraints),A_eq=[[1,1,1,1,0]],
                  b_eq=[1],bounds=(0,1),method="highs")
    check(fit.status in (0,2))
    return fit.success and -fit.fun>1e-8


if __name__=="__main__":
    ref = load("group_support.json")
    for label in ref:
        observed = report(label,feasible)
        check(json.loads(json.dumps(observed))==ref[label])
    print(json.dumps(ref,sort_keys=True,indent=2))
