"""One forward weight for every constituent. Rival mixtures may depend on the constituent."""
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import numpy as np
import resource
import sys
import json
from scipy.optimize import linprog
from .prices import HERE,pareto,solve_basis,check
from .mix import menus,envelope


def weighted(cost,gains,side,t):
    incidence=np.column_stack((1-side,side))
    full=np.column_stack((cost,incidence))
    objective=np.r_[np.zeros(6),float(-t),float(t-1)]
    result=linprog(objective,full,gains,bounds=[(0,None)]*6+[(None,None)]*2,method="highs-ds",
                   options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
    check(result.success)
    nonzero=np.flatnonzero(-result.ineqlin.marginals>1e-13)
    zero_cols=np.flatnonzero(result.lower.marginals[:6]<1e-7)
    rows=[*incidence[nonzero].T.tolist(),*cost[nonzero][:,zero_cols].T.tolist()]
    target=[t.numerator,t.denominator-t.numerator]+[0]*len(zero_cols)
    raw=solve_basis(rows,target)
    if raw is None:
        return None
    alpha=[x/t.denominator for x in raw]
    if not alpha or min(alpha)<0 or sum(alpha)!=1:
        return None
    for row,val in zip(rows,target):
        check(sum(q*z for q,z in zip(alpha,row))==F(val,t.denominator))
    if any(sum(a*int(cost[j,k]) for j,a in zip(nonzero,alpha))<0 for k in range(6)):
        return None
    upper=sum(a*int(gains[j]) for j,a in zip(nonzero,alpha))
    # Supporting line for the next direction. Used for suggestions only.
    active=np.flatnonzero(result.x[:6]>1e-12)
    tight=np.flatnonzero(result.ineqlin.residual<1e-7)
    basis=solve_basis(full[tight][:,[*active,6,7]].tolist(),gains[tight])
    if not basis or min(basis[:-2],default=F(0))<0:
        rates=[F(float(max(x,0))).limit_denominator(10**8) for x in result.x[:6]]
    else:
        rates=[F(0)]*6
        for i,x in zip(active,basis):
            rates[i]=x
    cooked=[int(g)-sum(int(v)*rate for v,rate in zip(a,rates)) for a,g in zip(cost,gains)]
    support=[min(y for y,d in zip(cooked,side) if d==j) for j in range(2)]
    check(t*support[0]+(1-t)*support[1]<=upper)
    return upper,list(zip(nonzero.tolist(),alpha)),support,rates


def choice(lines):
    facets=envelope((i,b,a-b) for i,(a,b) in enumerate(lines))
    grid={F(0),F(1)}|{v for v,_,_,_ in facets if v and 0<v<1}
    return min((max(b+s*x for _,_,b,s in facets),x) for x in grid)


def common(rows,allowed,opponents):
    values=np.asarray(rows,dtype=np.int64)
    positions=[(d,k) for d in range(2) for k in pareto(values[d],opponents)]
    side,code=map(np.asarray,zip(*positions))
    compared=values[side,code]
    raw=values[:,:,0]-values[:,opponents,0].max(axis=1,keepdims=True)
    lines=[tuple(F(int(v)) for v in raw[:,i]) for i in allowed]
    direct={}
    for i in allowed:
        slope=values[side,i,2:]-compared[:,2:]
        gain=values[side,i,0]-compared[:,0]
        simple=(slope>=0).all(axis=1)
        direct[i]=[int(gain[simple&(side==d)].min()) for d in range(2)]
    best=None
    log=[]
    for iteration in range(20):
        weak,t=choice(lines)
        evidence=[]
        upper=None
        gaps=0
        for i in allowed:
            score=t*direct[i][0]+(1-t)*direct[i][1]
            if score>=min(F(0),weak):
                slope=values[side,i,2:]-compared[:,2:]
                gain=values[side,i,0]-compared[:,0]
                item=weighted(slope,gain,side,t)
                if item is not None:
                    bound,vector,support,rates=item
                    lines.append(tuple(support))
                    if bound<score:
                        evidence.append([i,[[*positions[j],str(y)] for j,y in vector if y]])
                        score=bound
                else:
                    gaps+=1
            upper=score if upper is None else max(upper,score)
        log.append([str(t),str(weak),str(upper),len(evidence),gaps])
        check(upper>=weak)
        if best is None or upper<best[0]:
            best=(upper,t,evidence)
        if upper<=0 or upper==weak or (iteration and log[-1]==log[-2]):
            break
    value,t,witnesses=best
    return dict(upper=str(value),forward=str(t),proofs=witnesses,trace=log)


def run(out):
    start,cpu=perf_counter_ns(),process_time_ns()
    report={}
    for k,rows,candidates,rivals in menus():
        entry=common(rows,candidates,rivals) if candidates else None
        report[k]=entry
        if entry:
            print(k,entry["upper"],entry["forward"],len(entry["trace"]),len(entry["proofs"]),flush=True)
    with (out/"common.json").open("x") as f:
        print(json.dumps(report,sort_keys=True,separators=(",",":")),file=f)
    with (out/"common_runtime.json").open("x") as f:
        print(json.dumps(dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    run(Path(sys.argv[2]))
