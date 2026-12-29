"""Four fixed storage/resource checks; no model, codec, bank or parameter calls."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import preserve,record,copy_members
from natural400_identity import hex_id,sources,publication

CASES=("index_larger_than_old_tail_is_retained",
       "exhausted_tail_refuses_before_append",
       "crossed_raw_cap_retains_event_then_stops",
       "resource_limits_and_maximum_index_layout")
LIMITS={"RLIMIT_CPU":[45,50],"RLIMIT_AS":[536870912,536870912],
        "RLIMIT_FSIZE":[134217728,134217728],"RLIMIT_CORE":[0,0]}

def caught(fn):
    try:fn()
    except BaseException as error:return {"type":type(error).__name__,"message":str(error)}
    return None

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    src=Path(__file__).resolve().parent
    out=args.output.resolve();os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    passed=False;failure=None;errors=[];rows=[];stores=[];archive=None
    try:
        hex_id(args.commit,40)
        sf=sources(src,"SOURCE_MANIFEST.json",args.source_manifest,allow_execution=True)
        ef=sources(src/"execution","EXECUTOR_MANIFEST.json",args.executor_manifest)
        pub=publication(args.publication,args.commit,args.source_manifest,args.executor_manifest,
                        src,src/"execution",sf,ef)
        plan=json.loads((src/"CAPACITY_PURE_PLAN.json").read_bytes())
        if plan["cases"]!=list(CASES) or plan["resources"]["limits"]!=LIMITS:
            raise ValueError("Fixed pure-capacity plan differs")
        write_bytes(out/"PUBLICATION.original.json",args.publication.read_bytes())
        copy_members(src,out/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(src/"execution",out/"executor",ef,"EXECUTOR_MANIFEST.json")
        cpus=sorted(os.sched_getaffinity(0))
        if not cpus:raise ValueError("No admitted CPU")
        os.sched_setaffinity(0,{cpus[0]})
        for name,pair in LIMITS.items():resource.setrlimit(getattr(resource,name),tuple(pair))
        actual={name:list(resource.getrlimit(getattr(resource,name))) for name in LIMITS}
        from natural400_runtime import preflight,locked_files,bind_job,before,after
        lock=json.loads((src/"ENVIRONMENT_LOCK.json").read_bytes())
        write_json(out/"ADMISSION.json",{"commit":args.commit,"source_manifest":args.source_manifest,
            "executor_manifest":args.executor_manifest,"publication":pub,
            "runtime_job_id":bind_job(),"requested_limits":LIMITS,"actual_limits":actual,
            "affinity":sorted(os.sched_getaffinity(0)),"preflight":preflight(lock),
            "bank_reads":0,"model_calls":0,"old_qualification_replays":0})
        if actual!=LIMITS:raise ValueError("Actual pure-capacity limits differ")
        locked_files(lock)
        import numpy as np
        environment=before(lock,np);write_json(out/"ENVIRONMENT_BEFORE.json",environment)
        import n4_retention as retention
        import n4_return_pack as pack
        protocol=json.loads((src/"PROTOCOL.json").read_bytes())
        def new(name,cap):
            store=retention.Store(out/name,seconds=30,raw_cap=cap);stores.append(store);return store
        def done(name,observation,ok):
            row={"case":name,"observed":observation,"passed":bool(ok)}
            write_json(out/("CASE_%02d.json"%len(rows)),row)
            rows.append(row)
            if not ok:raise AssertionError(name)
        # Fixed maximal-label index layout; these are dummy labels, not model calls.
        s=new("case0",1)
        calls={str(i):{"capture":"call_%06d_return"%i,"operation":"o"*32,
               "phase":"p"*16,"case":"c"*64} for i in range(1,28610)}
        payload={"calls":calls,"captures_attempted":52827,
                 "last_return_sha256":"0"*64,"total_raw_bytes":5<<30}
        before_bytes=s.bytes
        s.event("complete_return_index",payload);s.close()
        ix=pack.scan_log(s.root/pack.FILE)
        length=len(pack.compact({"event_sequence":1,"tag":"complete_return_index","data":payload}))
        done(CASES[0],{"dummy_entries":len(calls),"begin_bytes":length,
             "bytes_before":before_bytes,"bytes_after":s.bytes,"frames":ix["frame_count"],
             "file":record(s.root/pack.FILE),"old_reserve":1<<20,
             "new_reserve":retention.TAIL_EVENT_RESERVE},
             (1<<20)<length<pack.MAX_META and ix["frame_count"]==1 and
             s.tail_event_bytes==s.bytes-before_bytes and s.bytes<retention.TAIL_EVENT_RESERVE)
        del calls,payload,ix
        # Inject only the administrative accounting state, not file contents.
        s=new("case1",1)
        s.tail_event_bytes=retention.TAIL_EVENT_RESERVE-8192
        original=record(s.root/pack.FILE)
        error=caught(lambda:s.event("oversized_remaining_tail",{"payload":"x"*9000}))
        after_file=record(s.root/pack.FILE);s.close()
        done(CASES[1],{"injected_tail_used":retention.TAIL_EVENT_RESERVE-8192,
             "error":error,"before":original,"after":after_file,
             "injection_scope":"pure administrative counter only, zero actual calls"},
             error is not None and error["type"]=="RuntimeError" and
             "reserve exhausted" in error["message"] and after_file==original)
        s=new("case2",256)
        error=caught(lambda:s.event("crossing_event",{"payload":"x"*1024}))
        before_gate=record(s.root/pack.FILE)
        gate=caught(s.gate)
        s.event("final_actual_counts",{"actual_model_calls":0})
        s.close();ix=pack.scan_log(s.root/pack.FILE)
        done(CASES[2],{"crossing_error":error,"next_gate":gate,
             "failed_store":s.failed,"crossing_file":before_gate,
             "final_file":record(s.root/pack.FILE),"frames":ix["frame_count"]},
             error is not None and "raw cap crossed" in error["message"] and
             gate is not None and s.failed and ix["frame_count"]==2)
        s=new("case3",5<<30);s.close()
        refused_path=out/"forbidden_cap"
        upper_error=caught(lambda:retention.Store(refused_path,seconds=30,raw_cap=(5<<30)+1))
        r=protocol["resources"]
        observation={"raw_cap":r["recorder_raw_cap_bytes"],"max_log":pack.MAX_LOG,
             "pack_cap":pack.MAX_PACK,"tail_reserve":retention.TAIL_EVENT_RESERVE,
             "child_limits":r["child_limits"],"archive_caps":[r["science_zip_cap_bytes"],r["outer_zip_cap_bytes"]],
             "free":r["minimum_free_disk_bytes"],"above_max_error":upper_error,
             "rejected_path_created":refused_path.exists(),
             "fixed_index_bound":28609*191+4096}
        done(CASES[3],observation,
             r["recorder_raw_cap_bytes"]==5<<30 and pack.MAX_LOG==(5<<30)+(128<<20) and
             retention.TAIL_EVENT_RESERVE==64<<20 and pack.MAX_PACK==(64<<20)-1 and
             r["child_limits"]["RLIMIT_FSIZE"]==[6<<30,6<<30] and
             r["science_zip_cap_bytes"]==6<<30 and r["outer_zip_cap_bytes"]==12<<30 and
             r["minimum_free_disk_bytes"]==32<<30 and 28609*191+4096<pack.MAX_META and
             upper_error is not None and not refused_path.exists())
        write_json(out/"ENVIRONMENT_AFTER.json",after(lock,environment))
        sources(src,"SOURCE_MANIFEST.json",args.source_manifest,allow_execution=True)
        write_json(out/"RESULT.json",{"schema":"natural400.joint.capacity-pure.v2","passed":True,
            "cases":rows,"case_names":list(CASES),"groups":4,"commit":args.commit,
            "source_manifest":args.source_manifest,"executor_manifest":args.executor_manifest,
            "bank_reads":0,"model_calls":0,"numerical_training_calls":0,
            "original_six_science_pure_groups_replayed":0,"large_capacity_allocation_tested":False,
            "scope":"Real small frame I/O and actual resource constants; not a proof that training succeeds."})
        passed=True
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        try:write_json(out/"FAILURE.json",failure)
        except BaseException as e:report_error(errors,"failure_record",e)
    finally:
        for store in stores:
            try:store.close()
            except BaseException as e:report_error(errors,"store_close",e)
        process={"passed":passed and failure is None and not errors,
                 "error":failure,"finalization_errors":list(errors),
                 "case_count_returned":len(rows),"wall_seconds":time.monotonic()-ENTERED,
                 "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
        try:write_json(out/"PROCESS.json",process)
        except BaseException as e:report_error(errors,"process_record",e)
        try:
            archive=preserve(out,out.parent/(out.name+".original.zip"),96<<20)
            errors.extend(archive["errors"])
        except BaseException as e:report_error(errors,"archive",e)
        final=(passed and failure is None and not errors and archive is not None
               and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":final,"process":process,"archive":archive,
                 "finalization_errors":list(errors),"bank_reads":0,"model_calls":0,
                 "actual_operator_terminal_and_logs_required":True}
        try:write_json(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt",e);final=False
        try:write_all(1,(json.dumps({"passed":final,"output":str(out),"groups":len(rows)})+"\n").encode())
        except BaseException as e:report_error(errors,"stdout",e);final=False
    return 0 if final else 1

if __name__=="__main__":raise SystemExit(main())
