"""Unique bounded pure qualification child; no bank or model imports."""
import time
ENTERED = time.monotonic()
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
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from checked_io import report_error, write_all, write_json
from outer_support import record, preserve
from natural400_identity import sources, hex_id
from selector_store import Store, encode

LABELS = {"QUALIFICATION_REQUEST":1, "REQUEST":8, "RETURN_BEFORE_ASSERT":5,
          "EXCEPTION_BEFORE_ASSERT":3, "CASE_COMPLETE":8,
          "MATRIX_RETURN_BEFORE_ASSERT":1, "QUALIFICATION_RETURN_BEFORE_ASSERT":1}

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
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--executor-manifest", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    source = args.source_root.resolve(strict=True)
    out = args.output.resolve()
    if out.parent != here.parent or source.parent != here.parent or out in (source, here):
        raise ValueError("Fresh outer-owned sibling output only")
    os.umask(0o077)
    out.mkdir(exist_ok=False)
    passed = False
    error = None
    errors = []
    plan = None
    store = None
    before = None
    archive = None
    attempted = returned = 0
    try:
        hex_id(args.commit,40)
        ef = sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        sf = sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        plan = json.loads((here/"PLAN_FIXED.json").read_bytes())
        if plan["schema"] != "all-nine.pure-qualification.execution.v1" or plan["source_manifest"] != args.source_manifest:
            raise ValueError("Frozen pure plan identity")
        wanted = plan["resources"]["child_limits"]
        available = sorted(os.sched_getaffinity(0))
        if not available:
            raise ValueError("An allowed CPU required")
        os.sched_setaffinity(0,{available[0]})
        for name,value in wanted.items():
            resource.setrlimit(getattr(resource,name),tuple(value))
        actual = {name:list(resource.getrlimit(getattr(resource,name))) for name in wanted}
        write_json(out/"LIMITS_RETURN_BEFORE_ASSERT.json",
                   {"requested":wanted,"actual":actual,"affinity_before":available,
                    "affinity_after":sorted(os.sched_getaffinity(0))})
        if actual != wanted:
            raise ValueError("Actual child limits differ")
        before = environment(plan)
        write_json(out/"ENVIRONMENT_BEFORE.json",before)
        write_json(out/"ADMISSION.json",{"source_manifest":args.source_manifest,
            "executor_manifest":args.executor_manifest,"published_commit":args.commit,
            "source_files":sf,"executor_files":ef,"environment":before,
            "limits":actual,"role":"eight_pure_selector_fixtures",
            "entry_monotonic":ENTERED,"deadline":ENTERED+plan["resources"]["work_seconds"],
            "bank_or_model_input_paths":False,"automatic_retry":False})
        sys.path.insert(0,str(source))
        names = ("hard_acceptance","all_nine_selector","qualify_all_nine_selector")
        modules = {name:importlib.import_module(name) for name in names}
        imported = {name:{"path":str(Path(mod.__file__).resolve()),**record(mod.__file__)}
                    for name,mod in modules.items()}
        write_json(out/"IMPORT_RETURN_BEFORE_ASSERT.json",imported)
        if any(Path(row["path"]) != source/(name+".py") or
               {k:row[k] for k in ("bytes","sha256")} != sf[name+".py"]
               for name,row in imported.items()):
            raise ValueError("Imported pure source identity")
        if any(name=="numpy" or name.startswith("natural400") or name=="reference_ntrain_menu"
               for name in sys.modules if name not in ("natural400_identity",)):
            raise ValueError("No NumPy/model/bank/reference execution")
        store = Store(out/"records",ENTERED+plan["resources"]["work_seconds"])
        store.retain("QUALIFICATION_REQUEST",{"cases":8,"source_manifest":args.source_manifest,
                     "function":"qualify_all_nine_selector.qualify","data":"synthetic only"})
        attempted = 1
        result = modules["qualify_all_nine_selector"].qualify(store.retain,store.gate)
        returned = 1
        store.retain("QUALIFICATION_RETURN_BEFORE_ASSERT",result)
        readback = store.readback()
        counts = store.status()
        write_json(out/"READBACK_RETURN_BEFORE_ASSERT.json",readback)
        write_json(out/"COUNTS_RETURN_BEFORE_ASSERT.json",counts)
        if (result["counts"] != {"requested":8,"returned":5,"expected_refusals":3}
                or len(result["cases"]) != 8 or result["case_count"] != 8
                or any(result[k] != 0 for k in ("model_calls","bank_reads","new_metric_evaluations"))
                or counts["attempted"] != 27 or counts["completed"] != 27
                or counts["labels"] != LABELS or counts["pending"] is not None
                or readback["count"] != 27):
            raise AssertionError("Complete fixed pure matrix and return retention")
        store.close()
        write_json(out/"RESULT.json",{"schema":"all-nine.pure-qualification.result.v1",
            "passed":True,"source_manifest":args.source_manifest,
            "executor_manifest":args.executor_manifest,"published_commit":args.commit,
            "qualification":encode(result),"record_counts":store.status(),
            "readback":readback,"source_imports":names,
            "model_calls":0,"bank_reads":0,"joint_result_or_eval_reads":0,
            "wall_before_finalization":time.monotonic()-ENTERED})
        passed = True

    except BaseException as caught:
        passed = False
        error = {"type":type(caught).__name__,"message":str(caught),
                 "traceback":traceback.format_exc(),
                 "qualification_attempted":attempted,"qualification_returned":returned}
        try: write_json(out/"FAILURE.json",error)
        except BaseException as e: report_error(errors,"failure_record",e)
        try: write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"failure_stderr",e)
    finally:
        if before is not None:
            try:
                after = environment(plan)
                write_json(out/"ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json",after)
                if after != before:
                    raise ValueError("Pure process environment changed")
            except BaseException as e: report_error(errors,"environment_after",e)
        try:
            sf_after = sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            ef_after = sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
            write_json(out/"SOURCE_AFTER.json",{"source":sf_after,"executor":ef_after,"unchanged":True})
        except BaseException as e: report_error(errors,"source_after",e)
        if store is not None:
            try: store.close()
            except BaseException as e: report_error(errors,"store_close",e)
        stats = None
        try:
            stats = None if store is None else store.status()
            write_json(out/"ACTUAL_COUNTS.json",{"qualification_attempted":attempted,
                       "qualification_returned":returned,"records":stats,
                       "planned_counts_are_not_observed":True})
        except BaseException as e: report_error(errors,"actual_count_record",e)
        usage = None
        try:
            used = resource.getrusage(resource.RUSAGE_SELF)
            usage = {"user_seconds":used.ru_utime,"system_seconds":used.ru_stime,
                     "max_rss_kib":used.ru_maxrss}
        except BaseException as e: report_error(errors,"usage",e)
        process = {"status":"PASSED" if passed and error is None and not errors else "FAILED",
                   "qualification_returned":returned,"qualification_attempted":attempted,
                   "record_counts":stats,"error":error,"finalization_errors":list(errors),
                   "usage":usage,"wall_before_archive":time.monotonic()-ENTERED,
                   "automatic_retry":False}
        try: write_json(out/"PROCESS.json",process)
        except BaseException as e: report_error(errors,"process_record",e)
        try:
            archive = preserve(out,out.parent/(out.name+".original.zip"),8<<20)
            errors.extend(archive["errors"])
        except BaseException as e:
            report_error(errors,"archive",e)
            archive = {"preservation_passed":False,"within_fixed_cap":False}
        passed = (passed and error is None and not errors and
                  archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt = {"passed":passed,"process":process,"archive":archive,
                   "finalization_errors":list(errors),"total_wall":time.monotonic()-ENTERED,
                   "actual_exit_is_authoritative":True}
        try: write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"receipt",e);passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors},
                                    sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__ == "__main__":
    sys.exit(main())
