"""One predeclared sharper inverse box from pinned saved R11 records."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import runpy
import sys
import time
import traceback
import uuid

ORIGINAL_SHA="3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"
BASELINE_SHA="bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8"
BASELINE_SOURCE_SHA="08a451b0e1b329a95a023937b89ecb281fbcfed63da9edebbd52d794469aaee7"
RHO=F(1,5000)
D,A,H,W=F(8,25),F(17,20),F(1,5),F(1,5)
C_MIN,C_MAX=F(-7,10),F(-1,4)

def require(condition,message):
    if not condition:
        raise ValueError(message)

def wire(x):
    if isinstance(x,F):
        return str(x)
    if isinstance(x,dict):
        return {k:wire(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):
        return [wire(v) for v in x]
    return x

def reject_constant(value):
    raise ValueError("Nonfinite JSON constant "+value)

def pinned(path,expected):
    p=Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=4*1024**2,
            "Regular small pinned input required")
    raw=p.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected,"Pinned bytes differ")
    return raw

def derive(original,baseline,baseline_functions,counters):
    require(baseline["schema"]=="hepta.hcsn.finite-inverse-domain.saved-arithmetic.v1"
            and baseline["accepted"] is True and baseline["status"]=="completed",
            "Accepted baseline domain required")
    require(baseline["input_sha256"]==ORIGINAL_SHA
            and baseline["source_sha256"]==BASELINE_SOURCE_SHA,"Baseline pins differ")
    for key in ("new_ODE_solves","new_financial_calls","new_forward_calls",
                "optimization_calls","new_root_calls","parameter_fields_written"):
        require(baseline[key]==0,"Original baseline was not saved arithmetic")
    counters["baseline_reconstruction_attempts"]+=1
    old=baseline_functions["derive"](original)
    require(wire(old)==baseline["domain"],"Original domain exact reconstruction failed")
    counters["baseline_reconstructions"]+=1
    c0=F(old["point_c"])
    ml0,mu0=(F(x) for x in original["financial"]["query"]["ideal_intervals"]["r"])
    clo0,chi0=(F(x) for x in old["ideal_cv2_interval"])
    gamma=F(old["ideal_J_interval"][0])
    require(old["J_sign"]==1 and gamma>0,"Positive original J branch required")
    counters["predeclared_box_attempts"]+=1
    beta=-c0-W-RHO
    require(RHO>0 and C_MIN<c0-RHO<c0+RHO<C_MAX and beta>0,
            "Fixed-radius drift box invalid")
    lj=38*D*A*A/beta**6
    jfloor=gamma-lj*RHO
    m1=A/beta**2
    ml,mu=ml0-m1*RHO,mu0+m1*RHO
    require(jfloor>0 and ml>0,"Uniform separation or positive mean failed")
    k=jfloor/mu**3
    cl,ch=chi0-k*RHO,clo0+k*RHO
    rl,rh=1/(H+F(3,2)*ml),1/(H+mu)
    oldcl,oldch=(F(x) for x in old["normalized_target_domain"])
    oldrl,oldrh=(F(x) for x in old["rate_domain"])
    radius_ratio=RHO/F(old["radius"])
    width_ratio=(ch-cl)/(oldch-oldcl)
    common=(F(9,25),F(12,25))
    gates={
        "fixed_radius_and_drift_box":C_MIN<c0-RHO<c0+RHO<C_MAX,
        "uniform_negative_drift":c0+RHO+W==-beta and beta>0,
        "at_least_half_original_J_gap":jfloor>=gamma/2,
        "positive_mean_domain":0<ml<=mu,
        "nonempty_normalized_target_domain":0<cl<ch,
        "nonempty_rate_domain":0<rl<rh<1/H,
        "radius_expansion_exceeds_50":radius_ratio>50,
        "normalized_width_expansion_exceeds_50":width_ratio>50,
        "old_normalized_domain_inside_new":cl<oldcl<oldch<ch,
        "frozen_common_rate_in_both":rl<common[0]<common[1]<rh
            and oldrl<common[0]<common[1]<oldrh,
    }
    counters["predeclared_boxes_evaluated"]+=1
    return dict(accepted=all(gates.values()),gates=gates,
        original_execution_id=original["execution_id"],
        baseline_execution_id=baseline["execution_id"],
        original_c=c0,fixed_radius=RHO,uniform_beta=beta,
        J_point_gap=gamma,J_lipschitz=lj,uniform_J_lower=jfloor,
        drift_domain=(c0-RHO,c0+RHO),mean_domain=(ml,mu),
        uniform_mean_derivative_bound=m1,cv2_derivative_lower=k,
        normalized_target_domain=(cl,ch),rate_domain=(rl,rh),
        active_clock_domain=(F(1),F(3,2)),frozen_common_rate_domain=common,
        radius_expansion=radius_ratio,normalized_width_expansion=width_ratio,
        inverse_c_lipschitz=1/k,
        inverse_s_rate_coefficient=1/(rl**2*ml),
        inverse_s_c_coefficient=(1/rl-H)*m1/ml**2,
        target_domain="rl<r<rh and cl<F_infty/(1-r*h)^2<ch; exact open domain",
        scope="Unique ideal c/s in the specified rectangle. Common-rate normalized window expands; no entire-2D-domain containment claim.")

def main():
    sys.set_int_max_str_digits(30000)
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True)
    p.add_argument("--baseline-result",required=True)
    p.add_argument("--baseline-script",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    source=Path(__file__).read_bytes()
    started=time.perf_counter()
    out=Path(a.output)
    require(not out.exists(),"Fresh output only")
    result=dict(schema="hepta.hcsn.sharper-fixed-inverse-domain.v1",
        execution_id=str(uuid.uuid4()),accepted=False,status="started",
        source_sha256=hashlib.sha256(source).hexdigest(),
        input_sha256=ORIGINAL_SHA,baseline_sha256=BASELINE_SHA,
        baseline_source_sha256=BASELINE_SOURCE_SHA,
        baseline_reconstruction_attempts=0,baseline_reconstructions=0,
        predeclared_box_attempts=0,predeclared_boxes_evaluated=0,
        new_ODE_solves=0,new_financial_calls=0,new_forward_calls=0,
        optimization_calls=0,new_root_calls=0,parameter_fields_written=0,
        adopted_by_runtime=False)
    try:
        pins=((a.input,ORIGINAL_SHA),(a.baseline_result,BASELINE_SHA),
              (a.baseline_script,BASELINE_SOURCE_SHA))
        raws={path:pinned(path,expected) for path,expected in pins}
        original=json.loads(raws[a.input],parse_constant=reject_constant)
        baseline=json.loads(raws[a.baseline_result],parse_constant=reject_constant)
        functions=runpy.run_path(a.baseline_script,run_name="_pinned_inverse_baseline_")
        result["domain"]=derive(original,baseline,functions,result)
        require(all(pinned(path,expected)==raws[path] for path,expected in pins),
                "Inputs changed")
        require(Path(__file__).read_bytes()==source,"Source changed")
        result["accepted"]=result["domain"]["accepted"]
        result["status"]="completed" if result["accepted"] else "fixed_domain_rejected"
    except BaseException as e:
        result.update(status="failed",accepted=False,
            error=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc()))
    result["elapsed_seconds_before_write"]=time.perf_counter()-started
    with out.open("x",encoding="utf-8") as f:
        json.dump(wire(result),f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")
    print(json.dumps({k:result[k] for k in ("execution_id","accepted","status")}))
    return 0 if result["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())
