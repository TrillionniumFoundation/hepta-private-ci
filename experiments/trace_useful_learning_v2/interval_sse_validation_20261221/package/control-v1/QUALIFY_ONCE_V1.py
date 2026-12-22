#!/usr/bin/env python3
"""Draft until an actual successful compile receipt and ELF binding are frozen."""
from pathlib import Path
import hashlib,json,re,sys,time,traceback
from runner_common_v1 import *

RUN=ROOT/"qualification-v1"
BUILD=ROOT/"build-v1-codegen1"
BINDING=ROOT/"qualification-binding-v1/BINDING.json"
PYTHON_MANIFEST=ROOT/"runtime-v2/PYTHON_RUNTIME_PIN_V2.json"
PYTHON_SHA="66615e6dfc28e6ce74516c37bc923fa6dce278db6219f5e73955f358a1cfb138"
TOTAL=16*1024*1024
run_created_here=False

def measured_parent(name,function,result,budget):
    wall=time.monotonic();cpu=time.process_time()
    try:return function()
    finally:
        result.setdefault("parent_work",[]).append({"stage":name,"cpu_seconds":time.process_time()-cpu,
            "wall_seconds":time.monotonic()-wall,"scope":"actual controller CPU/wall for this named block; not native child CPU"})
        budget.check()

def actual_compile(binding,budget):
    for name,path in [("compile_result",BUILD/"RESULT.json"),("elf_runtime",BUILD/"ELF_RUNTIME_PIN_V1.json"),
                      ("compile_authority",ROOT/"qualification-binding-v1/COMPILE_AUTHORITY_V1.json")]:
        row=binding[name]
        if row["path"]!=str(path):raise RuntimeError("compile binding path")
        require_pin(path,row,budget,exact_inode=True)
    authority=json_read(ROOT/"qualification-binding-v1/COMPILE_AUTHORITY_V1.json")
    if authority.get("state")!="succeeded" or authority.get("exit_code")!=0 or authority.get("cancelled") is not False or authority.get("timed_out") is not False or authority.get("terminal_publication_confirmed") is not True:
        raise RuntimeError("actual compile authority not successful")
    compiled=json_read(BUILD/"RESULT.json")
    runtime=json_read(BUILD/"ELF_RUNTIME_PIN_V1.json")
    if compiled.get("schema")!="p15-interval-compile-control-v1" or compiled.get("status")!="SUCCEEDED" or compiled.get("compiler_calls_attempted")!=1:
        raise RuntimeError("actual one-compile receipt")
    if runtime["elf"]!=compiled["elf"] or binding["elf"]!=runtime["elf"]:raise RuntimeError("actual ELF identities disagree")
    if runtime["elf"]["path"]!=str(BUILD/"interval_sse_v1"):raise RuntimeError("ELF output path")
    for name,value in [("source_manifest_sha256",MANIFEST_SHA),("input_manifest_sha256",INPUT_MANIFEST_SHA),("python_manifest_sha256",PYTHON_SHA)]:
        if runtime[name]!=value or binding[name]!=value:raise RuntimeError("binding source/runtime identity "+name)
    require_pin(runtime["elf"]["path"],runtime["elf"],budget,exact_inode=True)
    for row in runtime["libraries"]:require_pin(row["path"],row,budget,exact_inode=True)
    return runtime

