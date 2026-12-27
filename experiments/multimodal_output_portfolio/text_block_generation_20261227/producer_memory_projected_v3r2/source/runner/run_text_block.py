"""One frozen new-cohort T-block experiment; every actual failure remains a failure."""
import time
ENTERED=time.monotonic()
import argparse
import gc
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback
sys.dont_write_bytecode=True
SOURCE=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(SOURCE/p) for p in ("runner","research","original_t","vendor")]
from actor72_io import read,record,save,write,manifest,preserve,write_all,error_row,identity


def main():
    ap=argparse.ArgumentParser()
    for n in ("source-manifest","executor-manifest","published-commit","native-binding-sha256","cohort-binding-sha256"):
        ap.add_argument("--"+n,required=True)
    for n in ("output","native-binding","cohort-binding"):
        ap.add_argument("--"+n,type=Path,required=True)
    args=ap.parse_args(); out=args.output
    if out!=SOURCE.parent/"science" or not out.is_absolute() or out.is_symlink():
        raise ValueError("Separate create-only copied-source science directory")
    os.umask(0o077); out.mkdir(parents=False,exist_ok=False)
    errors=[]; failure=None; passed=False; sf=None; store=meter=envstate=None
    result=candidates=readback=owners=saved_summary=None; result_name=None; close=None
    work_start=work_seconds=None; finish_attempted=False
    setup={"source":False,"environment":False,"native_copy_admitted":False,"cohort_binding_received":False,
           "study_returned":False,"owner_words_saved":False,"group_closed":False,"complete_readback":False}
    try:
        sf=manifest(SOURCE,"SOURCE_MANIFEST.json",args.source_manifest); setup["source"]=True
        protocol=json.loads(read(SOURCE/"PROTOCOL.json",1<<20))
        from tb2_contract import RESOURCES,PROFILE
        if protocol["schema"]!="ndu.text-block.protocol.v2" or protocol["profile"]!=PROFILE or protocol["resources"]!=RESOURCES:
            raise ValueError("Frozen protocol/resource agreement")
        resource.setrlimit(resource.RLIMIT_AS,(RESOURCES["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(RESOURCES["cpu_seconds_soft"],RESOURCES["cpu_seconds_hard"]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(RESOURCES["archive_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        cpus=sorted(os.sched_getaffinity(0))
        if not cpus: raise ValueError("One permitted CPU")
        os.sched_setaffinity(0,{cpus[0]})
        limits={"affinity_before":cpus,"affinity_after":sorted(os.sched_getaffinity(0)),
            "limits":{n:list(resource.getrlimit(getattr(resource,n))) for n in
                      ("RLIMIT_AS","RLIMIT_CPU","RLIMIT_FSIZE","RLIMIT_CORE")}}
        save(out/"LIMITS_RETURN_BEFORE_ASSERT.json",limits)
        if limits["affinity_after"]!=[cpus[0]]: raise ValueError("Single CPU binding")
        disk=shutil.disk_usage(out)
        save(out/"DISK_RETURN_BEFORE_ASSERT.json",{"free_bytes":disk.free,
            "minimum_free_bytes":RESOURCES["minimum_free_disk_bytes"]})
        if disk.free<RESOURCES["minimum_free_disk_bytes"]: raise ValueError("Frozen original disk reserve")
        from tb2_environment import before,after,imported_source_files
        envstate=before(SOURCE,out); setup["environment"]=True
        native_raw=read(args.native_binding,65536)
        if identity(native_raw)["sha256"]!=args.native_binding_sha256:
            raise ValueError("Exact fresh executable-copy binding")
        write(out/"NATIVE_BINDING.original.json",native_raw)
        native=json.loads(native_raw)
        origin=json.loads(read(SOURCE/"bindings/NATIVE_ORIGIN.json",65536))
        expected=dict(origin["binding"],binary_path=str(SOURCE.parent/"ndu-finite-law-numeric"))
        if native!=expected or record(Path(native["binary_path"]),16<<20)!={
            "bytes":origin["binary_bytes"],"sha256":native["binary_sha256"]}:
            raise ValueError("Only the known completed native binary, new single-link copy; zero compile")
        setup["native_copy_admitted"]=True
        cohort_raw=read(args.cohort_binding,65536)
        if identity(cohort_raw)["sha256"]!=args.cohort_binding_sha256:
            raise ValueError("Exact root-staged cohort binding; no synthesized target descriptor")
        write(out/"COHORT_BINDING.original.json",cohort_raw)
        binding=json.loads(cohort_raw); setup["cohort_binding_received"]=True
        from n4_retention import Store
        from n4_return_pack import PURE_PROFILE
        from n4_meter import Meter
        from tb2_counts import EXPECTED
        from tb2_study import study
        from tb2_artifacts import save_T_owners,readback as readback_all,summary
        work_start=time.monotonic()
        store=Store(out/"records",pure_profile=PURE_PROFILE,
                    seconds=RESOURCES["science_seconds"],raw_cap=RESOURCES["raw_bytes"])
        meter=Meter(store,pure_operations=tuple(EXPECTED)); meter.phase="T_v2"; meter.case="fixed_development_N2"
        result,result_name=study(SOURCE,args.source_manifest,binding,native,meter)
        setup["study_returned"]=True
        # The complete returned result was already captured by run() before any
        # summary/owner serialization or subsequent assertions.
        owners=save_T_owners(result,out); setup["owner_words_saved"]=True
        save(out/"CAPTURE_LOCATORS.json",{"names":sorted(store.names),
            "complete_result":result_name})
        finish_attempted=True; meter.finish()
        close=store.close(); setup["group_closed"]=True
        save(out/"CLOSE_RETURN.original.json",close)
        readback=readback_all(store,meter,result,result_name,close,out)
        setup["complete_readback"]=True
        work_seconds=time.monotonic()-work_start
        saved_summary=summary(result,owners,readback,work_seconds,args.published_commit,
                              args.source_manifest,args.executor_manifest)
        save(out/"RESULT_RETURN_BEFORE_TIME_ASSERT.json",saved_summary)
        if work_seconds>=RESOURCES["science_seconds"]:
            raise TimeoutError("All science, original admission and complete typed readback share the fixed work budget")
        save(out/"RESULT.json",saved_summary)
        passed=True
    except BaseException as caught:
        failure={"type":type(caught).__name__,"message":str(caught),
                 "traceback":traceback.format_exc(),"setup":dict(setup)}
        try: save(out/"FAILURE.json",failure)
        except BaseException as e: error_row(errors,"failure_retention",e)
        try: write_all(2,(failure["traceback"]+"\n").encode())
        except BaseException as e: error_row(errors,"stderr",e)
    finally:
        if meter is not None and not finish_attempted:
            finish_attempted=True
            try: meter.finish()
            except BaseException as e: error_row(errors,"final_return_ledger",e)
        if store is not None and not store.close_attempted:
            try: close=store.close()
            except BaseException as e: error_row(errors,"group_close",e)
        if meter is not None:
            try:
                save(out/"ACTUAL_COUNTS.json",{"counts":meter.record(),"setup":setup,"planned_is_not_actual":True})
                save(out/"FINAL_RETURN_INDEX.original.json",meter.final_index())
            except BaseException as e: error_row(errors,"actual_count_retention",e)
        if store is not None:
            for name,value in (("RETENTION_TIMING.json",store.timing_report),
                               ("CLOSE_PREFIX.original.json",lambda:store.close_report)):
                try: save(out/name,value())
                except BaseException as e: error_row(errors,name,e)
        if envstate is not None:
            try: after(envstate,out)
            except BaseException as e: error_row(errors,"environment_after",e)
        try:
            sa=manifest(SOURCE,"SOURCE_MANIFEST.json",args.source_manifest)
            save(out/"SOURCE_AFTER.json",{"files":sa,"unchanged":sf==sa})
            if sf!=sa: raise ValueError("Frozen source changed")
            from tb2_environment import imported_source_files
            save(out/"IMPORTED_SOURCES.json",imported_source_files(SOURCE,sa))
        except BaseException as e: error_row(errors,"source_after",e)
        usage=resource.getrusage(resource.RUSAGE_SELF)
        if work_start is not None and work_seconds is None: work_seconds=time.monotonic()-work_start
        process={"status":"PASSED" if passed and failure is None and not errors else "FAILED",
            "error":failure,"finalization_errors":list(errors),"setup":setup,
            "scientific_return_received":result is not None,"complete_result_capture":result_name,
            "work_wall_seconds":work_seconds,"wall_before_archive":time.monotonic()-ENTERED,
            "user_cpu_seconds":usage.ru_utime,"system_cpu_seconds":usage.ru_stime,"max_rss_kib":usage.ru_maxrss,
            "normal_complete_durable_exit0_separately_required":True,
            "new_compile_runs":0,"new_encoder_calls":0,"all_inputs_development":True,"automatic_retry":False,"automatic_adoption":False}
        try: save(out/"PROCESS.json",process)
        except BaseException as e: error_row(errors,"process_retention",e)
        # Numerical originals already live in the closed journal/checkpoints.
        # These Python graphs are not archive inputs. Release on both paths
        # before the unchanged streaming SHA/CRC/EOF checks, within2GiB.
        result=candidates=readback=owners=saved_summary=None
        try:
            collected=gc.collect()
            save(out/"READBACK_MEMORY_RELEASE.json",{
                "schema":"ndu.T.readback-memory-release.v3",
                "scientific_return_received":process["scientific_return_received"],
                "large_actual_and_decoded_graph_locals_released":True,
                "gc_unreachable_objects_collected":collected,
                "archive_member_read_bytes":1<<20,
                "archive_memory_or_success_guaranteed":False,
                "original_journal_and_checkpoints_unchanged":True})
        except BaseException as e:error_row(errors,"readback_memory_release",e)
        try: archive=preserve(out,out.parent/"science.original.zip",1024<<20)
        except BaseException as e:
            error_row(errors,"science_archive",e); archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=bool(passed and failure is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"error":failure,"finalization_errors":list(errors),"archive":archive,
            "total_wall_seconds":time.monotonic()-ENTERED,"automatic_retry":False,"automatic_adoption":False,
            "normal_complete_durable_exit0_separately_required":True}
        try: save(out.parent/"science.RECEIPT.json",receipt)
        except BaseException as e: error_row(errors,"science_receipt",e); passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive.get("archive_record"),
            "work_wall_seconds":work_seconds,"normal_completion_still_required":True},sort_keys=True)+"\n").encode())
        except BaseException as e: error_row(errors,"stdout",e); passed=False
    return 0 if passed and not errors else 1


if __name__=="__main__": sys.exit(main())
