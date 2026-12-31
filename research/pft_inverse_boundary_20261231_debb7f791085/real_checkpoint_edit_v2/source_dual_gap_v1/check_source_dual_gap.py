"""Exact source verification against independent small KKT optima."""
import argparse, hashlib, json, os, resource, time
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from source_dual_gap import assess

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def dot(a,b):
    return sum((x*y for x,y in zip(a,b,strict=True)),F(0))

def solve(a,b):
    n=len(b)
    a=[list(row)+[v] for row,v in zip(a,b,strict=True)]
    for j in range(n):
        pivot=next((i for i in range(j,n) if a[i][j]),None)
        if pivot is None:
            return None
        a[j],a[pivot]=a[pivot],a[j]
        scale=a[j][j]
        a[j]=[v/scale for v in a[j]]
        for i in range(n):
            if i!=j:
                scale=a[i][j]
                a[i]=[v-scale*z for v,z in zip(a[i],a[j],strict=True)]
    return tuple(row[-1] for row in a)

def expanded(c):
    h,w,r,p,lam=(c[k] for k in ("h","weights","target","prior","regularizer"))
    d=len(p)
    q=[[sum((v*row[i]*row[j] for row,v in zip(h,w,strict=True)),F(0))
        +(lam if i==j else 0) for j in range(d)] for i in range(d)]
    b=[sum((v*row[i]*y for row,v,y in zip(h,w,r,strict=True)),F(0))+lam*p[i] for i in range(d)]
    constant=(dot(w,[y*y for y in r])+lam*dot(p,p))/2
    return q,b,constant

def value(q,b,c,x):
    return dot(x,[dot(row,x) for row in q])/2-dot(b,x)+c

def oracle(c):
    k,eps=c["k"],c["epsilon"]
    q,b,constant=expanded(c)
    d=len(b)
    found=[];faces=0;singular=0
    for states in product((-1,0,1),repeat=len(k)):
        active=[j for j,state in enumerate(states) if state]
        a=[row[:]+[k[j][i] for j in active] for i,row in enumerate(q)]
        a += [k[j][:]+[F(0)]*len(active) for j in active]
        z=solve(a,b[:]+[states[j]*eps[j] for j in active])
        faces += 1
        if z is None:
            singular += 1
            continue
        x,nu=z[:d],z[d:]
        if any(abs(dot(row,x))>e for row,e in zip(k,eps,strict=True)):
            continue
        if any(eps[j]>0 and states[j]*v<0 for j,v in zip(active,nu,strict=True)):
            continue
        need(all(dot(q[i],x)-b[i]+sum((k[j][i]*v for j,v in zip(active,nu,strict=True)),F(0))==0
                 for i in range(d)),"Oracle stationarity")
        found.append((x,value(q,b,constant,x)))
    need(found and all(z==found[0] for z in found),"Unique oracle optimum")
    return *found[0],{"faces":faces,"singular_faces_skipped":singular,"qualifying_faces":len(found)}

def fenchel(c,x,nu):
    h,w,r,k,p,eps,lam=(c[n] for n in ("h","weights","target","k","prior","epsilon","regularizer"))
    u=[v*(dot(row,x)-y) for row,v,y in zip(h,w,r,strict=True)]
    q=[sum((row[j]*v for row,v in zip(h,u,strict=True)),F(0))
       +sum((row[j]*v for row,v in zip(k,nu,strict=True)),F(0)) for j in range(len(x))]
    return (-dot(u,r)-sum((a*a/b for a,b in zip(u,w,strict=True) if b>0),F(0))/2
            +dot(q,p)-dot(q,q)/(2*lam)-dot(eps,[abs(v) for v in nu]))

def fractions(v):
    return [fractions(x) for x in v] if type(v) is list else F(v)

def fixtures():
    rows=[
      ("scalar_box",[[1]],[3],[1],[[1]],[1],[0],1),
      ("scalar_equality",[[1]],[3],[1],[[1]],[0],[0],1),
      ("box_2d",[[1,2],[-1,1],[0,1]],[1,-2,F(1,2)],[1,F(1,2),0],
       [[1,0],[1,1]],[F(1,2),1],[F(1,4),F(-1,4)],F(1,2)),
      ("mixed_3d",[[1,2,-1],[0,1,1]],[1,-1],[F(1,2),2],
       [[1,0,1],[0,1,-1]],[0,F(1,2)],[0,F(1,4),F(-1,2)],2),
      ("dependent_equalities",[[1,0],[0,1]],[1,2],[1,1],[[1,1],[2,2]],[0,0],[0,0],1),
      ("no_data_no_protection",[],[],[],[],[],[F(1,2),F(-1,4)],F(3,2)),
      ("zero_weight_zero_protection",[[1,1]],[1],[0],[[0,0]],[0],[F(1,2),F(1,2)],1)]
    names=("h","target","weights","k","epsilon","prior","regularizer")
    return [(row[0],{k:fractions(v) for k,v in zip(names,row[1:],strict=True)}) for row in rows]

def encode(v):
    if type(v) is F:
        return {"numerator":str(v.numerator),"denominator":str(v.denominator)}
    if type(v) is dict:
        return {k:encode(x) for k,x in v.items()}
    if type(v) in (list,tuple):
        return [encode(x) for x in v]
    return v

