"""Finite checks of rational enclosure helpers; no candidate PDE solve."""
import hashlib
import json
import resource
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
from mpmath import mp
import exact_cell_bounds as C
import rigorous_weight_bounds as W
import continuous_panel_support as S
import independent_reference_frozen as O
P=Path(__file__).resolve().parent
mp.dps=100
checks=[]
def check(name, condition):
    checks.append({"name":name,"passed":bool(condition)})
def high(v):
    return mp.mpf(v.numerator)/v.denominator
def work():
    V=[[0,F(-1,2),-2,F(4,3)]]
    Q=[[1,-1]]
    E=[[0,0,0],[0,1,-1]]
    par=dict(duration=1,width=1,beta=F(1,5),diffusion=F(1,2),temperature=F(4,5),bound=1)
    g=C.certify_cell(V,Q,E,max_depth=4,**par)
    a=S.interval_policy_cell(V,Q,E,policy_lower=F(1,5),policy_upper=F(4,5),**par)
    modes={b for leaf in g["leaves"] for b in leaf["branches"]}
    check("hidden_internal_saturation","plus_U" in modes and "interior" in modes)
    for i in range(9):
        t=F(i,8)
        for j in range(13):
            x=F(j,12); p=-F(1,2)-4*x+4*x*x; pxx=-4+8*x; r=F(2,5)
            opt=min(F(1),max(F(-1),-p/(2*r)))
            for name,actions,bounds in [("greedy",[opt],g["hull"]),("interval",[F(1,5),F(1,2),F(4,5)],a["bounds"])]:
                for u in actions:
                    truth=dict(value_residual=F(1,5)*p-F(1,2)*pxx-opt*p-r*opt*opt,
                        risk_residual=u-F(1,5),
                        energy_residual=x-x*x+(F(1,5)-u)*t*(1-2*x)+t-r*u*u,
                        policy_advantage=u*p+r*u*u-opt*p-r*opt*opt)
                    for key,v in truth.items():
                        lo,hi=bounds[key]; check(name+"_"+key,lo<=v<=hi)
    def jet(s,x):
        return [s**3*x**3+2*s*x+x*x,3*s*s*x**3+2*x,
                3*s**3*x*x+2*s+2*x,9*s*s*x*x+2]
    ts=(F(1,5),F(7,10))
    lj=[[jet(s,x) for x in (F(0),F(1))] for s in ts]
    rj=[[jet(s,x) for x in (F(1),F(3))] for s in ts]
    left=C.hermite_cell(lj,F(1,2),1); right=C.hermite_cell(rj,F(1,2),2)
    for i in range(3):
        for j in range(5):
            t,x=F(i,2),F(j,4)
            check("nonuniform_hermite",S.evaluate(right,t,x)==jet(ts[0]+t/2,1+2*x)[0])
    check("full_edge_join",C.join_report(left,right,1,1,2)["passed"])
    rj[0][0][3]+=1
    bad=C.join_report(left,C.hermite_cell(rj,F(1,2),2),1,1,2)
    check("mixed_jet_defect",bad["value_match"] and not bad["first_derivative_match"])
    lo,hi=W.pi_interval(); check("pi_interval",high(lo)<=mp.pi<=high(hi))
    for v in (F(-80),F(-1),F(-1,5),F(0),F(1,5),F(1),F(80)):
        lo,hi=W.exp_interval(v); check("exp_interval",high(lo)<=mp.exp(high(v))<=high(hi))
    for v in (F(1,3),F(2),F(100000)):
        for n in (2,3,7):
            lo,hi=W.root_interval(v,n); check("root_interval",lo**n<=v<=hi**n)
    tail=W.decay_upper(10000); check("positive_far_tail",tail>0 and mp.exp(-10000)<=high(tail))
    boxes=[(F(1,5),F(2,5),F(0),F(1,5)),(F(0),F(1,100),F(1),F(2)),
           (F(0),F(1,100),F(1,2),F(7,10))]
    for t0,t1,a,b in boxes:
        upper=W.kernel_density_upper(t0,t1,a,b,start=F(3,5),beta=F(1,5),diffusion=F(1,2))
        for i in range(1,4):
            for j in range(4):
                t=high(t0+(t1-t0)*F(i,3)); y=high(a+(b-a)*F(j,3))
                x,d,D=mp.mpf(".6"),mp.mpf(".2"),mp.mpf(".5")
                den=mp.exp(-(y-x+d*t)**2/(4*D*t))*(-mp.expm1(-x*y/(D*t)))/mp.sqrt(4*mp.pi*D*t)
                check("killed_rectangle",upper is None or den<=high(upper))
    for d in (F(-4,5),F(1,5),F(6,5)):
        for t in (F(3,2000),F(3,4)):
            for x in (F(1,25),F(7,10)):
                lo=W.first_hit_lower(d,F(1,2),t,x); hi=W.first_hit_upper(d,F(1,2),t,x)
                truth=mp.mpf(O.risk_floor(d,F(1,2),t,x,0,dps=80)["decimal_strings"]["probability"])
                check("short_window_cdf",high(lo)<=truth<=high(hi))
    h=W.transported_error_bound([F(1,100),F(1,5)],[F(1,10),F(1,10000)],
        time_end=F(3,4),span=F(1,4),bound=1,diffusion=F(1,2))
    check("holder_uniform_cap",0<=h["upper"]<=F(1,20))
    check("holder_strict_improvement",h["upper"]<F(1,20))
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(90,90)); begin=time.perf_counter()
    names=["AUX_PROTOCOL.json","check_auxiliaries.py","exact_cell_bounds.py",
           "rigorous_weight_bounds.py","continuous_panel_support.py","independent_reference_frozen.py"]
    sources=[]
    for n in names:
        b=(P/n).read_bytes()
        sources.append(dict(name=n,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
                            git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()))
    (P/"AUX_SOURCE.json").write_text(json.dumps(sources,indent=2)+"\n")
    result={"protocol":"continuous_residual_auxiliary_selfcheck_v1","sources":sources,"errors":[]}
    try: work()
    except Exception: result["errors"].append(traceback.format_exc())
    result.update(checks=checks,completed_checks=len(checks),failed_checks=sum(not c["passed"] for c in checks),
                  elapsed_seconds=time.perf_counter()-begin,python=sys.version)
    result["passed"]=not result["errors"] and not result["failed_checks"]
    result["scope"]="Finite functional checks; no PDE solve or complete field certificate."
    (P/"AUX_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ["passed","completed_checks","failed_checks","errors","elapsed_seconds"]}))
    return 0 if result["passed"] else 1
if __name__=="__main__":
    raise SystemExit(main())
