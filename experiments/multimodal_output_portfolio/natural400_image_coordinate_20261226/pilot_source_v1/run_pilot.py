"""Prior exact-gate admission, two original-owner restorations and two fixed rounds."""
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

def limits(policy):
    available=sorted(os.sched_getaffinity(0))
    if not available: raise ValueError("An admitted CPU is required")
    os.sched_setaffinity(0,{available[0]})
    wanted=policy["child_limits"]
    for name,value in wanted.items(): resource.setrlimit(getattr(resource,name),tuple(value))
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in wanted}
    return {"affinity_before":available,"affinity_after":sorted(os.sched_getaffinity(0)),
            "requested_limits":wanted,"actual_limits":actual}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--bank-root",required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=args.output.resolve()
    if out.parent!=source.parent or out==source:
        raise ValueError("Only outer-owned fresh sibling science output")
    if (not Path(args.bank_root).is_absolute() or ".." in Path(args.bank_root).parts
            or str(Path(args.bank_root))!=args.bank_root):
        raise ValueError("Canonical original bank path")
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    success=False;error=None;errors=[];store=None;meter=None;selected=None;pure_gate=None
    runtime=None;before=None;policy=None;archive=None;result=None
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
        "source_import_attempted":False,"source_import_returned":False,
        "original_C_recovery_attempted":0,"original_C_recovery_returned":0,
        "pilot_attempted":0,"pilot_returned":0,
        "prior_pure18_admission_attempted":0,"prior_pure18_admission_returned":0,
        "selected_recovery_attempted":0,"selected_recovery_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol["schema"]!="hepta.natural400.image-coordinate-real8.pilot-protocol.v1":
            raise ValueError("Fixed pilot protocol")
        policy=protocol["resources"]
        observed=shutil.disk_usage(out)
        write_json(out/"DISK_RETURN_BEFORE_ASSERT.json",{
            "free":observed.free,"total":observed.total,"minimum":policy["min_new_free_disk"]})
        if observed.free<policy["min_new_free_disk"]: raise ValueError("Complete-prefix reserve unavailable")
        lock=json.loads((source/"ENVIRONMENT_LOCK.json").read_bytes())
        runtime=importlib.import_module("natural400_runtime")
        actual_limits=limits(policy)
        write_json(out/"PREFLIGHT_RETURN_BEFORE_ASSERT.json",runtime.preflight(lock))
        admission={"source_manifest":args.source_manifest,"published_commit":args.published_commit,
            "source_files":sf,"limits":actual_limits,
            "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),
            "runtime_job_id":runtime.bind_job(),"entry_monotonic":ENTERED,
            "work_deadline_monotonic":ENTERED+policy["work_seconds"],
            "bank_root":args.bank_root,"bank_manifest_sha256":protocol["input"]["bank_sha256"],
            "C_binding":record(source/"FROZEN_C_BINDING_original.json"),
            "C_binding_canonical_sha256":protocol["input"]["binding_canonical_sha256"],
            "role":"four_image_coordinates_train8_two_rounds","automatic_retry":False,
            "selected_binding":record(source/"SELECTED_INPUT_BINDING.json"),
            "selected_binding_canonical_sha256":protocol["input"]["selected_binding_canonical_sha256"],
            "pure18_binding":record(source/"PURE18_INPUT_BINDING.json")}
        write_json(out/"ADMISSION.json",admission)
        if actual_limits["actual_limits"]!=policy["child_limits"] or len(actual_limits["affinity_after"])!=1:
            raise ValueError("Actual limits/affinity differ")
        runtime.locked_files(lock)
        setup["prior_pure18_admission_attempted"]+=1
        write_json(out/"PRIOR_PURE18_ADMISSION_INTENT.json",dict(setup))
        prior=importlib.import_module("nci_prior")
        pure_gate=prior.admit(source,out/"prior_pure18_originals",protocol["input"]["pure18_binding_file"])
        setup["prior_pure18_admission_returned"]+=1
        write_json(out/"PRIOR_PURE18_ADMISSION_RETURNED.json",{"setup":dict(setup),"return":pure_gate})
        if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):
            raise ValueError("NumPy was imported before frozen admission")
        setup["numpy_import_attempted"]=True
        write_json(out/"NUMPY_IMPORT_INTENT.json",dict(setup))
        np=importlib.import_module("numpy");setup["numpy_import_returned"]=True
        write_json(out/"NUMPY_IMPORT_RETURNED.json",{
            "version":np.__version__,"origin":str(Path(np.__file__).resolve()),"setup":dict(setup)})
        before=runtime.before(lock,np);write_json(out/"ENVIRONMENT_BEFORE.json",before)
        setup["source_import_attempted"]=True
        write_json(out/"SOURCE_IMPORT_INTENT.json",dict(setup))
        names=protocol["numerical_imports"]
        modules={name:importlib.import_module(name) for name in names}
        setup["source_import_returned"]=True
        imported={name:{"path":str(Path(mod.__file__).resolve()),**record(mod.__file__)}
                  for name,mod in modules.items()}
        write_json(out/"IMPORTED_MODULES_BEFORE_ASSERT.json",imported)
        if any(Path(row["path"])!=source/(name+".py") or
               {k:row[k] for k in ("bytes","sha256")}!=sf[name+".py"]
               for name,row in imported.items()):
            raise ValueError("Imported frozen module differs")
        remaining=ENTERED+policy["work_seconds"]-time.monotonic()
        if remaining<=0: raise TimeoutError("Work admission deadline")
        store=modules["n4_retention"].Store(out/"records",seconds=remaining,raw_cap=policy["raw_cap"])
        meter=modules["nobj_support"].Meter(store)
        meter.phase="restoration";meter.case="original_successful47_C"
        binding_raw=(source/"FROZEN_C_BINDING_original.json").read_bytes()
        if record(source/"FROZEN_C_BINDING_original.json")!=protocol["input"]["binding_file"]:
            raise ValueError("Frozen original binding bytes differ")
        setup["original_C_recovery_attempted"]+=1
        write_json(out/"C_RECOVERY_INTENT.json",dict(setup))
        recovered=modules["nci_restore"].original_C(
            json.loads(binding_raw),protocol["input"]["binding_canonical_sha256"],
            retain=lambda value:meter.snapshot("C_recovery",value))
        setup["original_C_recovery_returned"]+=1
        write_json(out/"C_RECOVERY_RETURNED.json",{
            "setup":dict(setup),"baseline_binding_identity":recovered["baseline_binding_identity"],
            "owner_identity":recovered["owner"].identity,
            "original_C_provenance":recovered["original_C_provenance"]})
        if record(source/"SELECTED_INPUT_BINDING.json")!=protocol["input"]["selected_binding_file"]:
            raise ValueError("Frozen accepted-current binding bytes differ")
        setup["selected_recovery_attempted"]+=1
        write_json(out/"SELECTED_RECOVERY_INTENT.json",dict(setup))
        selected=modules["nci_restore"].SelectedRecovery(
            json.loads((source/"SELECTED_INPUT_BINDING.json").read_bytes()),
            protocol["input"]["selected_binding_canonical_sha256"],recovered,
            retain=lambda value:meter.snapshot("selected_recovery",value))
        current=selected.load_owner()
        setup["selected_recovery_returned"]+=1
        write_json(out/"SELECTED_RECOVERY_RETURNED.json",{
            "setup":dict(setup),"gate":selected.gate,
            "owner_identity":current.identity,"historical_C_owner":recovered["owner"].identity})
        adapter=meter.call("c0_adapter_construct",
            modules["hcsn_weighted_adapter"].HcsnWeightedAdapter,
            modules["qvi_batch"],modules["ndu_weighted_driver"])
        setup["pilot_attempted"]+=1
        write_json(out/"PILOT_INTENT.json",dict(setup))
        outcome=modules["nci_study"].run(restored_C=recovered,selected_recovery=selected,
            owner=current,bank_root=args.bank_root,adapter=adapter,meter=meter)
        setup["pilot_returned"]+=1
        selected_capture=meter.keep("selected_complete_owner_after_two_rounds",outcome["selected_owner"])
        summary=modules["nci_result"].summary(outcome,meter,recovered,selected.gate,pure_gate)
        readbacks=[]
        for name,value in modules["n4_return_reader"].read_captures(store.root,list(meter.major)):
            row={"capture":name,"manifest":value["manifest"],"arrays":len(value["array_bytes"]),
                 "immutable_byte_values":len(value["byte_values"]),"model_or_class_replay":False}
            readbacks.append(row);store.event("coordinate_retained_readback",row)
        result={**summary,"source_manifest":args.source_manifest,"published_commit":args.published_commit,
            "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),"setup_actual":dict(setup),
            "selected_owner_capture":selected_capture,"complete_major_readbacks":readbacks,
            "work_wall_seconds":time.monotonic()-ENTERED}
        write_json(out/"RESULT.json",result)
        if (result["passed"] is not True or result["counts"]["passed"] is not True
                or result["actual_counts"]!=meter.record() or not readbacks
                or len({r["capture"] for r in readbacks})!=len(meter.major)
                or selected_capture not in {r["capture"] for r in readbacks}):
            raise ValueError("Complete pilot/count/retained-return gate differs")
        success=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "setup_actual":dict(setup),"actual_counts":None if meter is None else meter.record()}
        try: write_json(out/"FAILURE.json",error)
        except BaseException as e: report_error(errors,"primary_failure",e)
        try: write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"primary_failure_stderr",e)
    finally:
        if selected is not None:
            try: selected.close()
            except BaseException as e: report_error(errors,"selected_recovery_close",e)
        if runtime is not None and before is not None:
            try: write_json(out/"ENVIRONMENT_AFTER.json",runtime.after(lock,before))
            except BaseException as e: report_error(errors,"environment_after",e)
        try:
            actual_sources=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
            write_json(out/"SOURCE_AFTER.json",{"files":actual_sources,"unchanged":True})
        except BaseException as e: report_error(errors,"source_after",e)
        counts=None if meter is None else meter.record()
        if meter is not None:
            try: meter.finish()
            except BaseException as e: report_error(errors,"meter_finish",e)
        if store is not None:
            try: store.close()
            except BaseException as e: report_error(errors,"store_close",e)
        try: write_json(out/"ACTUAL_COUNTS.json",{"setup":dict(setup),"counts":counts,
            "null_means_not_observed":True,"planned_counts_are_not_actual":True})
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
            archive=preserve(out,out.parent/(out.name+".original.zip"),policy["archive_cap"] if policy else 1<<30)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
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
