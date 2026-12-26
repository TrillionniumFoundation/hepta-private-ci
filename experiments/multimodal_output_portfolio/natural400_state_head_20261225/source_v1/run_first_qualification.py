"""First fixed state-to-head boundary qualification; no old matrix or training."""
import time
ENTERED=time.monotonic()
import argparse
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import preserve,record
from natural400_identity import hex_id,sources

NUMERICAL_MODULES=("natural400_common","natural400_readout","natural400_heads",
    "natural400_composed","natural400_records","composition_fixtures",
    "composition_records","qualify_composition")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent
    out=args.output.resolve()
    if out.parent!=source.parent or out==source:
        raise ValueError("Only the admitted outer-owned sibling output is permitted")
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    science_passed=False;error=None;errors=[];store=None;meter=None
    runtime=None;environment_before=None;policy=None;archive=None;result=None
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
        "numerical_module_import_attempted":False,"numerical_module_import_returned":False,
        "fixture_build_attempted":0,"fixture_build_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol.get("schema")!="hepta.natural400.composition-protocol.v1":
            raise ValueError("Fixed protocol required")
        policy=protocol["resources"]
        lock=json.loads((source/"ENVIRONMENT_LOCK.json").read_bytes())
        runtime=importlib.import_module("natural400_runtime")
        limits=runtime.apply_limits()
        write_json(out/"PREFLIGHT_RETURN_BEFORE_ASSERT.json",runtime.preflight(lock))
        admission={"source_manifest":args.source_manifest,
            "published_commit":args.published_commit,"source_files":sf,
            "limits":limits,"environment_lock":record(source/"ENVIRONMENT_LOCK.json"),
            "entry_monotonic":ENTERED,"work_deadline_monotonic":ENTERED+policy["work_seconds"],
            "runtime_job_id":runtime.bind_job(),"scientific_profile":"synthetic NumPy CPU reference",
            "old_input_paths_accepted":False,"automatic_retry":False}
        write_json(out/"ADMISSION.json",admission)
        if limits["actual_limits"]!=policy["child_limits"]:
            raise ValueError("Actual fixed resource limits differ from published protocol")
        runtime.locked_files(lock)
        if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):
            raise ValueError("NumPy was loaded before frozen admission")
        write_json(out/"NUMPY_IMPORT_INTENT.json",dict(setup))
        setup["numpy_import_attempted"]=True
        np=importlib.import_module("numpy")
        setup["numpy_import_returned"]=True
        write_json(out/"NUMPY_IMPORT_RETURNED.json",{"setup":dict(setup),
            "version":np.__version__,"origin":str(Path(np.__file__).resolve()),
            "loader":type(np.__spec__.loader).__module__+"."+type(np.__spec__.loader).__name__})
        environment_before=runtime.before(lock,np)
        write_json(out/"ENVIRONMENT_BEFORE.json",environment_before)
        setup["numerical_module_import_attempted"]=True
        write_json(out/"NUMERICAL_IMPORT_INTENT.json",dict(setup))
        modules={name:importlib.import_module(name) for name in NUMERICAL_MODULES}
        setup["numerical_module_import_returned"]=True
        actual_modules={name:{"path":str(Path(module.__file__).resolve()),
            **record(module.__file__)} for name,module in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",actual_modules)
        if any(Path(row["path"])!=source/(name+".py") or
               {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"]
               for name,row in actual_modules.items()):
            raise ValueError("Actually imported frozen numerical module differs")
        store=modules["composition_records"].Store(out/"records",ENTERED+policy["work_seconds"])
        meter=modules["composition_records"].Meter(store)
        setup["fixture_build_attempted"]+=1
        store.event("fixture_build_intent",dict(setup))
        fixture=modules["composition_fixtures"].build()
        setup["fixture_build_returned"]+=1
        retained=store.snapshot("fixed_states_and_sentinel",fixture)
        store.event("fixture_build_returned",{"setup":dict(setup),"retained":retained,
            "independent_old_data_reads":0})
        result=modules["qualify_composition"].run(meter,fixture)
        result.update(source_manifest=args.source_manifest,published_commit=args.published_commit,
            environment_lock=record(source/"ENVIRONMENT_LOCK.json"),
            setup_actual=dict(setup),work_wall_seconds=time.monotonic()-ENTERED)
        write_json(out/"RESULT.json",result)
        if result["case_names"]!=protocol["case_names"] or not result["passed"]:
            raise ValueError("Published fixed matrix differs from the returned matrix")
        science_passed=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),
               "traceback":traceback.format_exc(),"setup_actual":dict(setup),
               "actual_counts":None if meter is None else meter.record()}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(errors,"primary_failure_retention",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"primary_failure_stderr",e)
    finally:
        if runtime is not None and environment_before is not None:
            try:
                observed=runtime.after(lock,environment_before)
                write_json(out/"ENVIRONMENT_AFTER.json",observed)
            except BaseException as e:report_error(errors,"environment_after",e)
        try:
            actual_sources=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            write_json(out/"SOURCE_AFTER.json",{"files":actual_sources,"unchanged":True})
        except BaseException as e:report_error(errors,"source_after",e)
        counts=None if meter is None else meter.record()
        if store is not None:
            try:store.finish({"setup":dict(setup),"actual_counts":counts})
            except BaseException as e:report_error(errors,"recorder_finish",e)
        try:write_json(out/"ACTUAL_COUNTS.json",{"setup":dict(setup),"counts":counts,
            "null_means_not_observed":True,"planned_counts_are_not_actual_counts":True})
        except BaseException as e:report_error(errors,"final_count_retention",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if science_passed and error is None and not errors else "FAILED",
            "science_returned_passed":science_passed,"error":error,
            "finalization_errors":list(errors),"actual_counts":counts,"setup_actual":dict(setup),
            "wall_before_archive_seconds":time.monotonic()-ENTERED,
            "self_cpu_user_seconds":usage.ru_utime,"self_cpu_system_seconds":usage.ru_stime,
            "max_rss_kib":usage.ru_maxrss,"automatic_retry":False,
            "actual_outer_exit_and_complete_archive_are_also_required":True}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process_retention",e)
        try:
            archive=preserve(out,out.parent/(out.name+".original.zip"),96<<20)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
        except BaseException as e:
            report_error(errors,"prefix_archive",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(science_passed and error is None and not errors and
                archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"process":process,"archive":archive,
            "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
            "actual_process_exit_is_authoritative":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt_retention",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"schema":"hepta.natural400.composition-first.v1",
            "actual_counts":counts,"archive":archive,"errors":errors,
            "total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":
    sys.exit(main())
