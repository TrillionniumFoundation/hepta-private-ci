"""One published expanded-initial-law linear qualification; complete prefix on failure."""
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

MODULES=("natural400_common","qvi_batch","natural400_input","natural400_readout",
    "natural400_heads","natural400_composed","natural400_media","memory_codec",
    "neural_media_codecs","natural400_kernel","natural400_core","initial_field",
    "initial_field_core","initial_field_adjoint","n4_fraction","n4_return_pack",
    "n4_retention","n4_return_reader","n4_meter","ift_parameters","ift_inputs",
    "ift_patch","ift_critic","qualify_input_owner_types","qualify_initial_fulltree")

def admit_storage_prior(binding,protocol,source_files,out,runtime):
    """Read the exact successful pure-eight originals; no fixture is replayed."""
    from checked_io import write_bytes
    expected=protocol["storage_qualification"]
    if binding.get("storage_qualification")!=expected["binding"]:
        raise ValueError("Explicit root binding to the actual storage qualification")
    retained=out/"storage_prior";retained.mkdir()
    raw=runtime.checked(expected["binding"],65536)
    write_bytes(retained/"BINDING.original.json",raw)
    prior=json.loads(raw)
    status=runtime.terminal(prior["normal_status_original"])
    if (prior.get("schema")!="hepta.initial-law.storage-pure-prior.v1"
        or prior.get("source_manifest_sha256")!=expected["source_manifest_sha256"]
        or prior.get("executor_manifest_sha256")!=expected["executor_manifest_sha256"]
        or prior.get("source_commit")!=expected["source_commit"]
        or prior.get("normal_job_id")!=expected["normal_job_id"]
        or status.get("job_id")!=expected["normal_job_id"]
        or status.get("terminal_publication_confirmed") is not True
        or status.get("log_synced")!={"stdout":True,"stderr":True}
        or status.get("log_errors")!={"stdout":None,"stderr":None}):
        raise ValueError("Actual separate successful pure-eight normal/source identity")
    originals={}
    for name,desc in expected["originals"].items():
        raw=runtime.checked(desc,1<<20)
        write_bytes(retained/(name+".original.json"),raw)
        originals[name]=json.loads(raw)
    result=originals["RESULT"];process=originals["PROCESS"]
    readback=originals["READBACK"];after=originals["SOURCE_AFTER"]
    if (result.get("passed") is not True
        or result.get("source_manifest_sha256")!=expected["source_manifest_sha256"]
        or result.get("published_commit")!=expected["source_commit"]
        or result.get("new_model_calls")!=0 or result.get("old_qualification_replays")!=0
        or [r.get("case") for r in result.get("cases",[])]!=expected["cases"]
        or any(r.get("candidate_pass") is not True or r.get("unexpected_error") is not None
               for r in result["cases"])
        or process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("error") is not None or process.get("finalization_errors")!=[]
        or process.get("setup",{}).get("pure_case_reports_retained")!=8
        or readback.get("passed") is not True or readback.get("case_reports_verified")!=8
        or readback.get("expected_sync_failures")!=3 or readback.get("new_model_calls")!=0
        or readback.get("source_manifest_sha256")!=expected["source_manifest_sha256"]
        or readback.get("published_commit")!=expected["source_commit"]
        or after.get("unchanged") is not True):
        raise ValueError("Exact retained eight-case success")
    for name in ("RESULT","PROCESS"):
        if readback[name]!={k:expected["originals"][name][k] for k in ("bytes","sha256")}:
            raise ValueError("Actual saved validator names these exact originals")
    for name in expected["shared_members"]:
        if source_files[name]!=after["files"][name]:
            raise ValueError("Current recording/environment module was not qualified: "+name)
    archives={}
    for role,desc in expected["archives"].items():
        path=Path(desc["path"])
        if not path.is_absolute() or path.resolve()!=path or any(p.is_symlink() for p in (path,*path.parents)):
            raise ValueError("Original pure archive path")
        raw=runtime.checked(desc,64<<20)
        actual={"bytes":len(raw),"sha256":desc["sha256"]}
        write_json(retained/(role+"_ARCHIVE_SHA_RETURN.json"),actual)
        receipt=originals[role+"_RECEIPT"]
        archive=receipt.get("archive",{})
        if (actual!={k:desc[k] for k in ("bytes","sha256")}
            or receipt.get("passed") is not True or receipt.get("finalization_errors")!=[]
            or archive.get("archive_record")!=actual
            or archive.get("preservation_passed") is not True
            or archive.get("within_fixed_cap") is not True
            or archive.get("full_member_sha_and_eof_crc_checked") is not True):
            raise ValueError("Original whole archive/complete successful receipt")
        archives[role]=actual
    answer={"passed":True,"binding":expected["binding"],
        "source_manifest_sha256":expected["source_manifest_sha256"],
        "executor_manifest_sha256":expected["executor_manifest_sha256"],
        "source_commit":expected["source_commit"],"normal_job_id":status["job_id"],
        "case_reports_verified":8,"expected_sync_failures":3,"whole_archives":archives,
        "shared_current_members":expected["shared_members"],
        "original_member_SHA_CRC_EOF_inherited_from_bound_receipts":True,
        "new_ZIP_member_traversal":False,"new_pure_case_calls":0,"new_model_calls":0}
    write_json(out/"STORAGE_QUALIFICATION_RETURN_BEFORE_ASSERT.json",answer)
    return answer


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
           "fixture_load_attempted":0,"fixture_load_returned":0,
           "storage_prior_attempted":0,"storage_prior_returned":0}
    policy=None;result=None;runtime=None;prior_report=None
    try:
        hex_id(args.published_commit,40);hex_id(args.input_binding_sha256,64)
        source_files=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol.get("schema")!="hepta.initial-law.fulltree-linear-protocol.v3":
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
        if (binding.get("schema")!="hepta.initial-law.fulltree-input.v3"
            or binding.get("source_manifest_sha256")!=args.source_manifest
            or binding.get("source_commit")!=args.published_commit
            or binding.get("execution_authorized") is not True):
            raise ValueError("Actual root authorization and new source identity")
        setup["storage_prior_attempted"]+=1
        prior_report=admit_storage_prior(binding,protocol,source_files,out,runtime)
        setup["storage_prior_returned"]+=1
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
        store=modules["n4_retention"].Store(out/"records",seconds=remaining,
                                            raw_cap=policy["recorder_raw_cap_bytes"])
        meter=modules["n4_meter"].Meter(store)
        with modules["ift_patch"].Patch(meter) as patch:
            meter.phase="setup";meter.case="fixed_original_projection"
            setup["fixture_load_attempted"]+=1
            fixture=meter.call("fixture_load",lambda inputs:modules["ift_inputs"].load(
                inputs,lambda name,value:meter.snapshot(name,value)),binding["inputs"])
            setup["fixture_load_returned"]+=1
            fixture_capture=modules["ift_patch"].capture_for(meter,"fixture_load","fixed_original_projection")
            result=modules["qualify_initial_fulltree"].run(meter,fixture,fixture_capture,
                                                          args.source_manifest,patch)
        write_json(out/"KERNEL_RESULT.original.json",result)
        result={**result,"published_commit":args.published_commit,
            "input_binding":record(out/"INPUT_BINDING.original.json"),
            "setup_actual":dict(setup),"work_wall_seconds":time.monotonic()-ENTERED,
            "environment_input":record(source/"ENVIRONMENT_INPUT.json"),
            "no_old_scientific_qualification_replay":True,"storage_qualification":prior_report}
        write_json(out/"RESULT.json",result)
        if (not result["passed"] or result["actual_call_totals"]!=protocol["expected_actual_call_totals"]
            or result["dynamic_complete_trees"]!=9 or result["static_complete_trees"]!=1
            or result["finite_difference_comparisons"]!=4 or result["complete_tree_VJPs"]!=2
            or len(result["readbacks"])!=16):
            raise ValueError("Exact frozen returned matrix/counts")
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
        counts=None if meter is None else meter.record()
        if meter is not None:
            try:meter.finish()
            except BaseException as e:report_error(errors,"meter_finish",e)
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(errors,"store_close",e)
            try:
                write_json(out/"STORAGE_TIMING.original.json",store.timing_report())
                actual_storage={"captures":store.captures_retained,"events":store.sequence,
                    "frames":store.writer.frames_acknowledged,"call_serial":meter.serial}
                expected_storage=protocol["recording_success_counts"]
                write_json(out/"STORAGE_COUNTS_RETURN_BEFORE_ASSERT.json",
                    {"actual":actual_storage,"expected_on_success":expected_storage,
                     "numerical_kernel_returned_passed":passed_kernel})
                if passed_kernel and error is None and actual_storage!=expected_storage:
                    raise ValueError("Exact complete fixed storage counts")
            except BaseException as e:report_error(errors,"storage_timing_retention",e)
        try:write_json(out/"ACTUAL_COUNTS.json",{"setup":dict(setup),"counts":counts,
            "null_means_not_observed":True,"planned_counts_are_not_actual_counts":True})
        except BaseException as e:report_error(errors,"counts",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if passed_kernel and error is None and not errors else "FAILED",
            "science_returned_passed":passed_kernel,"error":error,"finalization_errors":list(errors),
            "actual_counts":counts,"setup":dict(setup),"wall_before_archive":time.monotonic()-ENTERED,
            "self_user_cpu":usage.ru_utime,"self_system_cpu":usage.ru_stime,"max_rss_kib":usage.ru_maxrss,
            "outer_normal_exit0_and_complete_archive_separately_required":True,"automatic_retry":False}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process",e)
        try:archive=preserve(out,out.parent/(out.name+".original.zip"),1536<<20)
        except BaseException as e:
            report_error(errors,"archive",e);archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=passed_kernel and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt={"passed":passed,"process":process,"archive":archive,"finalization_errors":list(errors),
                 "total_wall_seconds":time.monotonic()-ENTERED,"actual_process_exit_is_authoritative":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"schema":"hepta.initial-law.fulltree-first.v3",
            "archive":archive,"error":error,"finalization_errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":sys.exit(main())
