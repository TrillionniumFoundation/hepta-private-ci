"""Targeted new tail points; no replay of the original trajectory panel."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import time
import traceback
import numpy as np
import mpmath
from mpmath import mp

ROOT=Path(__file__).resolve().parent

def identity(path):
    b=path.read_bytes()
    return {"file":path.name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def verify(manifest_sha):
    p=ROOT/"SOURCE_FREEZE.json"
    if identity(p)["sha256"]!=manifest_sha:
        raise ValueError("Manifest differs")
    rows=json.loads(p.read_text())["files"]
    for row in rows:
        if Path(row["file"]).name!=row["file"] or identity(ROOT/row["file"])!=row:
            raise ValueError("Frozen member differs")
    required={"population_flow.py","population_flow_v1_frozen.py","qualification_io_frozen.py",
              "qualify_population_tail.py","protocol.json","run_once.py"}
    if not required.issubset({row["file"] for row in rows}):
        raise ValueError("Required frozen dependency omitted")
    return rows

def reference(p,inputs,features):
    value=mp.mpf(float(inputs))
    h=mp.mpf(float(p["spacing"]))
    width=mp.mpf(float(p["maximum_speed"]))-mp.mpf(float(p["minimum_speed"]))
    wc,wp=mp.mpf(float(p["weight_call"])),mp.mpf(float(p["weight_risk"]))
    result={key:[] for key in ("input_derivative","weight_derivative","speed","down","up")}
    D=mp.mpf(float(p["diffusion_coefficient"]))
    for i,(call,risk) in enumerate(zip(features["call"],features["risk"])):
        C,P=mp.mpf(float(call)),mp.mpf(float(risk))
        argument=value+wp*P-wc*C
        exponential=mp.exp(argument)
        slope=exponential/(1+exponential)**2
        rate_slope=width*slope/h
        speed=mp.mpf(float(p["minimum_speed"]))+width*exponential/(1+exponential)
        result["input_derivative"].append(rate_slope)
        result["weight_derivative"].append([-rate_slope*C,rate_slope*P])
        result["speed"].append(speed)
        result["down"].append((2 if i==p["nodes"]-1 else 1)*D/h**2+speed/h)
        result["up"].append(mp.mpf(0) if i==p["nodes"]-1 else D/h**2)
    return result

def strings(value,digits):
    if isinstance(value,dict):
        return {key:strings(v,digits) for key,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [strings(v,digits) for v in value]
    return mp.nstr(value,digits,min_fixed=0,max_fixed=0,strip_zeros=False)

def one_case(rec,core,parent,cfg,case):
    name=case["id"]
    p=dict(cfg["base"])
    p["feature_gain"]=case["feature_gain"]
    p["maximum_speed"]=case.get("maximum_speed",p["maximum_speed"])
    new=rec.call(name+"/new_checked","new_checked",core.checked,(p,),{"config":p})
    old=rec.call(name+"/parent_checked","parent_checked",parent.checked,(p,),{"config":p})
    features=rec.call(name+"/features","new_features",core.features,(new,),{"config":new})
    result=rec.call(name+"/new_rates","new_coefficients",core.coefficients,(new,case["input"],features),
                    {"config":new,"input":case["input"],"features":features})
    legacy=rec.call(name+"/parent_rates","parent_coefficients",parent.coefficients,(old,case["input"],features),
                    {"config":old,"input":case["input"],"features":features})
    rec.save(name+"/mp_input",{"config":new,"input":case["input"],"features":features})
    rec.calls["mp_reference"]=rec.calls.get("mp_reference",0)+1
    begin=time.perf_counter()
    try:
        with mp.workdps(cfg["reference"]["precision"]):
            oracle=reference(new,case["input"],features)
            raw=strings(oracle,cfg["reference"]["serialized_digits"])
    finally:
        rec.seconds["scientific_calls"]+=time.perf_counter()-begin
    rec.json(name+"/mp_reference",raw)
    a=float.fromhex(cfg["reference"]["atol_hex"])
    r=cfg["reference"]["rtol"]
    for key,expected in (("down_input_derivative",oracle["input_derivative"]),
                         ("down_weight_jacobian",oracle["weight_derivative"])):
        rec.close(name+"_mp_"+key,result[key],expected,a,r)
    for key in ("speed","down","up"):
        rec.close(name+"_mp_"+key,result[key],oracle[key],2e-14,2e-14)
        rec.close(name+"_parent_forward_"+key,result[key],legacy[key],1e-15)
    mp_weight=np.asarray(oracle["weight_derivative"],dtype=float)
    rec.save(name+"/derivative_comparison",{"new":result["down_weight_jacobian"],
              "parent":legacy["down_weight_jacobian"],"mp_binary64":mp_weight,
              "new_input":result["down_input_derivative"],"parent_input":legacy["down_input_derivative"],
              "mp_input_binary64":np.asarray(oracle["input_derivative"],dtype=float)})
    if case.get("expect_parent_zero_call"):
        rec.check(name+"_parent_zero_defect_observed",np.all(legacy["down_weight_jacobian"][:,0]==0))
        rec.check(name+"_rescued_call_derivative",np.all(result["down_weight_jacobian"][:,0]!=0))
    if case.get("expect_parent_zero_input"):
        rec.check(name+"_parent_zero_input_defect_observed",np.all(legacy["down_input_derivative"]==0))
        rec.check(name+"_rescued_input_derivative",np.all(result["down_input_derivative"]!=0))
    if case.get("expect_all_zero"):
        rec.close(name+"_zero_width_weight",result["down_weight_jacobian"],np.zeros((p["nodes"],2)),a)
        rec.close(name+"_zero_width_input",result["down_input_derivative"],np.zeros(p["nodes"]),a)
    return {"case":name,"input":case["input"],"feature_gain":case["feature_gain"],
            "maximum_call_derivative":float(np.max(np.abs(result["down_weight_jacobian"][:,0]))),
            "parent_maximum_call_derivative":float(np.max(np.abs(legacy["down_weight_jacobian"][:,0]))),
            "mp_maximum_call_derivative":float(np.max(np.abs(mp_weight[:,0])))}

def run(output,manifest_sha,source_commit):
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    before=verify(manifest_sha)
    helper=load("hcsn_tail_records",ROOT/"qualification_io_frozen.py")
    rec=helper.Records(output)
    rec.json("source_identity_before",before)
    cfg=json.loads((ROOT/"protocol.json").read_text())
    rec.json("protocol_used",cfg)
    rec.json("runtime",{"numpy":np.__version__,"mpmath":mpmath.__version__,"source_commit":source_commit,
                        "manifest_sha256":manifest_sha,"old_panel_replays":0})
    core=load("hcsn_population_v2",ROOT/"population_flow.py")
    parent=load("hcsn_population_v1_frozen",ROOT/"population_flow_v1_frozen.py")
    failures=[]
    rows=[]
    for case in cfg["cases"]:
        try:
            rows.append(one_case(rec,core,parent,cfg,case))
        except Exception as error:
            details={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
            rec.json(case["id"]+"/failure",details)
            rec.check(case["id"]+"_completed",False,**details)
            failures.append({"case":case["id"],**details})
    p=dict(cfg["base"])
    p["diffusion"]=float.fromhex(cfg["diffusion_underflow"]["sigma_hex"])
    try:
        old=rec.call("diffusion_underflow/parent","parent_checked",parent.checked,(p,),{"config":p})
        rec.check("parent_zero_diffusion_defect_observed",old["diffusion_coefficient"]==0.)
        rec.call("diffusion_underflow/new","new_checked",core.checked,(p,),{"config":p},core.DomainError)
    except Exception as error:
        details={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        rec.json("diffusion_underflow/failure",details)
        rec.check("diffusion_underflow_completed",False,**details)
        failures.append(details)
    after=verify(manifest_sha)
    rec.json("source_identity_after",after)
    rec.check("frozen_sources_unchanged",before==after)
    for key,value in cfg["expected_counts"].items():
        rec.check("count_"+key,rec.calls.get(key,0)==value,observed=rec.calls.get(key,0),expected=value)
    rec.check("all_cases_completed",len(rows)==len(cfg["cases"]))
    failed=[x for x in rec.checks if not x["passed"]]
    rec.json("artifact_manifest",{"files":list(rec.files)})
    elapsed=time.perf_counter()-started
    report={"schema":"hcsn.population-tail.results.v2","passed":not failed and not failures,
            "source_commit":source_commit,"manifest_sha256":manifest_sha,"checks_total":len(rec.checks),
            "checks_failed":len(failed),"failed_checks":failed,"checks":rec.checks,"exceptions":failures,
            "counts":rec.calls,"cases":rows,"source_before":before,"source_after":after,
            "wall_before_summary_seconds":elapsed,"phase_seconds_before_summary":dict(rec.seconds),
            "unclassified_before_summary_seconds":elapsed-sum(rec.seconds.values()),
            "scope":"Seven new coefficient points and a zero-D rejection; fixed saved features at MP120. No old trajectory replay, all-domain or new training claim."}
    rec.json("summary",report)
    print(json.dumps({"passed":report["passed"],"checks_total":len(rec.checks),"checks_failed":len(failed),
                      "counts":rec.calls,"wall_after_summary_seconds":time.perf_counter()-started,
                      "phase_seconds_after_summary":dict(rec.seconds)},allow_nan=False))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    if not re.fullmatch("[0-9a-f]{64}",args.manifest_sha256):
        parser.error("Full manifest SHA required")
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit):
        parser.error("Full commit required")
    raise SystemExit(run(args.output,args.manifest_sha256,args.source_commit))
