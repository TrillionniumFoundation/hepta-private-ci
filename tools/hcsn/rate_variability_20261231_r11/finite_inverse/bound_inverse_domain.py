"""Derive a finite inverse domain from one accepted frozen R11 record."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import traceback
import sys
import uuid

D,A,H,W=F(8,25),F(17,20),F(1,5),F(1,5)
C0=F(-1944656781398585,4503599627370496)
S0=F(1438649880965575,1125899906842624)
C_MIN,C_MAX=F(-7,10),F(-1,4)
SCIENCE_COMMIT="e3dbd647dd360f94e43e20546a8a891bdef00724"
REQUEST="hcsn-rate-variability-r11-20261231-v1"
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
R8_SHA="e91ef9af57a940bf6dad078c09d6ec3729c198306b12b855fa16c480491d053d"
CLOCK_SHA="e34380c43e4d5aa661223cd4f3dd7f210afe01196d7bdbd4ea7aad46b469b5e0"
CORE_SHA="cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623"
QUALIFIER_SHA="dd45179b673c54958ce6e4accec55f9a3b58e89c9e6058f0dca497326cc1a0e4"
CHECKS=("source_resource_and_saved_point_preflight",
 "three_constant_four_state_and_physical_closed_controls",
 "nineteen_input_rejections_without_science","degenerate_J_control_rejects",
 "financial_numeric_and_ideal_moment_gates","same_input_R8_mean_sensitivity_reused_identity",
 "point_J_isolated_no_finite_radius_claim","physical_rate_Fano_Jacobian_and_clock_elimination",
 "fixed_all_counts","source_identity_before_after","inputs_identity_after","scientific_180_seconds")

def require(value,message):
    if not value:
        raise ValueError(message)

def rational(value):
    require(type(value) in (str,int),"Saved exact rational required")
    return F(value)

def box(value):
    require(type(value) is list and len(value)==2,"Saved two-endpoint box required")
    lo,hi=map(rational,value)
    require(0<lo<=hi,"Strict positive interval required")
    return lo,hi

def wire(value):
    if isinstance(value,F):
        return str(value)
    if isinstance(value,dict):
        return {k:wire(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [wire(v) for v in value]
    return value

def reject_constant(value):
    raise ValueError("Nonfinite JSON constant "+value)

def derive(data):
    require(data["schema"]=="hepta.hcsn.rate-variability.local-identification.v1"
        and data["source_commit"]==SCIENCE_COMMIT and data["request_id"]==REQUEST
        and type(data["execution_id"]) is str and data["execution_id"]
        and data["accepted"] is True and data["status"]=="completed"
        and data["journal"]["closed"] is True,"Accepted original R11 identity required")
    require(all(data["checks"].get(k) is True for k in CHECKS),"Original twelve gates")
    require(data["source_sha256_before"]==data["source_sha256_after"],"Original sources changed")
    for name,digest in (("variance_core.py",CORE_SHA),("qualify.py",QUALIFIER_SHA)):
        values=[v for k,v in data["source_sha256_before"].items() if Path(k).name==name]
        require(values==[digest],"Original source pin "+name)
    pins=data["inputs"]
    require(pins["field_sha256"]==FIELD_SHA and pins["r8_results_sha256"]==R8_SHA
        and pins["clock_sha256"]==CLOCK_SHA and rational(pins["original_c"])==C0
        and rational(pins["original_clock"])==S0 and pins["no_parameter_write"] is True,
        "Frozen original fields and point")
    require(data["normal_solve_attempts"]==data["normal_solves_completed"]==4
        and data["normal_query_attempts"]==data["normal_queries_completed"]==13
        and data["observation_attempts"]==data["observations_completed"]==4,
        "Fixed original execution counts")
    row,obs=data["financial"]["query"],data["financial"]["observation"]
    require(rational(row["c"])==C0 and rational(row["x"])==A
        and rational(obs["clock"])==S0 and rational(obs["physical_refractory"])==H,
        "Original point changed")
    m,mc,v,vc=(box(row["ideal_intervals"][k]) for k in ("r","z","w","t"))
    J=(m[0]*vc[0]-2*v[1]*mc[1],m[1]*vc[1]-2*v[0]*mc[0])
    C=(v[0]/m[1]**2,v[1]/m[0]**2)
    require(J==tuple(map(rational,row["J_interval"]))==tuple(map(rational,obs["J_interval"])),
        "Independent interval subtraction differs")
    require(C==tuple(map(rational,obs["ideal_intervals"]["cv2"])),
        "Independent normalized-variance interval differs")
    require(J[0]>0 or J[1]<0,"J not separated")
    sign=1 if J[0]>0 else -1
    gamma=J[0] if sign==1 else -J[1]
    beta0=-C0-W
    beta=beta0/2
    require(C_MIN<C0<C_MAX and beta>0,"Interior drift and positive damping")
    lj=38*D*A*A/beta**6
    components=dict(lower_box=(C0-C_MIN)/2,upper_box=(C_MAX-C0)/2,
                    damping=beta0/2,separation=gamma/(2*lj))
    rho=min(components.values())
    require(rho>0,"Nonpositive proven radius")
    m1=A/beta**2
    ml,mu=m[0]-m1*rho,m[1]+m1*rho
    require(ml>0,"Mean lower bound not positive")
    k=gamma/(2*mu**3)
    cl,ch=C[1]-k*rho,C[0]+k*rho
    rl,rh=1/(H+F(3,2)*ml),1/(H+mu)
    gates=dict(radius_positive=rho>0,drift_box_strict=C_MIN<C0-rho<C0+rho<C_MAX,
        uniform_negative_drift=C0+rho+W<=-beta,
        signed_J_gap=lj*rho<=gamma/2,mean_positive=ml>0,
        normalized_domain_nonempty=0<cl<ch,clock_rate_domain_nonempty=0<rl<rh<1/H)
    result=dict(original_execution_id=data["execution_id"],point_c=C0,point_s=S0,
        ideal_J_interval=J,J_sign=sign,J_point_gap=gamma,ideal_cv2_interval=C,
        beta0=beta0,uniform_beta=beta,J_lipschitz_bound=lj,radius_components=components,
        radius=rho,drift_domain=(C0-rho,C0+rho),mean_domain=(ml,mu),
        uniform_mean_derivative_bound=m1,absolute_cv2_derivative_lower=k,
        normalized_target_domain=(cl,ch),rate_domain=(rl,rh),
        active_clock_domain=(F(1),F(3,2)),gates=gates,
        inverse_c_lipschitz=1/k,
        inverse_s_rate_coefficient=1/(rl**2*ml),
        inverse_s_c_coefficient=(1/rl-H)*m1/ml**2,
        target_domain="rate_low < r < rate_high and C_low < F/(1-r*h)^2 < C_high; open curved domain",
        uniqueness_scope="Each target in the domain has exactly one (c,s) in the stated drift and clock rectangle",
        numerical_root_computed=False,new_target_parameter_bytes_written=False)
    result["accepted"]=all(gates.values())
    return result

def main():
    sys.set_int_max_str_digits(20000)
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--expected-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    source=Path(__file__).read_bytes()
    started=time.perf_counter()
    output=Path(args.output)
    require(not output.exists(),"Fresh output only")
    result=dict(schema="hepta.hcsn.finite-inverse-domain.saved-arithmetic.v1",
        execution_id=str(uuid.uuid4()),accepted=False,status="started",
        integer_decimal_digit_limit=20000,
        original_source_commit=SCIENCE_COMMIT,original_request_id=REQUEST,
        source_sha256=hashlib.sha256(source).hexdigest(),
        new_ODE_solves=0,new_financial_calls=0,new_forward_calls=0,
        optimization_calls=0,new_root_calls=0,parameter_fields_written=0)
    try:
        path=Path(args.input)
        require(path.is_file() and not path.is_symlink() and path.stat().st_size<=4*1024**2,
            "Fixed regular input within four MiB")
        raw=path.read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        require(actual==args.expected_sha256,"Original R11 byte identity")
        result["input_sha256"]=actual
        data=json.loads(raw,parse_constant=reject_constant)
        result["domain"]=derive(data)
        require(path.read_bytes()==raw,"Original result changed")
        require(Path(__file__).read_bytes()==source,"Postprocessor changed")
        result["accepted"]=result["domain"]["accepted"]
        result["status"]="completed" if result["accepted"] else "domain_rejected"
    except BaseException as error:
        result.update(accepted=False,status="failed",
            error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    result["elapsed_seconds_before_write"]=time.perf_counter()-started
    with output.open("x",encoding="utf-8") as handle:
        json.dump(wire(result),handle,indent=2,ensure_ascii=False,allow_nan=False)
        handle.write("\n")
    print(json.dumps({k:result[k] for k in ("execution_id","accepted","status","input_sha256")
                      if k in result},allow_nan=False))
    return 0 if result["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())

