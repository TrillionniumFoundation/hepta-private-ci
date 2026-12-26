"""Only existing original-result readback; never execute a numerical model."""
import time
ENTERED=time.monotonic()
import argparse
import importlib
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_json
from outer_support import preserve,record
from natural400_identity import hex_id,sources

MODULES=("n4_fraction","n4_return_pack","n4_return_reader",
         "audit_io","audit_results","audit_frames","audit_fullchain")
FORBIDDEN=("qvi_batch","natural400_core","natural400_adjoint","natural400_input",
           "natural400_heads","natural400_media","natural400_bank")

def limits(policy):
    available=sorted(os.sched_getaffinity(0))
    if not available:raise ValueError("No permitted CPU")
    os.sched_setaffinity(0,{available[0]})
    for name,value in policy["child_limits"].items():
        resource.setrlimit(getattr(resource,name),tuple(value))
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in policy["child_limits"]}
    return {"affinity_before":available,"affinity_after":sorted(os.sched_getaffinity(0)),
            "requested_limits":policy["child_limits"],"actual_limits":actual}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=args.output.resolve()
    if out.parent!=source.parent or out==source:
        raise ValueError("Only an outer-owned sibling output is admitted")
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    passed=False;failure=None;errors=[];result=None;runtime=None;before=None
    policy=None;archive=None
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
           "storage_modules_imported":False,"qualification_attempted":0,"qualification_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol["schema"]!="hepta.natural400.fullchain-readback-protocol.v1":
            raise ValueError("Wrong fixed finalizer protocol")
        policy=protocol["resources"]
        disk=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",{"free":disk.free,"total":disk.total})
        if disk.free<policy["minimum_free_disk_bytes"]:raise ValueError("Fixed free-space reserve")
        lock=json.loads((source/"ENVIRONMENT_LOCK.json").read_bytes())
        runtime=importlib.import_module("natural400_runtime")
        observed_limits=limits(policy)
        write_json(out/"PREFLIGHT_RETURN_BEFORE_ASSERT.json",runtime.preflight(lock))
        admission={"source_manifest":args.source_manifest,"published_commit":args.published_commit,
            "source_files":sf,"limits":observed_limits,"runtime_job_id":runtime.bind_job(),
            "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),
            "work_deadline_monotonic":ENTERED+policy["work_seconds"],"automatic_retry":False}
        write_json(out/"ADMISSION.json",admission)
        if observed_limits["actual_limits"]!=policy["child_limits"] or len(observed_limits["affinity_after"])!=1:
            raise ValueError("Actual limits differ")
        runtime.locked_files(lock)
        if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):
            raise ValueError("NumPy preloaded before admission")
        setup["numpy_import_attempted"]=True
        write_json(out/"NUMPY_IMPORT_INTENT.json",dict(setup))
        np=importlib.import_module("numpy");setup["numpy_import_returned"]=True
        write_json(out/"NUMPY_IMPORT_RETURNED.json",{"setup":dict(setup),"version":np.__version__,
            "origin":str(Path(np.__file__).resolve())})
        before=runtime.before(lock,np);write_json(out/"ENVIRONMENT_BEFORE.json",before)
        modules={name:importlib.import_module(name) for name in MODULES}
        setup["storage_modules_imported"]=True
        actual={name:{"path":str(Path(module.__file__).resolve()),**record(module.__file__)}
                for name,module in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",actual)
        if any(Path(row["path"])!=source/(name+".py") or
                {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"] for name,row in actual.items()):
            raise ValueError("Imported storage module identity differs")
        if any(name in sys.modules for name in FORBIDDEN):raise ValueError("Forbidden model import")
        setup["qualification_attempted"]+=1
        write_json(out/"QUALIFICATION_INTENT.json",dict(setup))
        result=modules["audit_fullchain"].run(source,out,
            ENTERED+policy["work_seconds"])
        setup["qualification_returned"]+=1
        write_json(out/"RETURN_BEFORE_ASSERT.json",result)
        if (result.get("passed") is not True or result.get("original_overall_status")!="FAILED"
                or result.get("original_numerical_subgate_complete") is not True
                or result.get("original_index_seal_failed") is not True
                or result.get("originals_modified") is not False
                or result.get("original_numerical_matrix_replayed") is not False
                or result.get("frames",{}).get("complete_typed_expansions")!=45
                or result.get("numeric_readback",{}).get("fd_comparisons_recomputed_from_saved_scalar_values")!=19
                or any(row.get("passed") is not True for row in result.get("checks",[]))):
            raise ValueError("Independent retained-result readback differs")
        if any(name in sys.modules for name in FORBIDDEN):raise ValueError("Forbidden model import")
        result={**result,"source_manifest":args.source_manifest,"published_commit":args.published_commit,
                "setup_actual":dict(setup),"work_wall_seconds":time.monotonic()-ENTERED}
        write_json(out/"RESULT.json",result);passed=True
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        try:write_json(out/"FAILURE.json",failure)
        except BaseException as e:report_error(errors,"failure_retention",e)
        try:write_all(2,(failure["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if runtime is not None and before is not None:
            try:write_json(out/"ENVIRONMENT_AFTER.json",runtime.after(lock,before))
            except BaseException as e:report_error(errors,"environment_after",e)
        try:write_json(out/"SOURCE_AFTER.json",{
            "files":sources(source,"SOURCE_MANIFEST.json",args.source_manifest),"unchanged":True})
        except BaseException as e:report_error(errors,"source_after",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if passed and failure is None and not errors else "FAILED",
            "qualification_returned_passed":passed,"error":failure,"finalization_errors":list(errors),
            "setup_actual":dict(setup),"actual":None if result is None else result["actual_readback_IO"],
            "wall_before_archive_seconds":time.monotonic()-ENTERED,
            "self_cpu_user_seconds":usage.ru_utime,"self_cpu_system_seconds":usage.ru_stime,
            "max_rss_kib":usage.ru_maxrss,"automatic_retry":False}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process_retention",e)
        try:
            archive=preserve(out,out.parent/(out.name+".original.zip"),256<<20)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
        except BaseException as e:
            report_error(errors,"prefix_archive",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and failure is None and not errors
                and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"process":process,"archive":archive,
            "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
            "actual_process_exit_and_complete_operator_logs_are_required":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt_retention",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors,
            "total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":
    sys.exit(main())
