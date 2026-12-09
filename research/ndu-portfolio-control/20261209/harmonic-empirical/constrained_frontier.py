"""Prove feasibility separation and optimize a binding joint-error budget."""
import json
import sys
from pathlib import Path
from fractions import Fraction as F
from certify import inverse,risk,risk_minimum
from curvature_certificate import gradient,load_model,curvature
from empirical_kernel import RISK_ERROR, INVERSE_ERROR

D=1<<48
UNIT=(F(0),F(1))


def priced(m,eta):
    # Multiplying every risk coefficient by eta lets the exact gradient
    # routine differentiate W+eta*R; this affects no terminal dynamics.
    return {**m,"r":tuple(eta*t for t in m["r"])}


def tangent_lower(m,eta,point,static):
    pm=priced(m,eta)
    curve=curvature(pm)
    grad=gradient(pm,point)
    if static:
        vertex=(F(int(sum(grad)<0)),)*2
    else:
        vertex=tuple(F(int(g<0)) for g in grad)
    loss=inverse(m,point)+eta*risk(m,point)
    gap=sum(g*(s-v) for g,s,v in zip(grad,point,vertex))
    assert gap>=0
    return loss-gap-INVERSE_ERROR-eta*RISK_ERROR,curve


def cap_solve(m,cap,static):
    box=(UNIT,) if static else (UNIT,UNIT)
    ideal=risk_minimum(m,box,static)
    floor=risk(m,ideal)-RISK_ERROR
    if floor>cap:return {"status":"infeasible","risk_floor_lower":str(floor)}
    actual=tuple(F(round(x*D),D) for x in ideal)
    assert risk(m,actual)+RISK_ERROR<=cap
    origin=(F(0),F(0))
    if risk(m,origin)+RISK_ERROR<=cap:
        assert all(z[1]>=z[0] for z in m["z"])
        return {"status":"global_origin","point":["0","0"],"lower":str(inverse(m,origin)-INVERSE_ERROR),"upper":str(inverse(m,origin)+INVERSE_ERROR)}
    # Proposals use the declared empirical coefficients. They carry no
    # mathematical force until exact feasibility and global duality are checked.
    import numpy as np
    from scipy.optimize import minimize
    co=list(map(float,m["r"]))
    prob=float(m["p"])
    zz=[tuple(map(float,v)) for v in m["z"]]
    def unpack(x):return (x[0],x[0]) if static else tuple(x)
    def approx(x):
        u,v=unpack(x)
        c,a,b,d,e,f=co
        R=c+a*u+b*v+d*u*u+e*u*v+f*v*v
        z=[lo+t*(hi-lo) for t,(lo,hi) in zip((u,v),zz)]
        mid=sum(p*y/(1+y/4) for p,y in zip((1-prob,prob),z))
        return mid/(1+mid/8), R
    dim=1 if static else 2
    fit=minimize(lambda x:approx(x)[0],list(map(float,actual))[:dim],method="SLSQP",bounds=[(0.,1.)]*dim,
                 constraints=[{"type":"ineq","fun":lambda x:float(cap)-approx(x)[1]}],options={"ftol":1e-14,"maxiter":200})
    proposed=tuple(F(round(float(x)*D),D) for x in unpack(fit.x))
    if risk(m,proposed)+RISK_ERROR>cap:
        # Move the candidate into the cap along a line to the verified feasible point.
        lo,hi=F(0),F(1)
        for _ in range(52):
            t=(lo+hi)/2
            pt=tuple(F(round(D*(a+t*(b-a))),D) for a,b in zip(proposed,actual))
            if risk(m,pt)+RISK_ERROR<=cap:hi=t
            else:lo=t
        pt=tuple(F(round(D*(a+hi*(b-a))),D) for a,b in zip(proposed,actual))
        proposed=pt if risk(m,pt)+RISK_ERROR<=cap else actual
    R=risk(m,proposed)
    W=inverse(m,proposed)
    assert R+RISK_ERROR<=cap
    only_w=gradient(priced(m,F(0)),proposed)
    full=gradient(m,proposed)
    dr=[v-w for v,w in zip(full,only_w)]
    if static:
        ratios=[-sum(only_w)/sum(dr)] if sum(dr) else []
    else:
        ratios=[-only_w[i]/dr[i] for i,t in enumerate(proposed) if 0<t<1 and dr[i]]
    witnesses=[]
    for eta in ratios+[F(1,2),F(1),F(2),F(4)]:
        if eta<=0:continue
        try:
            paid,proof=tangent_lower(m,eta,proposed,static)
        except AssertionError:
            continue
        witnesses.append((paid-eta*cap,eta,proof))
    assert witnesses
    lower,eta,proof=max(witnesses,key=lambda z:z[0])
    upper=W+INVERSE_ERROR
    assert lower<=upper
    return {"status":"certified_feasible","point":list(map(str,proposed)),"risk_upper":str(R+RISK_ERROR),
            "objective_utility_lower":float(1/upper),"utility_upper":float(1/lower),"lower":str(lower),"upper":str(upper),
            "gap":float(upper-lower),"multiplier":str(eta),"lagrangian_curvature":proof}


if __name__=="__main__":
    root=Path(sys.argv[1]);out=Path(sys.argv[2])
    report={}
    for name in ("fit","test"):
        m=load_model(root/f"{name}-coefficients.json")
        rs={}
        for kind in ("feedback","static"):
            sta=kind=="static"; box=(UNIT,) if sta else (UNIT,UNIT)
            pt=risk_minimum(m,box,sta);grid=tuple(F(round(s*D),D) for s in pt)
            rs[kind]={"minimum_true_error_interval":[str(risk(m,pt)-RISK_ERROR),str(risk(m,grid)+RISK_ERROR)],"point":list(map(str,grid))}
        budgets={}
        for cap in map(F,("161/250","157/250","13/20","63/100")):
            budgets[str(cap)]={kind:cap_solve(m,cap,kind=="static") for kind in ("feedback","static")}
        report[name]={"risk_boundaries":rs,"budgets":budgets}
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    for n,r in report.items():
        print(n,[(c,[(k,e["status"],e.get("gap")) for k,e in a.items()]) for c,a in r["budgets"].items()])
