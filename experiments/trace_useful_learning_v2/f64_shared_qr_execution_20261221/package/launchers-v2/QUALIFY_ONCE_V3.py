#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys,traceback,types
COMMON_SHA="35c0d8f63e391a4d74f52ee3db38e1f4f8d7483d711fc6d722fd2aee5e9c0fc9"
common_path=Path(__file__).with_name("runner_common_v1.py")
common_raw=common_path.read_bytes()
if hashlib.sha256(common_raw).hexdigest()!=COMMON_SHA:raise RuntimeError("frozen runner helper")
C=types.ModuleType("p15_f64_runner_common")
exec(compile(common_raw,str(common_path),"exec"),C.__dict__)
RUN=C.ROOT/"qualification-v1"
BINDING=C.ROOT/"preparation/QUALIFICATION_BINDING_V1.json"
# A future reviewed revision fills only this actual post-compile binding.
EXPECTED_BINDING_SHA="3f014f67804d1619e5f294a7a0312d38cba6b2f6610117ce4d685898bafd49b6"
PYTHON="/usr/bin/python3.14"
PYTHON_PIN=C.ROOT/"preparation/PYTHON_RUNTIME_PIN_V1.json"
PYTHON_PIN_SHA="bd6967d5a6a28310f2831841d34246c53f2b7e9fbda489f7c5876cdc876d6222"
CHECKER_SHA="068e9acba7f0752c63e0fd8d9076fe1dc0dd5ec8c8a196c186ce0126648600e0"
TOTAL=16*1024*1024

def actual_result(path):
    if not path.is_file():return {"present":False}
    pin=C.file_pin(path)
    try:
        value=C.json_read(path)
        keys=("status","counts","actual_counts_before_control_output","coverage_gate_reached",
          "post_identity_rechecks_completed","all_four_selected_coefficients_same_original_bytes","cells")
        summary={key:value[key] for key in keys if key in value}
        if "checks" in value:
            summary["checks_total"]=len(value["checks"])
            summary["checks_passed"]=sum(bool(row["ok"]) for row in value["checks"])
        return {"present":True,"pin":pin,"summary":summary,"full_record_retained_at":str(path)}
    except BaseException as exc:return {"present":True,"pin":pin,"parse_error":str(exc)}

def main():
    created_here=False;budget=None;binding=None
    result={"schema":"hepta.p15.f64-qr.qualification-once.v1","status":"FAILED",
      "core_calls_attempted":0,"checker_calls_attempted":0,"model_calls":0,"target_calls":0,
      "automatic_retry":False,"source_and_runtime_postcheck":False}
    try:
        if EXPECTED_BINDING_SHA is None:raise RuntimeError("draft unbound: actual ELF/compile receipt must be reviewed first")
        raw=BINDING.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=EXPECTED_BINDING_SHA:raise RuntimeError("qualification binding")
        binding=json.loads(raw)
        RUN.mkdir(exist_ok=False);created_here=True
        budget=C.Budget(RUN,C.SCIENCE_FILE,TOTAL)
        result["binding_sha256"]=EXPECTED_BINDING_SHA
        result["source_before"]=C.check_bundle(budget)
        result["python_runtime_before"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
        compile_result_path=Path(binding["compile_result"]["path"])
        C.require_pin(compile_result_path,binding["compile_result"],budget,exact_inode=True)
        compiled=C.json_read(compile_result_path)
        if compiled["status"]!="SUCCEEDED" or compiled["compiler_successes"]!=1:
            raise RuntimeError("actual compile did not succeed")
        if compiled["source_before"]["manifest_sha256"]!=C.MANIFEST_SHA or not compiled["source_and_runtime_postcheck"]:
            raise RuntimeError("compile source/postcheck identity")
        elf=Path(binding["elf"]["path"])
        C.require_pin(elf,binding["elf"],budget,exact_inode=True)
        runtime_path=Path(binding["elf_runtime_manifest"]["path"])
        result["elf_runtime_before"]=C.check_runtime(runtime_path,binding["elf_runtime_manifest"]["sha256"],budget)
        checker=C.BUNDLE/"source-v1/check_f64_shared_qr_v1.py"
        if C.file_pin(checker,budget)["sha256"]!=CHECKER_SHA:raise RuntimeError("checker source")
        C.json_new(RUN/"START.json",{"binding_sha256":EXPECTED_BINDING_SHA,
          "source_manifest_sha256":C.MANIFEST_SHA,"elf":binding["elf"],
          "core_argv":[str(elf),str(C.BUNDLE/"inputs"),str(RUN/"native")],
          "checker_argv":[PYTHON,"-B",str(checker),str(C.BUNDLE),str(RUN/"native"),str(RUN/"exact-check")],
          "resources":{"CPU":1,"affinity":[0],"nice":19,"address_space_bytes":C.AS,
            "CPU_seconds_total":60,"wall_seconds_total":90,"MemoryMax_bytes":C.AS,
            "file_bytes":C.SCIENCE_FILE,"retained_output_bytes":TOTAL},
          "cost_policy":"separate core wait4, checker wait4, runner and managed cgroup total; all source/runtime checks and output retained"})
        result["core_calls_attempted"]=1
        budget.run_stage("core",[str(elf),str(C.BUNDLE/"inputs"),str(RUN/"native")])
        result["checker_calls_attempted"]=1
        budget.run_stage("exact-checker",[PYTHON,"-B",str(checker),str(C.BUNDLE),str(RUN/"native"),str(RUN/"exact-check")])
        checked=C.json_read(RUN/"exact-check/RESULT.json")
        if checked["status"]!="QUALIFIED_SAVED_MOMENT_SSE" or not checked["coverage_gate_reached"] or not checked["post_identity_rechecks_completed"]:
            raise RuntimeError("exact numerical qualification rejected")
        if not checked["checks"] or not all(row["ok"] for row in checked["checks"]):
            raise RuntimeError("exact checker has failed checks")
        result["source_after"]=C.check_bundle(budget)
        result["python_runtime_after"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
        result["elf_runtime_after"]=C.check_runtime(runtime_path,binding["elf_runtime_manifest"]["sha256"],budget)
        C.require_pin(compile_result_path,binding["compile_result"],budget,exact_inode=True)
        C.require_pin(elf,binding["elf"],budget,exact_inode=True)
        result["source_and_runtime_postcheck"]=True
        result["numerical_qualification"]="same saved-moment SSE only; CE separately unavailable for changed selected coefficients"
        budget.check()
        result["status"]="SUCCEEDED"
    except BaseException as exc:
        if not created_here:
            print("qualification refused before creating new output; existing files unchanged: "+str(exc),file=sys.stderr)
            return 2
        result["failure"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        if budget is not None and binding is not None:
            try:
                result["source_after"]=C.check_bundle(budget)
                result["python_runtime_after"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
                result["elf_runtime_after"]=C.check_runtime(Path(binding["elf_runtime_manifest"]["path"]),binding["elf_runtime_manifest"]["sha256"],budget)
                result["source_and_runtime_postcheck"]=True
            except BaseException as post:result["postcheck_error"]=type(post).__name__+": "+str(post)
    result["native_result"]=actual_result(RUN/"native/RESULT.json")
    result["exact_checker_result"]=actual_result(RUN/"exact-check/RESULT.json")
    # Full directory inventory is independent of RESULT.cells on structural failure.
    return C.finish(RUN,budget,result,C.SCIENCE_FILE,TOTAL)

if __name__=="__main__":raise SystemExit(main())
