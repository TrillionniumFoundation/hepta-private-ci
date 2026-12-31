"""Exact arithmetic on archived F64 values: no model/oracle/optimizer calls."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import time
import uuid

HERE=Path(__file__).resolve().parent
RESULT_SHA256="32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5"
ARCHIVE_COMMIT="5373573ab37386da3967b650334ffb94bc0515f1"
SOURCE_COMMIT="8ba5df3ef01313d7c65792ed7a0d8c2ec9eb9557"
ORDER=["x0","a","mu","sigma","h","T"]


def f64(value,name):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError(name+" must be a finite archived binary64")
    rational=Fraction.from_float(value)
    return rational,{"json_value":value,"float_hex":value.hex(),
        "ieee754_binary64_big_endian_hex":struct.pack(">d",value).hex(),
        "exact_fraction":str(rational)}


def decimal_bounds(value,places=30):
    scale=10**places
    floor=value.numerator*scale//value.denominator
    ceiling=floor if floor*value.denominator==value.numerator*scale else floor+1
    def render(integer):
        return str(integer//scale)+"."+str(integer%scale).zfill(places)
    return {"places":places,"lower":render(floor),"upper":render(ceiling)}


def check(results_path,execution_id):
    start=time.perf_counter()
    started_at=datetime.now(timezone.utc).isoformat()
    raw=results_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RESULT_SHA256:
        raise RuntimeError("Archived input bytes differ")
    saved=json.loads(raw)
    if (saved["source_commit"]!=SOURCE_COMMIT or
        saved["execution_id"]!="hcsn-window-task-edit-20261230-colab-v1" or
        saved["status"]!="completed" or saved["accepted"] is not True):
        raise RuntimeError("Archived execution identity differs")
    context=saved["baseline_before"]["contexts"][1]
    if list(context["renewal"]["parameter_order"])!=ORDER:
        raise RuntimeError("Neural coordinate order differs")
    if len(context["parameters"])!=6 or len(saved["point_target"])!=2:
        raise RuntimeError("Context or target shape differs")
    values,identities={},{}
    for index,name in enumerate(ORDER):
        values[name],identities[name]=f64(context["parameters"][index],name)
    target,identities["POINT_TARGET_M"]=f64(saved["point_target"][0],"POINT_TARGET_M")
    _,identities["POINT_TARGET_J"]=f64(saved["point_target"][1],"POINT_TARGET_J")
    x,mu,sigma,final=(values[name] for name in ("x0","mu","sigma","T"))
    plus,minus=x+mu*final,x-mu*final
    denominator=sigma*sigma*final
    if denominator<=0:
        raise ArithmeticError("Positive sigma^2*T required before division")
    y=2*mu*x/(sigma*sigma)
    checks=[]
    def require(name,left,relation,right):
        left,right=Fraction(left),Fraction(right)
        passed={"<":left<right,">":left>right,"==":left==right,"<=":left<=right}[relation]
        checks.append({"name":name,"left":str(left),"relation":relation,
                       "right":str(right),"passed":passed})
        if not passed:
            raise ArithmeticError("Exact condition failed: "+name)
    for name,value in (("x0",x),("mu",mu),("sigma",sigma),("T",final)):
        require(name+"_positive",value,">",0)
    require("plus_numerator_positive",plus,">",0)
    require("minus_numerator_positive",minus,">",0)
    require("z_plus_squared_below_9_over_16",plus*plus,"<",Fraction(9,16)*denominator)
    require("z_minus_squared_below_121_over_625",minus*minus,"<",Fraction(121,625)*denominator)
    require("y_positive",y,">",0)
    require("y_below_91_over_500",y,"<",Fraction(91,500))
    phi_bound=Fraction(5,12)
    require("one_over_sqrt6_below_5_over_12_squared_test",Fraction(1,6),"<",phi_bound**2)
    cdf_plus=Fraction(1,2)-phi_bound*Fraction(3,4)
    cdf_minus=Fraction(1,2)-phi_bound*Fraction(11,25)
    require("cdf_plus_constant",cdf_plus,"==",Fraction(3,16))
    require("cdf_minus_constant",cdf_minus,"==",Fraction(19,60))
    upper_y=Fraction(91,500)
    taylor=1-upper_y+upper_y**2/2-upper_y**3/6
    exp_floor=Fraction(83,100)
    require("cubic_exp_lower_above_83_over_100",taylor,">",exp_floor)
    first_floor=cdf_plus+exp_floor*cdf_minus
    require("first_event_floor_constant",first_floor,"==",Fraction(1351,3000))
    require("first_event_floor_above_actual_f64_target",first_floor,">",target)
    loss_floor=(first_floor-target)**2/2
    require("strict_loss_floor_positive",loss_floor,">",0)
    display=decimal_bounds(loss_floor)
    require("loss_display_lower_is_outward",Fraction(display["lower"]),"<=",loss_floor)
    require("loss_display_upper_is_outward",loss_floor,"<=",Fraction(display["upper"]))
    if results_path.read_bytes()!=raw:
        raise RuntimeError("Archived input changed during arithmetic review")
    return {
        "schema":"hepta.hcsn.first-event-obstruction.exact-arithmetic.v1",
        "execution_id":execution_id,"execution_kind":"standard-library exact arithmetic only",
        "started_at_utc":started_at,"elapsed_seconds":time.perf_counter()-start,
        "python":platform.python_version(),"input_archive_commit":ARCHIVE_COMMIT,
        "original_scientific_source_commit":SOURCE_COMMIT,
        "original_scientific_execution_id":saved["execution_id"],
        "input_results_sha256":RESULT_SHA256,"input_bytes":len(raw),
        "input_json_pointer":"/baseline_before/contexts/1/parameters",
        "parameter_order":ORDER,"exact_binary64_identities":identities,
        "checker_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "proof_sha256":hashlib.sha256((HERE/"FIRST_EVENT_OBSTRUCTION_ZH.md").read_bytes()).hexdigest(),
        "derived_exact_values":{"plus_numerator":str(plus),"minus_numerator":str(minus),
            "sigma_squared_times_T":str(denominator),"z_plus_squared":str(plus**2/denominator),
            "z_minus_squared":str(minus**2/denominator),"y":str(y),
            "cubic_at_91_over_500":str(taylor),"cubic_minus_83_over_100":str(taylor-exp_floor),
            "target_gap":str(first_floor-target)},
        "strict_expected_count_lower_bound":str(first_floor),
        "strict_point_loss_lower_bound":str(loss_floor),
        "point_loss_bound_decimal_enclosure":display,
        "checks":checks,"all_checks_passed":all(row["passed"] for row in checks),
        "input_bytes_preserved":True,
        "new_calls":{"financial":0,"model":0,"oracle":0,"optimizer":0,"sampling":0,
                     "new_scientific_panel":0},
        "analytic_premises":[
            "Initial state is active at the fixed positive gap, with no initial refractory wait.",
            "Post-hit reset/refractory choices do not change the first hit distribution.",
            "The standard Brownian first-passage formula in FIRST_EVENT_OBSTRUCTION_ZH.md applies.",
            "pi>3, Gaussian symmetry/density formula, and positive fourth-order integral Taylor remainder."],
        "scope":"Any post-hit a,h>0 with fixed archived x0,mu,sigma,T and raw count M. Conditional on computed financial context; not an impossibility result for other parameters, upstream maps, initial phase or changed readout."
    }


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,default=HERE/"RESULTS.json")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--execution-id",default=str(uuid.uuid4()))
    args=parser.parse_args()
    result=check(args.results,args.execution_id)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as destination:
        destination.write(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"execution_id":result["execution_id"],
        "all_checks_passed":result["all_checks_passed"],"check_count":len(result["checks"]),
        "strict_expected_count_lower_bound":result["strict_expected_count_lower_bound"],
        "point_loss_bound_decimal_enclosure":result["point_loss_bound_decimal_enclosure"],
        "elapsed_seconds":result["elapsed_seconds"],"new_calls":result["new_calls"]}))