def native_byte_and_ieee_records(budget):
    directory=RUN/"native-output"
    expected={"RESULT.json","STAGES.json"}
    for c in (4,5,6,7):
        for m in range(4):expected.update({f"cell_{c}/mask_{m}.json",f"cell_{c}/mask_{m}.bounds.f64le"})
    actual={p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    if actual!=expected:raise RuntimeError("native full 34-file roster")
    pins=[file_pin(directory/p,budget) for p in sorted(actual)]
    report=json_read(directory/"RESULT.json")
    if report.get("schema")!="p15-interval-sse-native-v1" or report.get("status")!="COMPLETE_INTERVAL_BOUNDS" or report.get("error") is not None:
        raise RuntimeError("native interval result incomplete")
    for key,value in json_read(BUNDLE/"EXECUTION_PLAN_V1.json")["required_core_counts"].items():
        if type(report["counts"].get(key)) is not int or report["counts"][key]!=value:raise RuntimeError("native actual count "+key)
    phases=["start"]+[f"cell{c}.{phase}" for c in (4,5,6,7) for phase in ("before","after")]+["end"]
    observations=report["fp_observations"]
    if [x["phase"] for x in observations]!=phases:raise RuntimeError("actual FP record phases")
    if observations[0]["environment"]!=report["initial_fp_environment"] or observations[-1]["environment"]!=report["final_fp_environment"]:raise RuntimeError("FP endpoint record identity")
    controls=[]
    for row in observations:
        env=row["environment"];mx=int(env["mxcsr_hex"],16);cw=int(env["x87_control_hex"],16)
        if mx&0xffc0!=0x1f80 or cw&0x0c3f!=0x003f:raise RuntimeError("FP control record")
        controls.append((mx&0xffc0,cw))
    if any(x!=controls[0] for x in controls):raise RuntimeError("FP controls changed between observations")
    return {"native_report_pin":file_pin(directory/"RESULT.json",budget),"actual_counts":report["counts"],
        "files":pins,"fp_observations":observations,
        "scope":"Checks saved byte identities and observed FP records; does not prove an unobserved interval of execution or perform new native probes."}

def preserve_actual_prefix(result):
    for label,path,key in [("native",RUN/"native-output/RESULT.json","counts"),
                           ("checker",RUN/"checker-output/RESULT.json","actual_counts_before_result")]:
        if path.is_file():
            try:
                report=json_read(path)
                result[label+"_actual_saved_outcome"]={"status":report.get("status"),"counts":report.get(key),"pin":file_pin(path)}
            except BaseException as exc:result[label+"_prefix_read_error"]=type(exc).__name__+": "+str(exc)

def main():
    global run_created_here
    if len(sys.argv)!=3 or any(not re.fullmatch("[0-9a-f]{64}",x) for x in sys.argv[1:]):
        raise ValueError("expected frozen control-manifest and actual-compile binding SHA256")
    control_sha,binding_sha=sys.argv[1:]
    raw=BINDING.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=binding_sha:raise RuntimeError("actual compile binding SHA256")
    binding=json.loads(raw)
    if binding.get("schema")!="p15-interval-qualification-binding-v1":raise RuntimeError("qualification binding schema")
    if RUN.exists():raise FileExistsError("once-only output already exists: "+str(RUN))
    RUN.mkdir(mode=0o700);run_created_here=True
    budget=None
    result={"schema":"p15-interval-qualification-control-v1","status":"FAILED","core_calls_attempted":0,
        "checker_calls_attempted":0,"new_model_calls":0,"new_solver_calls":0,"new_target_calls":0,
        "new_mask_selections":0,"automatic_retry":False,"control_manifest_sha256":control_sha,"compile_binding_sha256":binding_sha}
    try:
        budget=Budget(RUN,SCIENCE_FILE,TOTAL)
        json_new(RUN/"START.json",{"schema":"p15-interval-qualification-start-v1","run":str(RUN),
            "control_manifest_sha256":control_sha,"actual_compile_binding_sha256":binding_sha,
            "limits":{"cpu_seconds":CPU_SECONDS,"wall_seconds":WALL_SECONDS,"as_bytes":AS,"per_file_bytes":SCIENCE_FILE,"total_output_bytes":TOTAL},
            "initial_resources":budget.measures()})
        def preflight():
            return {"controls":check_controls(control_sha,budget),"source":check_bundle(budget),"inputs":check_inputs(budget),
                "python_runtime":check_runtime(PYTHON_MANIFEST,PYTHON_SHA,budget),"native_runtime":actual_compile(binding,budget)}
        result["precheck"]=measured_parent("identity_precheck",preflight,result,budget)
        argv=[str(BUILD/"interval_sse_v1"),str(INPUTS/"rows"),str(INPUTS/"coefficients"),str(RUN/"native-output")]
        result["core_calls_attempted"]+=1
        result["core_stage"]=budget.run_stage("interval_core",argv)
        result["byte_and_ieee_records"]=measured_parent("post_core_byte_and_ieee_record_check",lambda:native_byte_and_ieee_records(budget),result,budget)
        argv=["/usr/bin/python3","-B",str(BUNDLE/"source-v1/check_interval_sse_v1.py"),str(INPUTS),str(RUN/"native-output"),str(RUN/"checker-output"),INPUT_MANIFEST_SHA]
        result["checker_calls_attempted"]+=1
        result["exact_reference_checker_stage"]=budget.run_stage("exact_reference_checker",argv)
        checked=json_read(RUN/"checker-output/RESULT.json")
        if checked.get("status")!="QUALIFIED_FIXED_SSE_INTERVALS" or checked.get("coverage_gate_reached") is not True or checked.get("post_identity_rechecks_completed") is not True or not checked.get("checks") or not all(x.get("ok") is True for x in checked["checks"]):raise RuntimeError("independent exact-reference qualification incomplete")
        for key,value in json_read(BUNDLE/"EXECUTION_PLAN_V1.json")["required_checker_counts"].items():
            if type(checked["actual_counts_before_result"].get(key)) is not int or checked["actual_counts_before_result"][key]!=value:raise RuntimeError("checker actual count "+key)
        result["checker_observed_checks"]={"total":len(checked["checks"]),"all_true":True}
        result["checker_saved_face_stages"]=checked["stages"]
        result["checker_cost_scope"]="Full checker child: byte/IEEE/source checks, actual 16-face rational enclosure comparison, retained old lower comparisons, output and identity postchecks. Saved face stages are a subset, not the whole cost. No original dense-moment/exact solve is repeated."
        result["postcheck"]=measured_parent("identity_postcheck",preflight,result,budget)
        if BINDING.read_bytes()!=raw:raise RuntimeError("binding changed during qualification")
        result["status"]="SUCCEEDED"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    preserve_actual_prefix(result)
    result["retained_prior_qualification_scope"]="Existing full exact rank/KKT and coefficient qualification and existing unchanged-coefficient CE remain separate evidence. This event bounds the same physical SSE; it grants no source-owner/runtime-use permission."
    return finish(RUN,budget,result,SCIENCE_FILE,TOTAL)

if __name__=="__main__":
    try:code=main()
    except BaseException as exc:
        if run_created_here:
            try:json_new(RUN/"LAUNCHER_ERROR.json",{"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
            except BaseException:pass
        raise
    raise SystemExit(code)
