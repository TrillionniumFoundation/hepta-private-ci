"""One child. Complete returned evidence precedes assertions; failure is nonzero."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent
sys.path[:0]=[str(HERE),str(SOURCE/"vendor_c0/research"),str(SOURCE/"vendor_c0/legacy")]
from integration_io import save,write,read_bound,source_manifest,inventory,record

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--build-binding",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();status=1;error=None;final_errors=[]
    store=meter=environment_before=result=None
    source_rows=None;np=None
    try:
        source_rows=source_manifest(SOURCE,args.source_manifest)
        build=json.loads(Path(args.build_binding).read_bytes())
        if build["build_source_manifest_sha256"]!="59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551":
            raise ValueError("The original compiled native source identity differs")
        publication=json.loads((output.parent/"PUBLICATION.original.json").read_bytes())
        save(output/"ADMISSION.json",{"source_manifest_sha256":args.source_manifest,
            "publication":publication,"build_binding":build,"argv":sys.argv,
            "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "role":"pure16-then-three-fixed-real-N2-research-endpoints","no_eval":True})
        import integration_environment as environment
        save(output/"ACTUAL_LIMITS.json",environment.apply_limits())
        lock=json.loads((SOURCE/"bindings/ENVIRONMENT_LOCK.json").read_bytes())
        import natural400_runtime as runtime
        save(output/"ENVIRONMENT_PREFLIGHT_RETURN.json",runtime.preflight(lock))
        runtime.locked_files(lock)
        save(output/"NUMPY_IMPORT_INTENT.json",{"new_import":True})
        import numpy as np
        save(output/"NUMPY_IMPORT_RETURN.json",{"version":np.__version__,"file":np.__file__})
        environment_before=environment.before(lock,np)
        save(output/"ENVIRONMENT_BEFORE.json",environment_before)
        from n4_retention import Store
        from endpoint_study import Meter,run
        store=Store(output/"records",seconds=120.,raw_cap=768<<20)
        meter=Meter(store)
        # The deadline includes all imports/admission/readback in this child.
        store.deadline=started+120.
        bindings=json.loads((SOURCE/"bindings/INPUT_BINDING.json").read_bytes())
        baseline=json.loads((SOURCE/"bindings/BASELINE_BINDING.json").read_bytes())
        result=run(meter,bindings,baseline,build,str(output),args.source_manifest)
        save(output/"RESULT_RETURN_BEFORE_ASSERT.json",result)
        if result.get("passed") is not True:raise AssertionError("Endpoint study returned failure")
        save(output/"RESULT.json",result)
        status=0
    except BaseException as exc:
        status=1;error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:save(output/"FAILURE.json",error)
        except BaseException as secondary:final_errors.append({"stage":"failure","error":repr(secondary)})
    finally:
        # No earlier failure suppresses later independent preservation attempts.
        if meter is not None:
            try:meter.finish()
            except BaseException as exc:final_errors.append({"stage":"meter_finish","error":repr(exc)})
            try:save(output/"ACTUAL_COUNTS.json",meter.record())
            except BaseException as exc:final_errors.append({"stage":"counts","error":repr(exc)})
        if store is not None:
            try:store.close()
            except BaseException as exc:final_errors.append({"stage":"store_close","error":repr(exc)})
        if environment_before is not None:
            try:save(output/"ENVIRONMENT_AFTER.json",environment.after(lock,environment_before))
            except BaseException as exc:final_errors.append({"stage":"environment_after","error":repr(exc)})
        try:
            rows=source_manifest(SOURCE,args.source_manifest)
            save(output/"SOURCE_AFTER.json",{"source_manifest_sha256":args.source_manifest,
                                            "all_members":rows,"unchanged":rows==source_rows})
            if source_rows is not None and rows!=source_rows:
                raise ValueError("Source changed")
        except BaseException as exc:final_errors.append({"stage":"source_after","error":repr(exc)})
        if final_errors:status=1
        process={"status":"PASSED" if status==0 else "FAILED","error":error,
            "finalization_errors":final_errors,"study_returned_passed":result is not None and result.get("passed") is True,
            "wall_seconds":time.monotonic()-started,"usage":list(resource.getrusage(resource.RUSAGE_SELF)),
            "actual_counts":None if meter is None else meter.record(),"automatic_retry":False}
        try:save(output/"PROCESS.json",process)
        except BaseException as exc:
            status=1;final_errors.append({"stage":"process","error":repr(exc)})
        try:save(output/"FILE_MANIFEST.json",{"files":inventory(output),"finalization_errors":final_errors})
        except BaseException:status=1
    try:
        print(json.dumps({"status":"PASSED" if status==0 else "FAILED","output":str(output),
                          "process_file":str(output/"PROCESS.json")},sort_keys=True),flush=True)
    except BaseException:
        status=1
    return status

if __name__=="__main__":raise SystemExit(main())
