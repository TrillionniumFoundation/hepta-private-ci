"""Freeze cost-constrained FIT portfolios and check globally valid empirical lower bounds."""
import argparse
import json
from fractions import Fraction as F
from pathlib import Path
import math

import numpy as np
from scipy.optimize import minimize

from model import Portfolio


def dyadic(model,x):
    denom=2**48
    rows=np.clip(np.asarray(x).reshape(model.blocks,4),0,1)
    result=[]
    for row in rows:
        row=row/max(1.,row.sum())
        result.extend(F(math.floor(float(v)*denom),denom) for v in row)
    result=np.array(result,dtype=object)
    for j in sorted(range(model.n), key=lambda j:-model.costlinear[j]):
        excess=model.costlinear@result-4
        if excess<=0:
            break
        if model.costlinear[j]>0:
            decrement=F(math.ceil(denom*excess/model.costlinear[j]),denom)
            result[j] -= min(result[j],decrement)
    assert min(model.weights(result).flatten())>=0 and model.costlinear@result<=4
    return result


def solve(model,mode,initial=None,cap=None):
    n=model.n
    m=model.fast
    row_gradient=-np.kron(np.eye(model.blocks),np.ones((1,4)))
    cons=[dict(type="ineq",fun=lambda x:1+x.reshape(model.blocks,4).sum(axis=1)*(-1),
               jac=lambda x:row_gradient),
          dict(type="ineq",fun=lambda x:4-m["costlinear"]@x,jac=lambda x:-m["costlinear"])]
    if cap is not None:
        cons.append(dict(type="ineq",fun=lambda x:float(cap)-model.evaluate(x)[2],
                         jac=lambda x:-model.evaluate(x)[3]))
    def objective(x):
        w,gw,r,gr,_=model.evaluate(x)
        if mode=="risk":
            return r,gr
        if mode=="primary":
            return w+r,gw+gr
        return w,gw
    start=np.asarray(initial,dtype=float) if initial is not None else np.full(n,.12)
    res=minimize(objective,start,jac=True,constraints=cons,bounds=[(0.,1.)]*n,
                 method="SLSQP",options={"ftol":2e-14,"maxiter":800})
    x=dyadic(model,res.x)
    # If a fitted cap lands within a few floating ulps, move toward the globally
    # risk-minimizing feasible point. Verify the actual quantized policy exactly.
    if cap is not None and model.evaluate(x,True)[2]>cap:
        assert initial is not None and model.evaluate(initial,True)[2]<cap
        for alpha in (1e-13,1e-12,1e-11,1e-10,1e-9,1e-8,1e-7,1e-6,1e-5,.0001,.001,.01,.1,1.):
            trial=dyadic(model,res.x*(1-alpha)+np.asarray(initial,dtype=float)*alpha)
            if model.evaluate(trial,True)[2]<=cap:
                x=trial
                break
        else:
            raise ValueError("Could not produce a feasible quantized policy")
    return x,res


def packed(model,x):
    w,_,risk,_,cost=model.evaluate(x,True)
    return dict(weights=[[str(v) for v in row] for row in model.weights(x)],
                x=list(map(str,x)),W=float(w),U=float(1/w),R=float(risk),cost=float(cost),J=float(risk+w))


def fit(path,out):
    assert not out.exists()
    result={}
    for static in (False,True):
        tag="static" if static else "feedback"
        model=Portfolio(path,static)
        rmin,_=solve(model,"risk")
        rb=model.risk_lower(rmin)
        rr=model.evaluate(rmin,True)[2]
        primary,solver=solve(model,"primary")
        w,_,r,_,c=model.evaluate(primary,True)
        jl,kind=model.lower(primary,F(1))
        assert w+r>=jl
        row=dict(actions=model.actions,minimum_risk=packed(model,rmin),risk_minimum_bounds=list(map(str,(rb,rr))),
                 primary=packed(model,primary),primary_certificate={"global_lower":str(jl),"primal_upper":str(w+r),
                             "gap":float(w+r-jl),"method":kind,"search_message":str(solver.message)},caps={})
        for cap in map(F,["0.60","0.625","0.65","0.675","0.70"]):
            if rb>cap:
                row["caps"][str(cap)]=dict(status="infeasible",minimum_risk_lower=str(rb))
                continue
            if rr>cap:
                row["caps"][str(cap)]=dict(status="unresolved feasibility")
                continue
            x,opt=solve(model,"constrained",rmin,cap)
            ww,_,risk,_,_=model.evaluate(x,True)
            assert risk<=cap
            eta=max(0,float(opt.multipliers[-1])) if hasattr(opt,"multipliers") else 0.
            dual=[]
            for y in sorted({0.,eta,max(0.,eta-1e-6),eta+1e-6}):
                e=F(str(y))
                lo,kind=model.lower(x,e)
                dual.append((lo-e*cap,kind,e))
            lo,kind,e=max(dual)
            assert ww>=lo>0
            row["caps"][str(cap)]=dict(status="feasible",policy=packed(model,x),eta=str(e),inverse_upper=str(ww),
                        inverse_lower=str(lo),inverse_gap=float(ww-lo),method=kind)
        result[tag]=row
    out.write_text(json.dumps(result,indent=2)+"\n")
    for tag,row in result.items():
        print(tag,row['primary']['J'],row['primary']['cost'],row['primary_certificate']['gap'],
              {k:v['status'] for k,v in row['caps'].items()})


def evaluate(path,frozen,out):
    import hashlib
    assert not out.exists()
    policies=json.loads(frozen.read_bytes())
    results={"FIT_file_sha256":hashlib.sha256(frozen.read_bytes()).hexdigest(),"arms":{}}
    for tag,rec in policies.items():
        model=Portfolio(path,tag=="static")
        def test(row):return packed(model,np.asarray(list(map(F,row["x"])),dtype=object))
        results["arms"][tag]=dict(primary=test(rec["primary"]),
                         caps={k:test(v["policy"]) for k,v in rec["caps"].items() if v["status"]=="feasible"})
    a,b=[results["arms"][k]["primary"] for k in ("static","feedback")]
    results["frozen_static_minus_feedback"]={k:a[k]-b[k] for k in ("J","W","U","R","cost")}
    # Under independent prefixes, Hoeffding for order-two U-statistics applies
    # to all 325 symmetrized pure-rule pairs. Their observations lie in [-1,2].
    N=model.N
    rerr=3*math.sqrt(math.log(2*325/.025)/(2*(N//2)))+3/N
    h=math.sqrt(math.log(22/.025)/(2*N))
    werr=(324/361)*(64/81+32/1539)*h
    results["uniform_95_model_errors"]={"R":rerr,"W":werr,"J":rerr+werr,"expected_cost":15*h,
               "deterministic_rules":25,"symmetric_rule_pairs":325,"ideal_independent_prefixes_assumed":True}
    out.write_text(json.dumps(results,indent=2)+"\n")
    print(results["frozen_static_minus_feedback"],results["uniform_95_model_errors"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["fit","test"])
    p.add_argument("model",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--frozen",type=Path)
    args=p.parse_args()
    if args.mode=="fit":
        fit(args.model,args.output)
    else:
        evaluate(args.model,args.frozen,args.output)
