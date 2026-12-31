"""Fixed monotone-field inverse domain and one saved-data Newton proposal."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import runpy
import sys
import struct
import time
import traceback
import uuid

ORIGINAL_SHA="3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"
BASELINE_SHA="bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8"
BASELINE_SOURCE_SHA="08a451b0e1b329a95a023937b89ecb281fbcfed63da9edebbd52d794469aaee7"
RHO=F(1,200)
MONOTONICITY_BASIS_COMMIT="93bbb130433dc0a2579e82bfa99a7682cee342ec"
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
    record=counters["domain"]
    record["status"]="started"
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
    beta=-c0-RHO
    record.update(original_c=c0,fixed_radius=RHO,uniform_beta=beta)
    require(RHO>0 and C_MIN<c0-RHO<c0+RHO<C_MAX and beta>0,
            "Fixed-radius drift box invalid")
    lj=38*D*A*A/beta**6
    jfloor=gamma-lj*RHO
    m1=A/beta**2
    ml,mu=ml0-m1*RHO,mu0+m1*RHO
    record.update(J_point_gap=gamma,J_lipschitz=lj,uniform_J_lower=jfloor,
                  mean_domain=(ml,mu),uniform_mean_derivative_bound=m1)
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
        "uniform_negative_drift":c0+RHO==-beta and beta>0,
        "at_least_half_original_J_gap":jfloor>=gamma/2,
        "positive_mean_domain":0<ml<=mu,
        "nonempty_normalized_target_domain":0<cl<ch,
        "nonempty_rate_domain":0<rl<rh<1/H,
        "radius_expansion_exceeds_1000":radius_ratio>1000,
        "normalized_width_expansion_exceeds_1000":width_ratio>1000,
        "old_normalized_domain_inside_new":cl<oldcl<oldch<ch,
        "frozen_common_rate_in_both":rl<common[0]<common[1]<rh
            and oldrl<common[0]<common[1]<oldrh,
    }
    counters["predeclared_boxes_evaluated"]+=1
    record.update(accepted=all(gates.values()),gates=gates,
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
    record["status"]="completed" if record["accepted"] else "fixed_domain_rejected"
    return record


def derive_newton(original,baseline,counters):
    """One analytic proposal for the unchanged R12 target; no moment solve."""
    record=counters["saved_newton"]
    record["status"]="started"
    old=baseline["domain"]
    c0=F(old["point_c"])
    rho=F(old["radius"])
    beta=-c0-rho
    record.update(old_domain_radius=rho,old_domain_beta=beta,point_c=c0)
    require(beta>0 and rho>0,"Old domain monotone-field margin")
    q=original["financial"]["query"]["ideal_intervals"]
    ml0,mu0=(F(x) for x in q["r"])
    mcl0,mcu0=(F(x) for x in q["z"])
    vl0,vu0=(F(x) for x in q["w"])
    vcl0,vcu0=(F(x) for x in q["t"])
    jl0,ju0=(F(x) for x in old["ideal_J_interval"])
    cl0,cu0=(F(x) for x in old["ideal_cv2_interval"])
    require(min(ml0,mcl0,vl0,vcl0,jl0)>0,"Positive saved moments and J")
    m1=A/beta**2
    m2=2*A/beta**3
    v1=6*D*A/beta**4
    v2=24*D*A/beta**5
    ml,mu=ml0-m1*rho,mu0+m1*rho
    mcu=mcu0+m2*rho
    vu=vu0+v1*rho
    vcu=vcu0+v2*rho
    require(ml>0,"Positive whole-old-box mean")
    jp_positive=mu*v2
    jp_negative=mcu*vcu+2*vu*m2
    lj=max(jp_positive,jp_negative)
    jl,ju=jl0-lj*rho,ju0+lj*rho
    record.update(mean_domain=(ml,mu),mean_c_upper=mcu,variance_upper=vu,
                  variance_c_upper=vcu,J_prime_bounds=(-jp_negative,jp_positive),
                  J_domain=(jl,ju),mean_cc_upper=m2,variance_cc_upper=v2)
    require(jl>0,"Positive whole-old-box J")
    cp_positive=jp_positive/ml**3
    cp_negative=jp_negative/ml**3+3*ju*mcu/ml**4
    curvature=max(cp_positive,cp_negative)
    dl,du=jl0/mu0**3,ju0/ml0**3
    cbar,epsc=(cl0+cu0)/2,(cu0-cl0)/2
    dbar,epsd=(dl+du)/2,(du-dl)/2
    target=(cu0+F(old["normalized_target_domain"][1]))/2
    record.update(normalized_target=target,point_cv2_derivative=(dl,du),
                  cv2_second_derivative_bounds=(-cp_negative,cp_positive),
                  cv2_second_derivative_absolute_upper=curvature)
    require(cl0<cu0<target and dl>0,"Frozen positive-side target")
    require(sys.float_info.radix==2 and sys.float_info.mant_dig==53
            and sys.float_info.rounds==1 and 1.0+2.0**-53==1.0,
            "IEEE binary64 round-to-nearest environment")
    counters["analytic_root_proposal_attempts"]+=1
    proposal=c0+(target-cbar)/dbar
    counters["analytic_root_proposals"]+=1
    record["ideal_newton_proposal"]=proposal
    value64=None
    records=[]
    record["encoded_candidates"]=records
    for name,code in (("F64","d"),("F32","f")):
        counters["encoded_candidate_attempts"]+=1
        item=dict(format=name,status="started",actual_moments_queried=False,
                  clock_written=False,adopted=False)
        records.append(item)
        try:
            value=float(proposal) if name=="F64" else value64
            raw=struct.pack("<"+code,value)
            item["bytes_hex"]=raw.hex()
            decoded=struct.unpack("<"+code,raw)[0]
            if name=="F64":
                value64=decoded
            actual=F.from_float(decoded)
            step=actual-c0
            item.update(actual_c=actual,step=step,
                segment_inside_old_domain=c0-rho<actual<c0+rho,
                point_C_half_width=epsc,point_derivative_half_width=epsd)
            linear=abs(cbar-target+dbar*step)
            error=epsc+epsd*abs(step)+linear+curvature*step**2/2
            item.update(actual_encoding_linear_residual=linear,
                curvature_term=curvature*step**2/2,
                normalized_residual_upper=error,
                root_distance_upper=error/F(old["absolute_cv2_derivative_lower"]),
                status="completed")
            counters["encoded_candidates_bounded"]+=1
        except BaseException as error:
            item.update(status="failed",error=dict(type=type(error).__name__,
                message=str(error),traceback=traceback.format_exc()))
            raise
    gates={
        "same_R12_target":target==(F(old["ideal_cv2_interval"][1])
                                     +F(old["normalized_target_domain"][1]))/2,
        "positive_point_derivative":0<dl<=du,
        "positive_whole_old_domain_J":jl>0,
        "actual_encoded_segments_inside_old_domain":all(
            x["segment_inside_old_domain"] for x in records),
        "F64_normalized_residual_at_most_1e_minus_10":
            records[0]["normalized_residual_upper"]<=F(1,10**10),
        "one_analytic_proposal_two_actual_encodings":
            counters["analytic_root_proposals"]==1
            and counters["encoded_candidates_bounded"]==2,
    }
    record.update(accepted=all(gates.values()),gates=gates,
        rate_target=F(21,50),normalized_target=target,
        fano_target=target*(1-F(21,50)*H)**2,
        old_domain_radius=rho,old_domain_beta=beta,
        mean_domain=(ml,mu),mean_c_upper=mcu,
        variance_upper=vu,variance_c_upper=vcu,
        mean_cc_upper=m2,variance_cc_upper=v2,
        J_prime_bounds=(-jp_negative,jp_positive),
        J_domain=(jl,ju),cv2_second_derivative_bounds=(-cp_negative,cp_positive),
        cv2_second_derivative_absolute_upper=curvature,
        point_cv2_derivative=(dl,du),
        ideal_newton_proposal=proposal,encoded_candidates=records,
        scope="A saved-data bound on the unchanged R12 target. Actual encoded-point moment queries, clocks, rate/Fano gates and parameter-file qualification remain required; no whole-network result.")
    record["status"]="completed" if record["accepted"] else "fixed_newton_bound_rejected"
    return record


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
    result=dict(schema="hepta.hcsn.monotone-fixed-domain-and-newton-bound.v1",
        execution_id=str(uuid.uuid4()),accepted=False,status="started",
        source_sha256=hashlib.sha256(source).hexdigest(),
        input_sha256=ORIGINAL_SHA,baseline_sha256=BASELINE_SHA,
        baseline_source_sha256=BASELINE_SOURCE_SHA,
        baseline_reconstruction_attempts=0,baseline_reconstructions=0,
        predeclared_box_attempts=0,predeclared_boxes_evaluated=0,
        new_ODE_solves=0,new_financial_calls=0,new_forward_calls=0,
        optimization_calls=0,new_root_calls=0,parameter_fields_written=0,
        analytic_root_proposal_attempts=0,analytic_root_proposals=0,
        encoded_candidate_attempts=0,encoded_candidates_bounded=0,
        domain=dict(status="not_started",accepted=False),
        saved_newton=dict(status="not_started",accepted=False),adopted_by_runtime=False,
        monotonicity_basis_commit=MONOTONICITY_BASIS_COMMIT)
    try:
        pins=((a.input,ORIGINAL_SHA),(a.baseline_result,BASELINE_SHA),
              (a.baseline_script,BASELINE_SOURCE_SHA))
        raws={path:pinned(path,expected) for path,expected in pins}
        original=json.loads(raws[a.input],parse_constant=reject_constant)
        baseline=json.loads(raws[a.baseline_result],parse_constant=reject_constant)
        functions=runpy.run_path(a.baseline_script,run_name="_pinned_inverse_baseline_")
        result["domain"]=derive(original,baseline,functions,result)
        result["saved_newton"]=derive_newton(original,baseline,result)
        require(all(pinned(path,expected)==raws[path] for path,expected in pins),
                "Inputs changed")
        require(Path(__file__).read_bytes()==source,"Source changed")
        result["accepted"]=result["domain"]["accepted"] and result["saved_newton"]["accepted"]
        result["status"]="completed" if result["accepted"] else "fixed_protocol_rejected"
    except BaseException as e:
        for stage in ("domain","saved_newton"):
            if result[stage]["status"]=="started":
                result[stage]["status"]="failed"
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