def run():
    cases=fixtures();total=feasible=infeasible=assertions=0;rows=[]
    grid=(F(-1,2),F(0),F(1,2))
    for name,c in cases:
        optimum,optimal,counts=oracle(c)
        q,b,constant=expanded(c)
        points=list(product(grid,repeat=len(c["prior"])))
        if all(v.denominator&(v.denominator-1)==0 for v in optimum) and optimum not in points:
            points.append(optimum)
        records=0
        for x in points:
            for nu in product((F(-2),F(0),F(2)),repeat=len(c["k"])):
                result=assess(**c,point=x,multiplier=nu)
                total+=1;records+=1
                need(total<=490,"Logical assessment budget")
                need(result["objective"]==value(q,b,constant,x),"Independent objective")
                need(result["unconditional_lower_bound"]<=optimal,"Lower bound")
                need(result["unconditional_lower_bound"]==fenchel(c,x,nu),"Fenchel identity")
                assertions+=3
                if result["exact_feasible"]:
                    feasible+=1
                    diff=[a-b for a,b in zip(x,optimum,strict=True)]
                    distance=dot(diff,diff);gap=result["objective"]-optimal
                    need(0<=gap<=result["gap_upper_bound"],"Gap bound")
                    need(distance<=2*gap/c["regularizer"]<=result["distance_squared_upper_bound"],
                         "Physical distance bound")
                    assertions+=2
                else:
                    infeasible+=1
                    need(result["gap_upper_bound"] is None and result["distance_squared_upper_bound"] is None,
                         "Infeasible bound forbidden")
                    assertions+=1
        rows.append({"name":name,"checks":records,"exact_optimum":optimum,
                     "exact_optimal_objective":optimal,"oracle":counts})
    scalar=cases[0][1];equality=cases[1][1]
    upper=assess(**scalar,point=[F(1)],multiplier=[F(1)])
    need(upper["gap_upper_bound"]==0 and upper["unconditional_lower_bound"]==F(5,2),"Boundary sign")
    tiny=F(1,2**80)
    invalid=assess(**equality,point=[tiny],multiplier=[F(3)])
    need(not invalid["exact_feasible"] and invalid["gap_upper_bound"] is None
         and invalid["objective_minus_lower"]==2*tiny*tiny-3*tiny<0,"Exact equality violation")
    tolerant=assess(**{**equality,"epsilon":[tiny]},point=[tiny],multiplier=[F(3)])
    need(tolerant["exact_feasible"] and tolerant["gap_upper_bound"]==2*tiny*tiny,
         "Explicit tolerance is a different problem")
    radius=assess(**scalar,point=[F(1,2)],multiplier=[F(0)],radius_squared=F(0))
    need(radius["exact_protection_feasible"] and not radius["exact_radius_feasible"]
         and radius["gap_upper_bound"] is None,"Radius feasibility")
    assertions+=4
    huge=F(2**255);small=F(1,2**256)
    extreme={"h":[[huge]],"target":[huge],"weights":[huge],"k":[],"epsilon":[],
             "prior":[-huge],"regularizer":small}
    optimum,optimal,extreme_oracle=oracle(extreme)
    for x in ([huge],[small]):
        result=assess(**extreme,point=x,multiplier=[])
        need(result["unconditional_lower_bound"]<=optimal,"Extreme lower bound")
        need(result["unconditional_lower_bound"]==fenchel(extreme,x,[]),"Extreme Fenchel identity")
        need(result["objective"]-optimal<=result["gap_upper_bound"],"Extreme gap")
        need(dot([x[0]-optimum[0]],[x[0]-optimum[0]])<=result["distance_squared_upper_bound"],
             "Extreme distance")
        assertions+=4
    base={**scalar,"point":[F(0)],"multiplier":[F(0)]}
    mutations=[
      {"regularizer":F(0)},{"regularizer":F(-1)},{"weights":[F(-1)]},{"epsilon":[F(-1)]},
      {"point":[0.0]},{"point":[True]},{"point":[F(1,3)]},{"point":[F(2**257)]},
      {"point":[F(1,2**257)]},{"point":[]},{"multiplier":[]},{"h":[[F(1),F(2)]]},
      {"h":[[F(1)]]*225},{"k":[[F(1)]]*113},{"point":[F(0)]*769},{"radius_squared":F(-1)}]
    rejected=0
    for change in mutations:
        try:
            assess(**{**base,**change})
        except ValueError:
            rejected+=1
        else:
            raise AssertionError("Malformed input accepted: "+str(change))
    need(rejected==16,"Refusal count")
    return {"schema":"pft.source-dual-gap-qualification.v1","status":"PASSED_EXACT_SMALL_QUALIFICATION",
      "source_assessments_against_independent_oracle":total,"feasible_assessments":feasible,
      "infeasible_assessments":infeasible,"exact_comparison_assertions":assertions,
      "explicit_boundary_cases":4,"extreme_dyadic_cases":2,"profile_refusals":rejected,"cases":rows,
      "tiny_equality_counterexample":{"point":tiny,"epsilon":F(0),
         "objective_minus_lower":invalid["objective_minus_lower"],"gap_upper_bound":None},
      "extreme_oracle":extreme_oracle,"new_model_loads":0,"new_model_forwards":0,
      "real_checkpoint_assessments":0,"physical_distributed_workers":0,"hia_native_calls":0,
      "scope":"Small exact independent KKT oracle. Actual frozen checkpoint verification remains pending."}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    w,c=time.monotonic(),time.process_time()
    result=run()
    result["cost"]={"entry_cpu_seconds":time.process_time()-c,"entry_wall_seconds":time.monotonic()-w,
      "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    result["source_sha256"]={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
      for name in ("source_dual_gap.py","check_source_dual_gap.py")}
    raw=(json.dumps(encode(result),sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode()
    need(len(raw)<=65536,"Result byte bound")
    with args.output.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"status":result["status"],"assessments":result["source_assessments_against_independent_oracle"],
      "refusals":result["profile_refusals"],"cost":result["cost"]},sort_keys=True),flush=True)
