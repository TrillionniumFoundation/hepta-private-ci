"""Necessary, not sufficient, first-layer budget at fixed original readout cap."""
import os,resource,signal,time
START,CPU=time.monotonic(),time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.umask(0o077);signal.alarm(15)
import sys,json,hashlib
from pathlib import Path
from fractions import Fraction
PROOF_SHA="a0d31d7ec22ca9825252b8c7dd274cef78fef6f4503c42fcd8b4f6b372e582c1"
SOURCE_SHA="d57392cc46442eefb07854e53dacae12ac7859af74e993acfb194a2031e59099"
def value(item):
    denominator=int(item["denominator"])
    if denominator<=0:raise ValueError("Invalid rational denominator")
    return Fraction(int(item["numerator"]),denominator)
def record(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"approximation":float(x)}
def main():
    raw=Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PROOF_SHA:raise ValueError("Frozen actual proof result differs")
    source=json.loads(raw)
    if (source["source_sha256"]!=SOURCE_SHA or source["status"]!="EXACT_RATIONAL_GLOBAL_COMPARISON_COMPLETE"
        or source["all_two_parent_anchored_targets_excluded"] is not True):
        raise ValueError("Exact proof state differs")
    parents={}
    for name,item in source["parents"].items():
        R3=value(item["outward_radius_bounds"]["R3"])
        R1=value(item["outward_radius_bounds"]["R1"])
        W=value(item["norm_upper_bounds"]["full_parent_readout"])
        S=value(item["norm_upper_bounds"]["u_sum"])
        d=value(item["norm_upper_bounds"]["captured_feature_difference"])
        required=value(item["required_increase"])
        coefficient=Fraction(113,100)*(W+R3)*S;readout=R3*d
        if coefficient<=0:raise ValueError("No finite positive budget coefficient")
        lower=max(Fraction(0),(required-readout)/coefficient)
        if coefficient*R1+readout!=value(item["exact_upper"]):raise ArithmeticError("Original bound reconstruction")
        if required>readout and coefficient*lower+readout!=required:raise ArithmeticError("Necessary surface algebra")
        gap=required-(coefficient*R1+readout)
        if lower>0 and coefficient*(lower-R1)!=gap:raise ArithmeticError("Gap/surface identity")
        parents[name]={"fixed_readout_cap_upper":record(R3),
            "first_layer_required_norm_necessary_lower":record(lower),
            "original_first_layer_cap_upper":record(R1),
            "necessary_lower_to_original_cap_ratio":record(lower/R1),
            "necessary_lower_minus_original_cap":record(lower-R1),
            "coefficient_of_first_layer_norm":record(coefficient),"readout_only_upper":record(readout),
            "exceeds_original_per_layer_only_cap":lower**2>value(item["reference_squared_caps"]["first_layer"]),
            "exceeds_original_global_cap":lower**2>value(item["reference_squared_caps"]["joint"]),
            "sufficiency_proved":False,"original_acceptance_budget_changed":False}
    result={"schema":"pft.fixed-readout-necessary-first-layer-budget.v1",
        "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_exact_proof_sha256":PROOF_SHA,"parents":parents,
        "scope":"same captured-feature-anchored continuous model and frozen target; necessary relaxation only",
        "ideal_or_fp32_model_extension":False,"production_adopted":False,
        "model_loads":0,"model_forwards":0,"cost":{"cpu_seconds":time.process_time()-CPU,
            "wall_seconds":time.monotonic()-START,"rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024},
        "limits":{"cpu_seconds":5,"wall_seconds":15,"address_space_bytes":256*1024**2,
            "threads":len(list(Path("/proc/self/task").iterdir()))}}
    output=Path(sys.argv[2])
    with output.open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")
    print(json.dumps({"status":"EXACT_NECESSARY_BUDGET_SURFACE_COMPLETE","parents":{
        k:{"R1_necessary_lower":v["first_layer_required_norm_necessary_lower"]["approximation"],
           "ratio_to_original":v["necessary_lower_to_original_cap_ratio"]["approximation"]}
        for k,v in parents.items()},"cost":result["cost"]},sort_keys=True))
if __name__=="__main__":main()
