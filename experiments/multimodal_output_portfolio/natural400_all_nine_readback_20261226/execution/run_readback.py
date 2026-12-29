"""One bounded parser qualification and train-only integration child."""
import time
ENTERED=time.monotonic()
import argparse
import importlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_json
from outer_support import record,preserve
from natural400_identity import sources,hex_id
from selector_store import encode
from nine_records import Evidence

def environment(plan):
    job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    if type(job) is not str or re.fullmatch("[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}", job) is None:
        raise ValueError("Normal durable h runtime job identity required")
    executable = Path(sys.executable).resolve(strict=True)
    value = {"python":{"path":str(executable), **record(executable)},
             "version":platform.python_version(), "implementation":platform.python_implementation(),
             "system":platform.system(), "machine":platform.machine(), "byteorder":sys.byteorder}
    if value != plan["environment"]:
        raise ValueError("Fixed actual Python environment differs")
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
            or any(os.environ.get(k) != "1" for k in plan["thread_variables"])
            or os.getpriority(os.PRIO_PROCESS, 0) != 15
            or len(os.sched_getaffinity(0)) != 1):
        raise ValueError("Actual isolated single-CPU/thread/nice profile")
    return {"identity":value, "runtime_job_id":job,
            "affinity":sorted(os.sched_getaffinity(0)), "nice":15,
            "isolated":True, "no_site":True, "dont_write_bytecode":True,
            "thread_values":{k:os.environ[k] for k in plan["thread_variables"]}}

