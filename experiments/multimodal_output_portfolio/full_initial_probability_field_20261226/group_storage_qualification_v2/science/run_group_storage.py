"""Ten group-commit literal cases under the revised independent harness; complete originals, zero model calls."""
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
from checked_io import write_json,write_all,report_error
from outer_support import preserve,record
from natural400_identity import sources,hex_id

MODULES=("n4_fraction","n4_return_pack","n4_retention","n4_return_reader",
    "n4_meter","case_originals","qualify_group_commit")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--input-binding",type=Path,required=True)
    parser.add_argument("--input-binding-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();source=Path(__file__).resolve().parent;out=args.output.resolve()
    if out.parent!=source.parent or out==source:raise ValueError("Owned sibling science output")
    os.umask(0o077);out.mkdir(parents=False,exist_ok=False)
    errors=[];error=None;passed_kernel=False;store=meter=patch=None;environment=None;env_output=None
    setup={"environment_returned":False,"numerical_imports_returned":False,
           "pure_case_reports_retained":0}
    policy=None;result=None;runtime=None;reports=[];report_index=[];harness_timing={"case_reports":{}}
    try:
        hex_id(args.published_commit,40);hex_id(args.input_binding_sha256,64)
        source_files=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol.get("schema")!="hepta.initial-law.group-storage-protocol.v2":
            raise ValueError("Frozen new numerical profile")
        policy=protocol["resources"]
        resource.setrlimit(resource.RLIMIT_AS,(policy["child_address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(policy["child_cpu_seconds"],policy["child_cpu_seconds"]+1))
        actual_limits={"address_space":list(resource.getrlimit(resource.RLIMIT_AS)),
                       "cpu":list(resource.getrlimit(resource.RLIMIT_CPU))}
        write_json(out/"LIMITS_RETURN_BEFORE_ASSERT.json",actual_limits)
        if (actual_limits["address_space"]!=[policy["child_address_space_bytes"]]*2 or
            actual_limits["cpu"]!=[policy["child_cpu_seconds"],policy["child_cpu_seconds"]+1]):
            raise ValueError("Exact child resource limits")
        disk=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",
                   {"free":disk.free,"minimum_free":policy["minimum_free_disk_bytes"]})
        if disk.free<policy["minimum_free_disk_bytes"]:raise ValueError("Complete-prefix disk reserve")
        runtime=importlib.import_module("ift_runtime")
        raw=runtime.checked({"path":str(args.input_binding),"bytes":args.input_binding.stat().st_size,
                             "sha256":args.input_binding_sha256},65536)
        from checked_io import write_bytes
        write_bytes(out/"INPUT_BINDING.original.json",raw)
        binding=json.loads(raw)
        if (binding.get("schema")!="hepta.initial-law.group-storage-input.v2"
            or binding.get("source_manifest_sha256")!=args.source_manifest
            or binding.get("source_commit")!=args.published_commit
            or binding.get("execution_authorized") is not True):
            raise ValueError("Actual root authorization and new source identity")
        env_binding=json.loads((source/"ENVIRONMENT_INPUT.json").read_bytes())
        if env_binding.get("schema")!="hepta.initial-law.fulltree-environment-input.v1":
            raise ValueError("Independent actual desktop environment profile")
        from fresh_io import Output
        env_output=Output(out/"environment",120,8<<20)
        av,np,environment=runtime.environment(env_binding,
                           (source/"CODEC_INSTALL_PLAN.json").read_bytes(),env_output)
        setup["environment_returned"]=True
        write_json(out/"ENVIRONMENT_RETURN_BEFORE_ASSERT.json",
            {"actual":environment,"numerical_profile_uses_numpy_only":True,
             "av_loaded_for_original_environment_identity_no_codec_calls":True})
        modules={name:importlib.import_module(name) for name in MODULES}
        setup["numerical_imports_returned"]=True
        actual_modules={name:{"path":str(Path(module.__file__).resolve()),
                             **record(module.__file__)} for name,module in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",actual_modules)
        if any(Path(row["path"])!=source/(name+".py") or
               {k:row[k] for k in ("bytes","sha256")}!=source_files[name+".py"]
               for name,row in actual_modules.items()):
            raise ValueError("Frozen actual numerical module origin")
        remaining=ENTERED+policy["work_seconds"]-time.monotonic()
        if remaining<=0:raise TimeoutError("Work budget exhausted before first model")
        def retain_case(name,value,report_io):
            # The qualifier has already written/fsynced/read back this exact full
            # report. Verify that single original; do not write a second copy.
            path=out/"cases"/name/"RETURN_BEFORE_ASSERT.json"
            started=time.monotonic();cpu=time.process_time()
            actual=path.read_bytes();expected=modules["n4_retention"].encoded(value)
            if actual!=expected or record(path)!={k:report_io[k] for k in ("bytes","sha256")}:
                raise ValueError("Single full case report differs")
            harness_timing["case_reports"][name]={"write_sync_readback":report_io,
                "caller_verify":{"wall_seconds":time.monotonic()-started,"cpu_seconds":time.process_time()-cpu}}
            report_index.append({"case":name,"name":"cases/"+name+"/RETURN_BEFORE_ASSERT.json",
                "bytes":report_io["bytes"],"sha256":report_io["sha256"]})
            reports.append(name);setup["pure_case_reports_retained"]+=1
            if time.monotonic()>=ENTERED+policy["work_seconds"]:
                raise TimeoutError("Pure work boundary after completed case retention")
        result=modules["qualify_group_commit"].run(out/"cases",retain_case,deadline=ENTERED+policy["work_seconds"])
        write_json(out/"KERNEL_RESULT.original.json",result)
        result={**result,"source_manifest_sha256":args.source_manifest,"published_commit":args.published_commit,
            "input_binding":record(out/"INPUT_BINDING.original.json"),
            "setup_actual":dict(setup),"work_wall_seconds":time.monotonic()-ENTERED,
            "environment_input":record(source/"ENVIRONMENT_INPUT.json"),
            "no_dense_or_encoder_model_execution":True}
        write_json(out/"RESULT.json",result)
        if (result.get("passed") is not True or [r["case"] for r in result["cases"]]!=protocol["cases"]
            or reports!=protocol["cases"] or setup["pure_case_reports_retained"]!=10
            or result.get("new_model_calls")!=0 or result.get("old_pure8_replayed") is not False
            or result.get("original_partial_cases_reexecuted")!=6
            or result.get("new_case_executions")!=10 or result.get("two_producer_case_executions")!=16):
            raise ValueError("Complete fixed ten pure reports")
        passed_kernel=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "setup_actual":dict(setup),"actual_counts":None if meter is None else meter.record()}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(errors,"failure_retention",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if environment is not None:
            try:
                after=runtime.verify_native(environment["codec_environment"],env_output,"AFTER")
                write_json(out/"ENVIRONMENT_AFTER.json",after)
            except BaseException as e:report_error(errors,"environment_after",e)
        if env_output is not None:
            try:env_output.finish("PASSED" if environment is not None and not any(x["stage"]=="environment_after" for x in errors) else "FAILED",None if environment is not None else error)
            except BaseException as e:report_error(errors,"environment_close",e)
        try:
            sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            write_json(out/"SOURCE_AFTER.json",{"files":sf,"unchanged":True})
        except BaseException as e:report_error(errors,"source_after",e)
        counts=None if result is None else {"retention":result["actual_count_totals"],"literal_calls":result["actual_literal_call_totals"]}
        if meter is not None:
            try:meter.finish()
            except BaseException as e:report_error(errors,"meter_finish",e)
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(errors,"store_close",e)
        try:write_json(out/"ACTUAL_COUNTS.json",{"setup":dict(setup),"counts":counts,
            "null_means_not_observed":True,"planned_counts_are_not_actual_counts":True})
        except BaseException as e:report_error(errors,"counts",e)
        try:write_json(out/"CASE_REPORT_INDEX.json",{"schema":"hepta.single-case-report-index.v2","reports":report_index})
        except BaseException as e:report_error(errors,"case_report_index",e)
        try:write_json(out/"HARNESS_TIMING.json",harness_timing)
        except BaseException as e:report_error(errors,"harness_timing",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if passed_kernel and error is None and not errors else "FAILED",
            "science_returned_passed":passed_kernel,"error":error,"finalization_errors":list(errors),
            "actual_counts":counts,"setup":dict(setup),"wall_before_archive":time.monotonic()-ENTERED,
            "self_user_cpu":usage.ru_utime,"self_system_cpu":usage.ru_stime,"max_rss_kib":usage.ru_maxrss,
            "outer_normal_exit0_and_complete_archive_separately_required":True,"automatic_retry":False}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process",e)
        try:archive=preserve(out,out.parent/(out.name+".original.zip"),128<<20)
        except BaseException as e:
            report_error(errors,"archive",e);archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=passed_kernel and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt={"passed":passed,"process":process,"archive":archive,"finalization_errors":list(errors),
                 "total_wall_seconds":time.monotonic()-ENTERED,"actual_process_exit_is_authoritative":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"schema":"hepta.initial-law.group-storage-first.v2",
            "archive":archive,"error":error,"finalization_errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":sys.exit(main())
