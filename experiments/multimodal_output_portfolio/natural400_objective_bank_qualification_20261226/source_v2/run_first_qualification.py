"""First objective/terminal/original-bank qualification; all completed prefixes survive."""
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
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import preserve,record
from natural400_identity import hex_id,sources

NUMERICAL_MODULES=("natural400_common","qvi_batch","natural400_input",
    "natural400_readout","natural400_heads","natural400_composed","natural400_media",
    "memory_codec","neural_media_codecs","natural400_kernel","natural400_core",
    "natural400_adjoint","n4_return_pack","n4_retention","n4_return_reader",
    "n4_retention_cases","n4_meter","n4_fixtures","n4_fraction",
    "hcsn_weighted_adapter","ndu_weighted_driver","natural400_terminal",
    "natural400_objective","natural400_bank","nobj_matrix","nobj_support",
    "nobj_continuous","nobj_terminal_checks","nobj_bank_checks","qualify_objective_bank")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--bank-root",required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent
    if not Path(args.bank_root).is_absolute() or ".." in Path(args.bank_root).parts or str(Path(args.bank_root))!=args.bank_root:
        raise ValueError("Canonical original bank root argument required")
    out=args.output.resolve()
    if out.parent!=source.parent or out==source:
        raise ValueError("Only the admitted outer-owned sibling output is permitted")
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    science_passed=False;error=None;errors=[];store=None;meter=None
    runtime=None;environment_before=None;policy=None;archive=None;result=None
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
        "numerical_module_import_attempted":False,"numerical_module_import_returned":False,
        "fixture_build_attempted":0,"fixture_build_returned":0,
        "storage_gate_attempted":0,"storage_gate_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol.get("schema")!="hepta.natural400.objective-terminal-bank-protocol.v1":
            raise ValueError("Fixed protocol required")
        policy=protocol["resources"]
        disk=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",{"free":disk.free,"total":disk.total,
            "minimum_free":policy["minimum_free_disk_bytes"]})
        if disk.free<policy["minimum_free_disk_bytes"]:
            raise ValueError("Frozen complete-original free-space reserve unavailable")
        lock=json.loads((source/"ENVIRONMENT_LOCK.json").read_bytes())
        runtime=importlib.import_module("natural400_runtime")
        limits=runtime.apply_limits()
        write_json(out/"PREFLIGHT_RETURN_BEFORE_ASSERT.json",runtime.preflight(lock))
        admission={"source_manifest":args.source_manifest,
            "published_commit":args.published_commit,"source_files":sf,
            "limits":limits,"environment_lock":record(source/"ENVIRONMENT_LOCK.json"),
            "entry_monotonic":ENTERED,"work_deadline_monotonic":ENTERED+policy["work_seconds"],
            "runtime_job_id":runtime.bind_job(),"scientific_profile":"synthetic objective checks then original16 development dataflow",
            "bank_root":args.bank_root,"bank_manifest_sha256":protocol["bank_manifest_sha256"],
            "bank_contents_not_read_before_C":True,"old_input_paths_accepted":True,"automatic_retry":False}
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
        setup["storage_gate_attempted"]+=1
        write_json(out/"STORAGE_GATE_INTENT.json",{"setup":dict(setup),
            "new_case_groups":len(protocol["storage_case_names"]),
            "fresh_shared_format_qualification":True,"old_numerical_cases_replayed":0})
        storage=modules["n4_retention_cases"].qualify(out/"storage_qualification")
        setup["storage_gate_returned"]+=1
        write_json(out/"STORAGE_GATE_RETURN_BEFORE_ASSERT.json",{"result":storage,"setup":dict(setup)})
        if (storage.get("passed") is not True or storage.get("case_groups")!=len(protocol["storage_case_names"])
                or storage.get("case_names")!=protocol["storage_case_names"]
                or any(row.get("passed") is not True for row in storage.get("cases",[]))):
            raise ValueError("Actual new storage gate differs")
        remaining=ENTERED+policy["work_seconds"]-time.monotonic()
        if remaining<=0:raise TimeoutError("Frozen work budget consumed before objective/dataflow matrix")
        store=modules["n4_retention"].Store(out/"records",seconds=remaining,
                                           raw_cap=policy["recorder_raw_cap_bytes"])
        meter=modules["nobj_support"].Meter(store)
        setup["fixture_build_attempted"]+=1
        fixture=meter.call("fixture_build",modules["n4_fixtures"].build,str(source))
        setup["fixture_build_returned"]+=1
        fixture_capture=meter.completed[meter.serial]["capture"]
        result=modules["qualify_objective_bank"].run(meter,fixture,fixture_capture,args.bank_root)
        result.update(source_manifest=args.source_manifest,published_commit=args.published_commit,
            environment_lock=record(source/"ENVIRONMENT_LOCK.json"),
            setup_actual=dict(setup),work_wall_seconds=time.monotonic()-ENTERED,
            storage_gate=storage)
        write_json(out/"RESULT.json",result)
        if (result["case_names"]!=protocol["case_names"] or result["fixed_case_groups"]!=47
                or not result["passed"]):
            raise ValueError("Published fixed matrix/counts differ from returned records")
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
        if meter is not None:
            try:meter.finish()
            except BaseException as e:report_error(errors,"recorder_finish",e)
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(errors,"recorder_close",e)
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
            archive=preserve(out,out.parent/(out.name+".original.zip"),4<<30)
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
        try:write_all(1,(json.dumps({"passed":passed,"schema":"hepta.natural400.objective-terminal-bank-first.v1",
            "actual_counts":counts,"archive":archive,"errors":errors,
            "total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":
    sys.exit(main())