def main():
    parser=argparse.ArgumentParser()
    for name in ("source-manifest","executor-manifest","commit","binding-sha256"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--source-root",type=Path,required=True)
    parser.add_argument("--binding",type=Path,required=True)
    parser.add_argument("--binding-bytes",type=int,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent;source=args.source_root.resolve(strict=True)
    out=args.output.resolve()
    if out.parent!=here.parent or source.parent!=here.parent or out in (source,here):
        raise ValueError("Fresh outer-owned sibling readback output")
    os.umask(0o077);out.mkdir(exist_ok=False)
    passed=False;error=None;errors=[];plan=None;store=None;before=None;archive=None
    attempted={"qualification":0,"integration":0};returned={"qualification":0,"integration":0}
    try:
        hex_id(args.commit,40);hex_id(args.binding_sha256,64)
        ef=sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes())
        if (plan.get("schema")!="all-nine.actual-train-only-readback.execution.v1"
            or plan["source_manifest"]!=args.source_manifest):
            raise ValueError("Frozen complete readback plan")
        available=sorted(os.sched_getaffinity(0))
        if not available:raise ValueError("An allowed CPU")
        os.sched_setaffinity(0,{available[0]})
        limits=plan["resources"]["child_limits"]
        for name,value in limits.items():resource.setrlimit(getattr(resource,name),tuple(value))
        actual={name:list(resource.getrlimit(getattr(resource,name))) for name in limits}
        write_json(out/"LIMITS_RETURN_BEFORE_ASSERT.json",{"requested":limits,"actual":actual,
            "affinity_before":available,"affinity_after":sorted(os.sched_getaffinity(0))})
        if actual!=limits:raise ValueError("Actual child limits differ")
        before=environment(plan);write_json(out/"ENVIRONMENT_BEFORE.json",before)
        binding_record={"bytes":args.binding_bytes,"sha256":args.binding_sha256}
        write_json(out/"ADMISSION.json",{"source_manifest":args.source_manifest,
            "executor_manifest":args.executor_manifest,"published_commit":args.commit,
            "source_files":sf,"executor_files":ef,"environment":before,"limits":actual,
            "role":"four_parser_groups_then_original_train_only_all_nine",
            "binding_path":str(args.binding),"binding_record":binding_record,
            "entry_monotonic":ENTERED,"deadline":ENTERED+plan["resources"]["work_seconds"],
            "old_model_or_bank_execution":False,"automatic_retry":False})
        sys.path.insert(0,str(source))
        names=("hard_acceptance","all_nine_selector","nine_checkpoint_words","nine_normal_evidence",
               "nine_input_admission","nine_authenticated_selection","read_authenticated_nine","qualify_nine_reader")
        modules={name:importlib.import_module(name) for name in names}
        imported={name:{"path":str(Path(mod.__file__).resolve()),**record(mod.__file__)}
                  for name,mod in modules.items()}
        write_json(out/"IMPORT_RETURN_BEFORE_ASSERT.json",imported)
        if any(Path(row["path"])!=source/(name+".py") or
               {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"] for name,row in imported.items()):
            raise ValueError("Imported read-only source identity")
        if any(name=="numpy" or name.startswith("numpy.") or
               (name.startswith("natural400") and name!="natural400_identity") or
               name.startswith("ntrain") or name=="qvi_batch" for name in sys.modules):
            raise ValueError("No model/NumPy/bank/Recovery import")
        store=Evidence(out/"records",ENTERED+plan["resources"]["work_seconds"])
        handoff=json.loads((source/"ORIGINAL_SUCCESS_HANDOFF.json").read_bytes())
        store.retain("qualification_request",{"case_names":plan["case_names"],"original_inputs":False})
        attempted["qualification"]=1
        pure=modules["qualify_nine_reader"].run(store.retain,handoff)
        returned["qualification"]=1;store.retain("qualification_return_before_assert",pure)
        if (pure.get("passed") is not True or pure.get("actual_counts")!=plan["qualification_counts"]
            or [r["case"] for r in pure["cases"]]!=plan["case_names"]
            or any(r["passed"] is not True for r in pure["cases"])):
            raise AssertionError("Complete fixed four parser/evidence groups")
        store.retain("integration_request",{"binding":str(args.binding),"record":binding_record,
            "no_RESULT_frames_bank_or_eval_reads":True})
        attempted["integration"]=1
        result=modules["read_authenticated_nine"].read_authenticated_nine(
            str(args.binding),binding_record,retain=store.retain)
        returned["integration"]=1;store.retain("integration_return_before_assert",result)
        if (result.get("passed") is not True or result["new_selector_calls"]!=1
            or result["full_checkpoint_word_admissions"]!=6
            or any(result[k]!=0 for k in ("model_or_codec_calls","bank_reads","new_target_reads",
                                         "eval_metrics_or_payload_reads"))
            or result["original_NPZ_modified"] is not False or result["original_RESULT_modified"] is not False):
            raise AssertionError("Complete source-only-to-readback scope")
        readback=store.readback();store.close()
        write_json(out/"READBACK_RETURN_BEFORE_ASSERT.json",readback)
        write_json(out/"RESULT.json",{"schema":"all-nine.actual-train-only-readback.result.v1",
            "passed":True,"source_manifest":args.source_manifest,"executor_manifest":args.executor_manifest,
            "published_commit":args.commit,"qualification":encode(pure),"integration":encode(result),
            "record_counts":store.status(),"new_selector_calls":1,"real_checkpoint_reads":6,
            "new_model_calls":0,"bank_reads":0,"eval_metric_or_payload_reads":0,
            "original_RESULT_or_NPZ_changed":False,"actual_deployment_executed":False,
            "selected_index":result["unchanged_selector_return"]["selected_index"],
            "selected_owner":result["unchanged_selector_return"]["selected_owner"],
            "training_checkpoint_unchanged":True,"wall_before_finalization":time.monotonic()-ENTERED})
        passed=True
    except BaseException as caught:
        passed=False
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "attempted":dict(attempted),"returned":dict(returned)}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(errors,"failure_record",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if before is not None:
            try:
                after=environment(plan);write_json(out/"ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json",after)
                if after!=before:raise ValueError("Readback process environment changed")
            except BaseException as e:report_error(errors,"environment_after",e)
        try:
            sf_after=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            ef_after=sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
            write_json(out/"SOURCE_AFTER.json",{"source":sf_after,"executor":ef_after,"unchanged":True})
        except BaseException as e:report_error(errors,"source_after",e)
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(errors,"store_close",e)
        stats=None
        try:
            stats=None if store is None else store.status()
            write_json(out/"ACTUAL_COUNTS.json",{"attempted":attempted,"returned":returned,
                "records":stats,"planned_counts_are_not_observed":True})
        except BaseException as e:report_error(errors,"actual_counts",e)
        usage=None
        try:
            u=resource.getrusage(resource.RUSAGE_SELF)
            usage={"user_seconds":u.ru_utime,"system_seconds":u.ru_stime,"max_rss_kib":u.ru_maxrss}
        except BaseException as e:report_error(errors,"usage",e)
        process={"status":"PASSED" if passed and error is None and not errors else "FAILED",
            "attempted":attempted,"returned":returned,"record_counts":stats,"error":error,
            "finalization_errors":list(errors),"usage":usage,"automatic_retry":False}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process_record",e)
        try:
            archive=preserve(out,out.parent/(out.name+".original.zip"),64<<20)
            errors.extend(archive["errors"])
        except BaseException as e:
            report_error(errors,"archive",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and error is None and not errors and
                archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"process":process,"archive":archive,
            "finalization_errors":list(errors),"actual_exit_is_authoritative":True,
            "total_wall":time.monotonic()-ENTERED}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors},
                                  sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":
    sys.exit(main())
