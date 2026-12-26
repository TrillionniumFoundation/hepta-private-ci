"""One frozen pure qualification child; no automatic retry or other roles."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
ENTERED=time.monotonic()
EXECUTOR=Path(__file__).resolve().parent
sys.path.insert(0,str(EXECUTOR))
from qualified_io import Recorder,put_json,file_index,regular_bytes,digest
from admission import load_json,environment,source_admission,publication,runtime_job

def main():
    parser=argparse.ArgumentParser()
    for name in ("source","output","source-manifest","executor-manifest","commit","job"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    output=Path(args.output);output.mkdir()
    plan=load_json(EXECUTOR/"PLAN_FIXED.json")
    source=Path(args.source)
    identity={"source_manifest":args.source_manifest,"executor_manifest":args.executor_manifest,
        "commit":args.commit,"runtime_job_id":args.job,"profile":plan["profile"]}
    errors=[];primary=None;recorder=None;answer=None;env=None;work_wall=None
    def error_record(error):
        return {"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    def attempt(name,value):
        try:
            return put_json(output/name,value,plan["limits"]["control_file_bytes"])
        except BaseException as error:
            errors.append({"phase":name,**error_record(error)})
            try:
                sys.stderr.write(json.dumps(errors[-1],sort_keys=True)+"\n");sys.stderr.flush()
            except BaseException:
                pass
            return None
    try:
        attempt("REQUEST.json",{"argv":sys.argv,**identity})
        if errors:
            raise OSError("Original request retention failed")
        if args.source_manifest!=plan["source_manifest_sha256"]:
            raise ValueError("Plan source identity differs")
        science_members=source_admission(source,"SOURCE_MANIFEST.json",args.source_manifest)
        executor_members=source_admission(EXECUTOR,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        _,_,pubid=publication(output.parent/"ROOT_PUBLICATION.json",args.commit,args.source_manifest,args.executor_manifest)
        env=environment(plan,args.job,child=True)
        attempt("ADMISSION.json",{**identity,"environment":env,
            "source_members":science_members,"executor_members":executor_members,
            "root_publication":pubid,"work_deadline_from_process_entry_seconds":plan["limits"]["work_seconds"]})
        if errors:
            raise OSError("Actual admission retention failed")
        sys.path.insert(0,str(source))
        from risk_exact_records import canonical_bytes
        from qualification_cases import run
        recorder=Recorder(output/"records",plan["limits"],canonical_bytes)
        deadline=ENTERED+plan["limits"]["work_seconds"]
        def check():
            if recorder.failures:
                raise OSError("Actual retention failure is latched")
            if time.monotonic()>=deadline:
                raise TimeoutError("Frozen 30-second cooperative work boundary")
            if runtime_job()!=args.job:
                raise ValueError("Runtime owner identity changed")
        check()
        answer=run(check=check,retain=recorder)
        work_wall=time.monotonic()-ENTERED
        # The full answer already exists in record 323 before its source assertion.
        attempt("RESULT.json",{**identity,"schema":"risk.visible-f64-endpoint.actual-result.v1",
            "passed":answer["passed"],"counts":answer["counts"],"calls":answer["calls"],
            "groups":[row["name"] for row in answer["groups"]],
            "complete_answer_record":"records/000323.json",
            "complete_answer_identity":recorder.members.get("000323.json"),
            "actual_records":recorder.completed,"work_wall_seconds":work_wall,
            "model_calls":0,"bank_reads":0,"exp_calls":0,"smt_calls":0,"native_calls":0,
            "original_science_is_unchanged":True})
        if errors or recorder.failures or answer["passed"] is not True:
            raise OSError("Returned qualification was not fully retained")
        if runtime_job()!=args.job:
            raise ValueError("Runtime owner changed after qualification")
    except BaseException as error:
        primary=error_record(error)
        attempt("FAILURE.json",{**identity,"error":primary,
            "actual_retention":None if recorder is None else recorder.state()})
    finally:
        retained=None if recorder is None else recorder.state()
        attempt("RETENTION_STATE.json",retained if retained is not None else {
            "attempted":0,"completed":0,"bytes":0,"last_stage":None,"failures":[],"members":{}})
        attempt("JOURNAL_CLOSE.json",{**identity,"closed":primary is None and not errors and answer is not None,
            "records":0 if recorder is None else recorder.completed,
            "bytes":0 if recorder is None else recorder.bytes,
            "error":primary,"finalization_errors":list(errors)})
        usage=resource.getrusage(resource.RUSAGE_SELF)
        attempt("PROCESS.json",{**identity,
            "status":"PASSED" if primary is None and not errors and answer is not None else "FAILED",
            "error":primary,"finalization_errors":list(errors),"environment":env,
            "work_wall_seconds":work_wall,"wall_seconds":time.monotonic()-ENTERED,
            "cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,
            "maxrss_kib":usage.ru_maxrss,"retry_count":0})
        # Manifest preservation is attempted even after a previous control-write failure.
        try:
            members=file_index(output,("FILE_MANIFEST.json",))
            attempt("FILE_MANIFEST.json",{"schema":"risk.visible-f64-endpoint.actual-manifest.v1",
                **identity,"files":members,"finalization_errors":list(errors)})
        except BaseException as error:
            errors.append({"phase":"manifest_collection",**error_record(error)})
    passed=primary is None and not errors and answer is not None
    if passed:
        try:
            from success import verify_inner
            verify_inner(output,plan,args.source_manifest,args.executor_manifest,args.commit,args.job)
            if runtime_job()!=args.job:
                raise ValueError("Runtime owner changed at final boundary")
        except BaseException as error:
            primary=error_record(error);passed=False
            attempt("FAILURE.json",{**identity,"phase":"final_readback","error":primary})
    summary={"passed":passed and not errors,"profile":plan["profile"],
        "records":0 if recorder is None else recorder.completed,
        "error":primary,"finalization_errors":errors}
    try:
        print(json.dumps(summary,sort_keys=True),flush=True)
    except BaseException:
        return 1
    return 0 if summary["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
