"""Finite-panel exact convex-hull test of nonanticipating random mixtures of the measured arms."""
from fractions import Fraction as F
from itertools import combinations
import hashlib
import json
from pathlib import Path
import time

HERE=Path(__file__).resolve().parent
ARMS=("state_only","head_only","joint")
FIELDS=("J","m0f0","m0f1","m1f0","m1f1","mesh")
TRIANGLE=((F(1),F(0),F(0)),(F(0),F(1),F(0)),(F(0),F(0),F(1)))
def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))
def six(x):
    return list(map(F,[x["J"],*x["risk_view_family"][0],*x["risk_view_family"][1],x["mesh"]]))
def clip(poly,vec):
    if not poly:return []
    new=[]
    for a,b in zip(poly,poly[1:]+poly[:1],strict=True):
        va,vb=dot(a,vec),dot(b,vec)
        if va<=0:new.append(a)
        if (va<0<vb) or (vb<0<va):
            t=va/(va-vb)
            new.append(tuple(x+t*(y-x) for x,y in zip(a,b,strict=True)))
    return list(dict.fromkeys(new))
def feasible(rows):
    poly=list(TRIANGLE)
    for row in rows:
        poly=clip(poly,row["v"])
        if not poly:break
    return poly
def solve(A,b):
    a=[list(row)+[v] for row,v in zip(A,b,strict=True)];n=len(a)
    for j in range(n):
        ii=next((i for i in range(j,n) if a[i][j]),None)
        if ii is None:return None
        a[j],a[ii]=a[ii],a[j]
        t=a[j][j];a[j]=[q/t for q in a[j]]
        for i in range(n):
            if i!=j:
                c=a[i][j];a[i]=[x-c*y for x,y in zip(a[i],a[j],strict=True)]
    return [r[-1] for r in a]
def dual(rows):
    k=len(rows)
    # Each normalized row has l1 norm one. Sign conclusions also hold in original units.
    a=[[v/sum(abs(q) for q in r["v"]) for v in r["v"]] for r in rows]
    conditions=[[F(i==j) for i in range(k)]+[F(0)] for j in range(k)]
    conditions += [[a[i][c] for i in range(k)]+[F(-1)] for c in range(3)]
    best=None
    for active in combinations(conditions,k):
        x=solve([[F(1)]*k+[F(0)],*active],[F(1)]+[F(0)]*k)
        if x is None or min(x[:-1])<0:continue
        totals=[sum(a[i][c]*x[i] for i in range(k)) for c in range(3)]
        if min(totals)>=x[-1] and (best is None or x[-1]>best[0]):best=x[-1],x[:-1],totals
    assert best is not None and best[0]>0
    return {"normalized_worst_violation_lower_bound":str(best[0]),"bound_approx":float(best[0]),
            "multipliers":list(map(str,best[1])),"three_weighted_violations":list(map(str,best[2]))}
def check(rows):
    poly=feasible(rows)
    if poly:
        # A single interior average of vertices is strict on every row for which any point is strict.
        center=tuple(sum(p[i] for p in poly)/len(poly) for i in range(3))
        return {"weakly_feasible":True,"vertices":[list(map(str,p)) for p in poly],"witness":list(map(str,center)),
                "all_objectives_strict":all(dot(center,r["v"])<0 for r in rows if r["metric"]=="J")}
    witness=None
    for k in (1,2,3):
        witness=next((x for x in combinations(rows,k) if not feasible(x)),None)
        if witness is not None:break
    assert witness is not None
    return {"weakly_feasible":False,"minimal_witness_rows":[{**r,"v":list(map(str,r["v"]))} for r in witness],"dual":dual(witness)}
def main():
    t=time.perf_counter_ns();cpu=time.process_time_ns()
    path=HERE/"FRESH-SUFFIX-RESULT.json";raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="6c7e8ed0b76a71d187f3fa764707fc632b58b7642911fc51184becfc9bc64e3f"
    old=json.loads(raw);rows=[]
    for r in old["readback"]["scored"]:
        metrics=r["metrics"];b=six(metrics["baseline"])
        for i,name in enumerate(FIELDS):
            rows.append({"k":r["k"],"model":r["model"],"metric":name,"v":[six(metrics[arm])[i]-b[i] for arm in ARMS]})
    scopes={}
    for name,subset in [("all",rows)]+[(str(m),[r for r in rows if r["model"]==m]) for m in (860201,860203)]:
        for measure in ("all_metrics","protected_only"):
            scopes[name+"_"+measure]=check([r for r in subset if measure=="all_metrics" or r["metric"]!="J"])
    per={str(k):check([r for r in rows if r["k"]==k]) for k in range(6)}
    result={"preregistration":"post hoc exact geometric diagnosis of the already disclosed prospective population; not a second confirmation",
         "original_result_sha256":hashlib.sha256(raw).hexdigest(),"new_score_calls":0,"new_trajectories":0,
         "rows":len(rows),"arms":ARMS,"scopes":scopes,"suffix_specific_hindsight":per,
         "interpretation":"For an ex ante random choice of a whole arm, expected losses are convex combinations of the measured losses; not an interpolation of weights or averaged predictions. Positive mass on unchanged baseline simply scales the nonbaseline changes.",
         "wall_ns":time.perf_counter_ns()-t,"cpu_ns":time.process_time_ns()-cpu}
    out=HERE/"FRESH-MIXTURE-GEOMETRY.json"
    with out.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps({k:(v["weakly_feasible"],v.get("dual",{}).get("bound_approx")) for k,v in scopes.items()}))
if __name__=="__main__":main()
