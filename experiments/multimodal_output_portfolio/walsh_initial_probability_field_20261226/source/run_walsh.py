"""One fixed Walsh operator qualification, with original-return retention."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from walsh_io import save,source_manifest,inventory
from walsh_retention import StorageBudget,Recorder,Installed

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--publication",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();status=1;error=None;final_errors=[]
    budget=StorageBudget(output);recorder=installed=None
    original_rows=before=None;result=gate=reader=None;lock=None
    def final_save(name,value):
        return budget.save(output/name,value,final=True)
    try:
        original_rows=source_manifest(HERE,args.source_manifest)
        publication=json.loads(Path(args.publication).read_bytes())
        if publication.get("source_manifest_sha256")!=args.source_manifest or publication.get("authorize_once")!="walsh_initial_first_qualification":
            raise ValueError("Actual published authorization")
        budget.save(output/"ADMISSION.json",{"schema":"hepta.walsh.admission.v1",
          "source_manifest_sha256":args.source_manifest,"publication":publication,
          "argv":sys.argv,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
          "science_matrix_unchanged":True,"new_banks_models_targets_or_training":0})
        import walsh_environment as environment
        budget.save(output/"ACTUAL_LIMITS.json",environment.apply_limits())
        lock=json.loads((HERE/"ENVIRONMENT_LOCK.json").read_bytes())
        budget.save(output/"ENVIRONMENT_PREFLIGHT_RETURN.json",environment.preflight(lock))
        np=environment.numpy_import(lock)
        import initial_walsh_field as field
        import walsh_initial_exact_rank as rank
        import natural400_input as inp
        import qvi_batch as q
        import qualify_walsh_initial as qualifier
        from walsh_reader import verify as read_originals
        from walsh_success import verify as success
        before=environment.loaded()
        budget.save(output/"ENVIRONMENT_BEFORE.json",before)
        recorder=Recorder(output,np,budget,started+115.)
        installed=Installed(recorder,qualifier,field,rank,inp,q,np)
        recorder.snapshot("qualification_binding",{"source_manifest_sha256":args.source_manifest,
            "seed":20261226,"rows":2,"source_call_scope":"original functions, original arguments, one call"})
        recorder.check()
        # run() creates only this new subdirectory. Its three scientific
        # modules are unchanged; only return/storage observation is installed.
        result=qualifier.run(args.source_manifest,output/"numerical")
        recorder.snapshot("qualification_complete_return",result)
        recorder.check()
        installed.close();installed=None
        recorder.close()
        reader=read_originals(recorder.path)
        budget.save(output/"FRAME_READBACK.json",reader)
        counts=recorder.counts()
        gate=success(result,counts,reader)
        budget.save(output/"SUCCESS_GATE_RETURN.json",gate)
        status=0
    except BaseException as exc:
        status=1
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:final_save("FAILURE.json",error)
        except BaseException as secondary:final_errors.append({"stage":"failure","error":repr(secondary)})
    finally:
        if installed is not None:
            try:installed.close()
            except BaseException as exc:final_errors.append({"stage":"restore_wrappers","error":repr(exc)})
        if recorder is not None:
            try:recorder.close()
            except BaseException as exc:final_errors.append({"stage":"record_close","error":repr(exc)})
            try:final_save("ACTUAL_COUNTS.json",recorder.counts())
            except BaseException as exc:final_errors.append({"stage":"counts","error":repr(exc)})
        if before is not None:
            try:
                after=environment.loaded()
                if any(after["files"].get(k)!=v for k,v in before["files"].items()):
                    raise ValueError("Previously loaded file changed")
                environment.preflight(lock)
                final_save("ENVIRONMENT_AFTER.json",after)
            except BaseException as exc:final_errors.append({"stage":"environment_after","error":repr(exc)})
        try:
            rows=source_manifest(HERE,args.source_manifest)
            final_save("SOURCE_AFTER.json",{"source_manifest_sha256":args.source_manifest,
                "files":rows,"unchanged":original_rows is not None and rows==original_rows})
            if original_rows is None or rows!=original_rows:raise ValueError("Exact source closure changed")
        except BaseException as exc:final_errors.append({"stage":"source_after","error":repr(exc)})
        if final_errors:status=1
        process={"schema":"hepta.walsh.process.v1","status":"PASSED" if status==0 else "FAILED",
          "error":error,"finalization_errors":final_errors,"wall_seconds":time.monotonic()-started,
          "usage":list(resource.getrusage(resource.RUSAGE_SELF)),"success_gate":gate,
          "returned_original_result_passed":result is not None and result.get("status")=="PASSED",
          "automatic_retry":False,"new_training_or_adoption":False}
        try:
            print(json.dumps({"status":process["status"],"output":str(output),
                "original_api_requests":None if recorder is None else recorder.call_id,
                "wall_seconds":process["wall_seconds"]},sort_keys=True),flush=True)
        except BaseException as exc:
            status=1;process["status"]="FAILED"
            final_errors.append({"stage":"final_print","error":repr(exc)})
        try:final_save("PROCESS.json",process)
        except BaseException as exc:
            status=1;final_errors.append({"stage":"process","error":repr(exc)})
        try:final_save("FILE_MANIFEST.json",{"files":inventory(output),"finalization_errors":final_errors})
        except BaseException:status=1
    return status

if __name__=="__main__":raise SystemExit(main())
