"""One fixed pure8 run, exact typed originals, no head/physical/native/target calls."""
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
from checked_io import write_bytes,write_json,write_all,report_error
from outer_support import preserve,record
from natural400_identity import sources,hex_id

MODULES=("natural400_common","natural400_readout","learned_mass_readout",
    "readout_fraction_reference","readout_pure_cases","n4_fraction",
    "n4_return_pack","n4_retention","n4_return_reader","arp_typed","arp_execution")
FORBIDDEN=("torch","transformers","natural400_heads","natural400_core","qvi_batch",
           "native_walsh_readout_entry","natural400_walsh_readout_core")

def main():
    p=argparse.ArgumentParser()
    for key in ("source-manifest","published-commit","input-binding-sha256"):
        p.add_argument("--"+key,required=True)
    for key in ("input-binding","output"):p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args();source=Path(__file__).resolve().parent;out=args.output.resolve()
    if out.parent!=source.parent or out==source:raise ValueError("Owned sibling output")
    os.umask(0o077);out.mkdir(parents=False,exist_ok=False)
    errors=[];error=None;runtime=None;environment=None;env_output=None;execution=None
    result=None;kernel=None;readback=None;verified=False;policy=None;storage_prior=None
    setup={"environment_returned":False,"prior_storage_admitted":False,
           "numerical_imports_returned":False,"qualifier_returned":False,"typed_readback_returned":False}
    try:
        hex_id(args.published_commit,40);hex_id(args.input_binding_sha256,64)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol.get("schema")!="natural400.readout-pure-protocol.v1":raise ValueError("Exact pure8 profile")
        policy=protocol["resources"]
        resource.setrlimit(resource.RLIMIT_AS,(policy["child_address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(policy["child_cpu_seconds"],policy["child_cpu_seconds"]+1))
        limits={"address_space":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU))}
        write_json(out/"LIMITS_RETURN_BEFORE_ASSERT.json",limits)
        if (limits["address_space"]!=[policy["child_address_space_bytes"]]*2
            or limits["cpu"]!=[policy["child_cpu_seconds"],policy["child_cpu_seconds"]+1]):
            raise ValueError("Fixed independent process limits")
        disk=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",{"free":disk.free,"minimum_free":policy["minimum_free_disk_bytes"]})
        if disk.free<policy["minimum_free_disk_bytes"]:raise ValueError("Complete-prefix disk reserve")
        runtime=importlib.import_module("ift_runtime")
        raw=runtime.checked({"path":str(args.input_binding),"bytes":args.input_binding.stat().st_size,
                             "sha256":args.input_binding_sha256},65536)
        write_bytes(out/"INPUT_BINDING.original.json",raw);binding=json.loads(raw)
        if (binding.get("schema")!="natural400.readout-pure-input.v1"
            or binding.get("source_manifest_sha256")!=args.source_manifest
            or binding.get("source_commit")!=args.published_commit
            or binding.get("execution_authorized") is not True):
            raise ValueError("Actual root authorization and source identity")
        from ift_group_prior import admit
        storage_prior=admit(binding,protocol,sf,out,runtime)
        setup["prior_storage_admitted"]=True
        from fresh_io import Output
        env_output=Output(out/"environment",120,8<<20)
        _,_,environment=runtime.environment(json.loads((source/"ENVIRONMENT_INPUT.json").read_bytes()),
                               (source/"CODEC_INSTALL_PLAN.json").read_bytes(),env_output)
        setup["environment_returned"]=True
        write_json(out/"ENVIRONMENT_RETURN_BEFORE_ASSERT.json",{
            "actual":environment,"av_loaded_for_original_identity_only":True,"codec_calls":0})
        modules={name:importlib.import_module(name) for name in MODULES}
        origins={name:{"path":str(Path(module.__file__).resolve()),**record(module.__file__)} for name,module in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",origins)
        if any(Path(row["path"])!=source/(name+".py") or
            {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"] for name,row in origins.items()):
            raise ValueError("Exact frozen numerical module origin")
        if any(name in sys.modules for name in FORBIDDEN):raise ValueError("No head/physical/foundation/native imports")
        setup["numerical_imports_returned"]=True
        typed=modules["arp_typed"];driver=modules["arp_execution"];cases=modules["readout_pure_cases"]
        if (list(driver.NAMES)!=protocol["capture_names"] or list(cases.CASE_NAMES)!=protocol["cases"]
            or driver.EXPECTED_COUNTS!=protocol["expected_calls"]
            or {k:list(v) for k,v in typed.CLASS_FIELDS.items()}!=protocol["typed_registry"]
            or typed.INTEGER_BITS!=4096 or cases.ATOL!=2.0**-38 or cases.RTOL!=2.0**-38):
            raise ValueError("Unchanged eight cases, thresholds and complete typed registry")
        execution=driver.Execution(out/"records",ENTERED+policy["work_seconds"],policy["recorder_raw_cap_bytes"])
        kernel=execution.run();setup["qualifier_returned"]=True
        write_json(out/"KERNEL_RESULT.original.json",typed.json_projection(kernel))
        execution.close()
        readback=execution.verify_all_returns();setup["typed_readback_returned"]=True
        write_json(out/"TYPED_READBACK_RETURN_BEFORE_ASSERT.json",readback)
        counts=execution.counts()
        if (kernel.get("passed") is not True or kernel.get("counts")!=protocol["expected_calls"]
            or counts["request_callbacks_observed"]!=20 or counts["normal_return_callbacks_observed"]!=16
            or counts["exception_callbacks_observed"]!=4 or counts["confirmed_call_outcomes"]!=20
            or counts["request_callback_refused_before_call"] or counts["request_returned_but_computation_outcome_unknown"]
            or counts["pending_callback"] is not None or counts["capture_callbacks_entered"]!=49
            or counts["capture_callbacks_returned"]!=49 or counts["captures_recorded"]!=49
            or counts["captures_durable"]!=49 or counts["events_recorded"]!=0 or counts["events_durable"]!=0
            or counts["case_or_final_flushes_returned"]!=9 or counts["typed_readbacks_returned"]!=49):
            raise ValueError("Complete actual/recorded/durable pure8 counters")
        statistics=[r["actual_fingerprint"]["statistics"] for r in readback["records"]]
        coverage={name:sum(row["class_snapshots"][name] for row in statistics) for name in typed.CLASS_FIELDS}
        if (any(n<=0 for n in coverage.values()) or sum(r["fractions"] for r in statistics)<=0
            or max(r["maximum_integer_bits"] for r in statistics)!=1075):
            raise ValueError("Actual four-class, Fraction and 1075-bit integer coverage")
        if time.monotonic()>=ENTERED+policy["work_seconds"]:raise TimeoutError("Complete returns saved but pure work deadline exceeded")
        result={"schema":"natural400.readout-pure-qualification.v1","passed":True,
            "source_manifest_sha256":args.source_manifest,"published_commit":args.published_commit,
            "input_binding":record(out/"INPUT_BINDING.original.json"),"candidate_result":typed.json_projection(kernel),
            "actual_counts":counts,"typed_registry":protocol["typed_registry"],"class_snapshot_counts":coverage,
            "all_49_typed_originals_verified":True,"readback_file":record(out/"TYPED_READBACK_RETURN_BEFORE_ASSERT.json"),
            "work_wall_seconds":time.monotonic()-ENTERED,"recording_profile":"pure_research_group_commit_v4",
            "old_per_call_durable_semantics_inherited":False,"prior_storage":storage_prior,
            "new_storage_qualification_calls":0,"full_tree_calls":0,"native_C0_calls":0,
            "head_calls":0,"foundation_calls":0,"bank_or_target_reads":0,"training_updates":0,
            "numerical_scope":"Only the unchanged fixed local readout cases; no NDU, tariff, head or global VJP claim."}
        write_json(out/"RESULT.json",result);verified=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "setup_actual":dict(setup),"qualifier_returned":kernel is not None}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(errors,"failure_retention",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        counts=None
        if execution is not None:
            if not execution.store.close_attempted:
                try:execution.close()
                except BaseException as e:report_error(errors,"store_close",e)
            for filename,value in (("ORIGINAL_FINGERPRINT_INDEX.json",execution.expected),
                    ("CASE_REPORTS_RETURNED.json",execution.reports),
                    ("TYPED_READBACK_PREFIX.json",execution.readback_rows),
                    ("CLOSE_RETURN.original.json",execution.store.close_report)):
                try:write_json(out/filename,value)
                except BaseException as e:report_error(errors,filename,e)
            try:
                counts=execution.counts()
                write_json(out/"RETENTION_TIMING.json",execution.store.timing_report())
            except BaseException as e:report_error(errors,"actual_count_or_timing",e)
        if environment is not None:
            try:
                after=runtime.verify_native(environment["codec_environment"],env_output,"AFTER")
                write_json(out/"ENVIRONMENT_AFTER.json",after)
            except BaseException as e:report_error(errors,"environment_after",e)
        if env_output is not None:
            try:env_output.finish("PASSED" if environment is not None and not any(x["stage"]=="environment_after" for x in errors) else "FAILED",
                                  None if environment is not None else error)
            except BaseException as e:report_error(errors,"environment_close",e)
        try:
            sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            write_json(out/"SOURCE_AFTER.json",{"files":sf,"unchanged":True})
        except BaseException as e:report_error(errors,"source_after",e)
        try:
            imports={name:name in sys.modules for name in FORBIDDEN}
            write_json(out/"FORBIDDEN_IMPORTS_AFTER.json",imports)
            if any(imports.values()):raise ValueError("Unexpected model/head/physical/native module loaded")
        except BaseException as e:report_error(errors,"scope_after",e)
        try:write_json(out/"ACTUAL_COUNTS.json",{"setup":setup,"counts":counts,
            "planned_counts_are_not_actual_counts":True,"null_or_unknown_is_not_zero":True})
        except BaseException as e:report_error(errors,"counts",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if verified and error is None and not errors else "FAILED",
            "science_returned_passed":kernel is not None and kernel.get("passed") is True,
            "complete_qualification_verified":verified,"error":error,"finalization_errors":list(errors),
            "actual_counts":counts,"setup":setup,"wall_before_archive":time.monotonic()-ENTERED,
            "self_user_cpu":usage.ru_utime,"self_system_cpu":usage.ru_stime,"max_rss_kib":usage.ru_maxrss,
            "outer_normal_exit0_and_complete_archive_separately_required":True,"automatic_retry":False}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process",e)
        try:archive=preserve(out,out.parent/(out.name+".original.zip"),128<<20)
        except BaseException as e:
            report_error(errors,"archive",e);archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=verified and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt={"passed":passed,"process":process,"archive":archive,"finalization_errors":list(errors),
                 "total_wall_seconds":time.monotonic()-ENTERED,"actual_process_exit_is_authoritative":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"schema":"natural400.readout-pure-first.v1",
            "archive":archive,"error":error,"finalization_errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":sys.exit(main())
