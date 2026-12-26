"""One fixed accepted-head composition; two actual static8 batches and complete hard gates."""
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
    success=False;error=None;errors=[];store=None;meter=None
    runtime=None;before=None;policy=None;archive=None;result=None;selected_loader=None;image_loader=None
    setup={"numpy_import_attempted":False,"numpy_import_returned":False,
        "source_import_attempted":False,"source_import_returned":False,
        "original_C_recovery_attempted":0,"original_C_recovery_returned":0,
        "selected_input_attempted":0,"selected_input_returned":0,
        "selected_owner_attempted":0,"selected_owner_returned":0,
        "image_input_attempted":0,"image_input_returned":0,
        "image_owner_attempted":0,"image_owner_returned":0,
        "combination_attempted":0,"combination_returned":0}
    try:
        hex_id(args.published_commit,40)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if protocol["schema"]!="hepta.natural400.accepted-head-combination-protocol.v1":
            raise ValueError("Fixed accepted-head combination protocol")
        if args.bank_root!=protocol["input"]["bank_root"]:
            raise ValueError("Fixed original bank root")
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
            "accepted_text_binding":record(source/"ACCEPTED_TEXT_BINDING.json"),
            "accepted_text_binding_canonical_sha256":protocol["selected_input"]["binding_canonical_sha256"],
            "accepted_image_binding":record(source/"ACCEPTED_IMAGE_BINDING.json"),
            "accepted_image_binding_canonical_sha256":protocol["image_input"]["binding_canonical_sha256"],
            "role":"accepted_text_image_combination_static8","automatic_retry":False}
        write_json(out/"ADMISSION.json",admission)
        if actual_limits["actual_limits"]!=policy["child_limits"] or len(actual_limits["affinity_after"])!=1:
            raise ValueError("Actual limits/affinity differ")
        runtime.locked_files(lock)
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
        meter.phase="restoration";meter.case="original_C_text_and_image_owners"
        adapter=meter.call("c0_adapter_construct",
            modules["hcsn_weighted_adapter"].HcsnWeightedAdapter,
            modules["qvi_batch"],modules["ndu_weighted_driver"])
        C_raw=(source/"FROZEN_C_BINDING_original.json").read_bytes()
        selected_raw=(source/"ACCEPTED_TEXT_BINDING.json").read_bytes()
        image_raw=(source/"ACCEPTED_IMAGE_BINDING.json").read_bytes()
        if (record(source/"FROZEN_C_BINDING_original.json")!=protocol["input"]["binding_file"]
                or record(source/"ACCEPTED_TEXT_BINDING.json")!=protocol["selected_input"]["binding_file"]
                or record(source/"ACCEPTED_IMAGE_BINDING.json")!=protocol["image_input"]["binding_file"]):
            raise ValueError("Frozen prior input binding bytes differ")
        selected_binding=json.loads(selected_raw);image_binding=json.loads(image_raw)
        with modules["nobj_support"].Patch(meter,adapter):
            setup["original_C_recovery_attempted"]+=1
            write_json(out/"C_RECOVERY_INTENT.json",dict(setup))
            recovered=modules["ntx_recovery_adapter"].recover_inputs(
                json.loads(C_raw),protocol["input"]["binding_canonical_sha256"],
                retain=lambda value:meter.snapshot("C_recovery",value))
            setup["original_C_recovery_returned"]+=1
            write_json(out/"C_RECOVERY_RETURNED.json",{
                "setup":dict(setup),"baseline_binding_identity":recovered["baseline_binding_identity"],
                "owner_identity":recovered["owner"].identity,
                "original_C_provenance":recovered["original_C_provenance"]})
            setup["selected_input_attempted"]+=1
            write_json(out/"SELECTED_INPUT_INTENT.json",dict(setup))
            selected_loader=modules["npe_restore"].SelectedRecovery(
                selected_binding,protocol["selected_input"]["binding_canonical_sha256"],recovered,
                retain=lambda value:meter.snapshot("accepted_text_recovery",value))
            setup["selected_input_returned"]+=1
            write_json(out/"SELECTED_INPUT_RETURNED.json",selected_loader.gate)
            setup["selected_owner_attempted"]+=1
            write_json(out/"SELECTED_OWNER_INTENT.json",dict(setup))
            owner=selected_loader.load_owner()
            setup["selected_owner_returned"]+=1
            write_json(out/"SELECTED_OWNER_RETURNED.json",{
                "owner_identity":owner.identity,"setup":dict(setup),
                "all_parameter_words":modules["nhp_owner"].inventory(owner)})
            setup["image_input_attempted"]+=1
            write_json(out/"IMAGE_INPUT_INTENT.json",dict(setup))
            image_loader=modules["nmx_restore"].ImageRecovery(
                image_binding,protocol["image_input"]["binding_canonical_sha256"],recovered,
                retain=lambda value:meter.snapshot("accepted_image_recovery",value))
            setup["image_input_returned"]+=1
            write_json(out/"IMAGE_INPUT_RETURNED.json",image_loader.gate)
            setup["image_owner_attempted"]+=1
            write_json(out/"IMAGE_OWNER_INTENT.json",dict(setup))
            image_owner=image_loader.load_owner()
            setup["image_owner_returned"]+=1
            write_json(out/"IMAGE_OWNER_RETURNED.json",{
                "owner_identity":image_owner.identity,"setup":dict(setup),
                "all_parameter_words":modules["nhp_owner"].inventory(image_owner)})
        setup["combination_attempted"]+=1
        write_json(out/"COMBINATION_INTENT.json",dict(setup))
        outcome=modules["nmx_study"].run(text_owner=owner,image_owner=image_owner,restored_C=recovered,
            text_loader=selected_loader,image_loader=image_loader,bank_root=args.bank_root,adapter=adapter,meter=meter)
        setup["combination_returned"]+=1
        owner_capture=meter.keep("selected_complete_owner_after_combination_gate",outcome["selected_owner"])
        candidate_capture=meter.keep("combined_complete_owner_after_hard_evaluation",outcome["combined_owner"])
        summary=modules["nmx_result"].summary(outcome,meter,recovered)
        readbacks=[]
        all_names=list(meter.major)
        if len(set(all_names))!=len(all_names):raise ValueError("Capture namespaces collided")
        for name,value in modules["n4_return_reader"].read_captures(store.root,all_names):
            store.gate()
            readbacks.append({"capture":name,"manifest":value["manifest"],
                "arrays":len(value["array_bytes"]),"immutable_byte_values":len(value["byte_values"]),
                "model_or_class_replay":False})
        write_json(out/"COMPLETE_READBACKS.json",readbacks)
        store.event("complete_major_returns_readback",{
            "major_captures":len(meter.major),"index":record(out/"COMPLETE_READBACKS.json")})
        result={**summary,"source_manifest":args.source_manifest,"published_commit":args.published_commit,
            "environment_lock":record(source/"ENVIRONMENT_LOCK.json"),"setup_actual":dict(setup),
            "selected_owner_capture":owner_capture,"candidate_owner_capture":candidate_capture,"complete_readbacks":record(out/"COMPLETE_READBACKS.json"),
            "major_readback_count":len(meter.major),"work_wall_seconds":time.monotonic()-ENTERED}
        write_json(out/"RESULT.json",result)
        if (result["passed"] is not True or result["counts"]["passed"] is not True
                or result["actual_counts"]!=meter.record() or not readbacks
                or len({r["capture"] for r in readbacks})!=len(all_names)
                or not {owner_capture,candidate_capture} <= {r["capture"] for r in readbacks}):
            raise ValueError("Complete combination/count/retained-return gate differs")
        success=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "setup_actual":dict(setup),"actual_counts":None if meter is None else meter.record()}
        try: write_json(out/"FAILURE.json",error)
        except BaseException as e: report_error(errors,"primary_failure",e)
        try: write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"primary_failure_stderr",e)
    finally:
        if selected_loader is not None:
            try:selected_loader.close()
            except BaseException as e:report_error(errors,"selected_loader_close",e)
        if image_loader is not None:
            try:image_loader.close()
            except BaseException as e:report_error(errors,"image_loader_close",e)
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
                 "total_wall_seconds":time.monotonic()-ENTERED,"actual_exit_is_authoritative":True,
                 "outer_success_required_before_adoption":True,"fatal_fallback_is_text_incumbent":True}
        try: write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"receipt",e);passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__": sys.exit(main())
