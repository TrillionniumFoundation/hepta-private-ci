"""Unique fixed text pure7 child, complete callback originals, no bank/model."""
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

def observed(state):
    return {"retainer":state.get("retainer"),
            "qualification_returned":state.get("qualification_returned",False),
            "complete_actual_counts":state.get("actual_counts"),
            "unobserved_function_work_is_not_inferred":True}

def limits(policy):
    available=sorted(os.sched_getaffinity(0))
    if not available: raise ValueError("One admitted CPU required")
    os.sched_setaffinity(0,{available[0]})
    for name,value in policy["child_limits"].items():
        resource.setrlimit(getattr(resource,name),tuple(value))
    return {"affinity_before":available,"affinity_after":sorted(os.sched_getaffinity(0)),
        "requested_limits":policy["child_limits"],
        "actual_limits":{k:list(resource.getrlimit(getattr(resource,k))) for k in policy["child_limits"]}}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=args.output.resolve()
    if out.parent!=source.parent or out==source:
        raise ValueError("Fresh outer-owned sibling output required")
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    store=runtime=before=lock=policy=retainer=None
    success=False;error=None;errors=[];state={};kept=[]
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
           "source_import_attempted":False,"source_import_returned":False,
           "qualification_attempted":0,"qualification_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"QUALIFICATION_PROTOCOL.json").read_bytes())
        if protocol["schema"]!="natural400.fixed-text.actual-protocol.v1":
            raise ValueError("Fixed text qualification protocol")
        policy=protocol["resources"]
        disk=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",
                   {"free":disk.free,"total":disk.total,"minimum":policy["min_new_free_disk"]})
        if disk.free<policy["min_new_free_disk"]:
            raise ValueError("Complete-prefix reserve unavailable")
        lock=json.loads((source/"ENVIRONMENT_LOCK.json").read_bytes())
        runtime=importlib.import_module("natural400_runtime")
        actual_limits=limits(policy)
        write_json(out/"PREFLIGHT_RETURN_BEFORE_ASSERT.json",runtime.preflight(lock))
        admission={"source_manifest":args.source_manifest,"published_commit":args.published_commit,
          "source_files":sf,"limits":actual_limits,
          "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),
          "runtime_job_id":runtime.bind_job(),"entry_monotonic":ENTERED,
          "work_deadline_monotonic":ENTERED+policy["work_seconds"],
          "profile":"pure_fixed_text7","automatic_retry":False}
        write_json(out/"ADMISSION.json",admission)
        if actual_limits["actual_limits"]!=policy["child_limits"] or len(actual_limits["affinity_after"])!=1:
            raise ValueError("Actual limits or affinity differ")
        runtime.locked_files(lock)
        if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):
            raise ValueError("NumPy imported before source/environment admission")
        setup["numpy_import_attempted"]=True
        write_json(out/"NUMPY_IMPORT_INTENT.json",dict(setup))
        np=importlib.import_module("numpy");setup["numpy_import_returned"]=True
        write_json(out/"NUMPY_IMPORT_RETURNED.json",
                   {"version":np.__version__,"origin":str(Path(np.__file__).resolve()),"setup":dict(setup)})
        before=runtime.before(lock,np);write_json(out/"ENVIRONMENT_BEFORE.json",before)
        setup["source_import_attempted"]=True
        write_json(out/"SOURCE_IMPORT_INTENT.json",dict(setup))
        modules={name:importlib.import_module(name) for name in protocol["qualified_imports"]}
        setup["source_import_returned"]=True
        imported={name:{"path":str(Path(mod.__file__).resolve()),**record(mod.__file__)}
                  for name,mod in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",imported)
        if any(Path(row["path"])!=source/(name+".py")
            or {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"] for name,row in imported.items()):
            raise ValueError("Actual imported module identity differs")
        remaining=ENTERED+policy["work_seconds"]-time.monotonic()
        if remaining<=0: raise TimeoutError("Original work admission deadline")
        store=modules["n4_retention"].Store(out/"records",seconds=remaining,raw_cap=policy["raw_cap"])
        retainer=modules["text_capture"].Retainer(store)
        math_provider=modules["text_capture"].math_identity(record)
        write_json(out/"MATH_PROVIDER_BEFORE_QUALIFICATION.json",math_provider)
        setup["qualification_attempted"]+=1
        write_json(out/"QUALIFICATION_INTENT.json",dict(setup))
        answer=modules["qualify_text_replace"].run(retainer)
        setup["qualification_returned"]+=1
        state["qualification_returned"]=True
        state["actual_counts"]=dict(answer["counts"])
        retainer("complete_function_return",answer)
        readbacks=modules["text_capture"].readback_rows(modules["n4_return_reader"],retainer)
        write_json(out/"READBACKS.json",readbacks)
        state["retainer"]=retainer.snapshot()
        store.event("qualification_and_full_readback_complete",{
            "captures":len(readbacks),"readbacks":record(out/"READBACKS.json"),
            "callbacks_entered":retainer.entered,"captures_acknowledged":retainer.acknowledged})
        result={**answer,"passed":answer.get("status")=="passed",
          "source_manifest":args.source_manifest,"published_commit":args.published_commit,
          "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),"setup_actual":dict(setup),
          "complete_typed_readbacks":record(out/"READBACKS.json"),
          "math_provider":math_provider,"observed_state":observed(state),
          "work_wall_seconds":time.monotonic()-ENTERED}
        write_json(out/"RESULT.json",result)
        expected=protocol["expected_counts"]
        if (result["passed"] is not True or result["counts"]!=expected["algorithm"]
            or retainer.entered!=expected["total_captures"]
            or retainer.acknowledged!=expected["total_captures"]
            or len(readbacks)!=expected["total_captures"]
            or retainer.tags!=expected["tags_with_complete_return"]
            or retainer.checks_received!=expected["checks"] or retainer.false_checks!=0
            or retainer.observed!=expected["observed_returns"]):
            raise ValueError("Complete fixed text qualification/return-readback gate failed")
        success=True
    except BaseException as caught:
        if retainer is not None: state["retainer"]=retainer.snapshot()
        error={"type":type(caught).__name__,"message":str(caught),
               "traceback":traceback.format_exc(),"setup_actual":dict(setup),
               "actual_counts":observed(state)}
        if store is not None:
            try: error["retained_failure_state"]=store.capture("failure_state",state)
            except BaseException as e: report_error(errors,"failure_state_capture",e)
        try: write_json(out/"FAILURE.json",error)
        except BaseException as e: report_error(errors,"primary_failure",e)
        try: write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"primary_failure_stderr",e)
    finally:
        if runtime is not None and before is not None:
            try: write_json(out/"ENVIRONMENT_AFTER.json",runtime.after(lock,before))
            except BaseException as e: report_error(errors,"environment_after",e)
        try: write_json(out/"SOURCE_AFTER.json",
                        {"files":sources(source,"SOURCE_MANIFEST.json",args.source_manifest),"unchanged":True})
        except BaseException as e: report_error(errors,"source_after",e)
        if store is not None:
            try: store.close()
            except BaseException as e: report_error(errors,"store_close",e)
        if retainer is not None: state["retainer"]=retainer.snapshot()
        counts=observed(state)
        try: write_json(out/"ACTUAL_COUNTS.json",{"setup":dict(setup),"counts":counts,
                                                 "planned_counts_are_not_actual":True})
        except BaseException as e: report_error(errors,"count_retention",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        process={"status":"PASSED" if success and error is None and not errors else "FAILED",
           "science_returned_passed":success,"error":error,"finalization_errors":list(errors),
           "actual_counts":counts,"setup_actual":dict(setup),
           "wall_before_archive_seconds":time.monotonic()-ENTERED,
           "self_cpu_user_seconds":usage.ru_utime,"self_cpu_system_seconds":usage.ru_stime,
           "max_rss_kib":usage.ru_maxrss,"automatic_retry":False}
        try: write_json(out/"PROCESS.json",process)
        except BaseException as e: report_error(errors,"process_retention",e)
        try:
            archive=preserve(out,out.parent/(out.name+".original.zip"),policy["archive_cap"] if policy else 512<<20)
            errors.extend({"stage":"archive/"+v["stage"],"type":v["type"],"message":v["message"]}
                          for v in archive["errors"])
        except BaseException as e:
            report_error(errors,"prefix_archive",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=success and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt={"passed":passed,"process":process,"archive":archive,"finalization_errors":list(errors),
                 "total_wall_seconds":time.monotonic()-ENTERED,"actual_exit_is_authoritative":True}
        try: write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"receipt",e);passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__": sys.exit(main())
