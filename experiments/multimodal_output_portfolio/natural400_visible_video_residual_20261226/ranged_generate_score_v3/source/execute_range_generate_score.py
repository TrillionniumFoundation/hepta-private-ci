"""Single bounded supervisor. A child exit zero alone never admits science."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fresh_io import canonical,parse,stable,write,relative
from range_stage_common import need,identity,PYTHON,COMMIT
from range_stage_archive import source_originals,file_identity,preserve
from range_group_storage import close_control,PURE_PROFILE

def grouped_gate(root,values,members,result,source):
    """Independent stdlib control checks; the child already expanded all typed graphs."""
    contract=parse(source["GROUP_STORAGE_CONTRACT.json"])
    admission=values["GROUP_STORAGE_ADMISSION.json"]
    need(admission.get("passed") is True and admission.get("pure_profile")==PURE_PROFILE
         and admission.get("shared_modules")==contract["shared_modules"]
         and admission.get("actual_qualification")==contract["actual_qualification"]
         and admission.get("new_qualification_executions")==0,
         "Same actual qualified group implementation, without qualification replay")
    r=result["actual_paid_router_repairs"]
    complete_captures=complete_frames=0
    for phase,captures,calls in (("generation",1220+36*r,560+18*r),("scoring",503,176)):
        title=phase.upper();folder=phase+"_returns"
        close_return=values[title+"_GROUP_CLOSE_RETURN.original.json"]
        checkpoint,close=close_control(root/folder,close_return,captures,2)
        need(members[folder+"/GROUP_CLOSE.json"]=={k:checkpoint[k] for k in ("bytes","sha256")}
             and members[folder+"/"+close["file"]["name"]]=={k:close["file"][k] for k in ("bytes","sha256")},
             "Full independently hashed frames and final close match the actual ACK")
        typed=values[title+"_TYPED_READBACK.json"]
        rows=typed["captures"]
        need(typed.get("schema")=="natural400.generation-group-full-typed-readback.v3"
             and typed.get("phase")==phase and typed.get("passed") is True and typed.get("error") is None
             and typed.get("checkpoint")==checkpoint and typed.get("all_complete_typed_captures_read") is True
             and typed.get("capture_count")==typed.get("expected_capture_count")==len(rows)==captures
             and typed.get("event_count")==2
             and typed.get("actual_call_count")==typed.get("expected_call_count")==typed.get("request_count")==calls
             and typed.get("actual_returned_recorded_durable_agree") is True
             and typed.get("raw_words_recomputed") is False and typed.get("model_or_codec_replayed") is False
             and [row["capture_sequence"] for row in rows]==list(range(1,captures+1))
             and [row["frame_sequence"] for row in rows]==list(range(1,captures+1))
             and len({row["name"] for row in rows})==captures,
             "Actual exhaustive typed inventory and exact complete-return counts")
        counts=result["actual_"+phase]
        prefix=values["ACTUAL_PREFIX.json"][phase]
        for field in ("calls","arithmetic","logging_errors","last_call_id","open_call_ids",
                "actual_returned_calls","recorded_return_calls","durable_return_calls",
                "recorded_by_role","retained_by_role","pending_return_ids",
                "actual_returned_without_complete_capture_ids"):
            need(prefix[field]==counts[field],"Finalization cannot alter the actual callback ledger")
        need(counts["frontier"]["durable_frames"]==counts["frontier"]["completed_frames"]==captures
             and counts["frontier"]["durable_bytes"]==counts["frontier"]["append_bytes"]
             and prefix["frontier"]["durable_frames"]==prefix["frontier"]["completed_frames"]==captures+2
             and prefix["frontier"]["durable_bytes"]==prefix["frontier"]["append_bytes"]==close["file"]["bytes"]
             and prefix["frontier"]["pending_complete_frames"]==0
             and prefix["frontier"]["open_frame"] is None and prefix["frontier"]["poisoned"] is False,
             "Only the two final events advance the complete phase frontier")
        accounting=values["ACTUAL_STORAGE_ACCOUNTING.json"][phase]
        need(accounting["close_attempted"] is True and accounting["close_report"]==close
             and accounting["close_error"] is None
             and accounting["capture_names_recorded"]==captures
             and accounting["timing"]["captures_recorded"]==accounting["timing"]["captures_retained"]==captures
             and accounting["timing"]["events_recorded"]==accounting["timing"]["events_durable"]==2
             and accounting["timing"]["store_failed"] is False
             and accounting["timing"]["writer_poisoned"] is False
             and accounting["timing"]["writer_closed"] is True
             and accounting["timing"]["group_frontier"]==close["frontier"],
             "Actual resource accounting belongs to this immutable acknowledged phase")
        complete_captures+=captures;complete_frames+=captures+2
    need(result.get("storage_profile")==PURE_PROFILE
         and result.get("actual_complete_captures")==complete_captures==1723+36*r
         and result.get("actual_complete_frames")==complete_frames==1727+36*r
         and result.get("actual_final_events")==4
         and result.get("per_call_append_claimed_durable") is False,
         "New grouped resource counts do not change scientific calls")
    return {"captures":complete_captures,"frames":complete_frames,"events":4,
            "all_typed_captures_verified_by_child":True,"all_frame_files_hashed_by_outer":True}

def child_gate(root,source,args):
    need(not any((root/n).exists() for n in ("FAILURE.json","FINALIZATION_FAILURE.json",
         "generation_returns/STORAGE_FAILURE.json","scoring_returns/STORAGE_FAILURE.json")),
         "No failed current science prefix")
    values={n:parse(stable(root/n,8*1024**2)) for n in (
        "RESULT.json","PROCESS.json","OUTPUT_INDEX.json","CHILD_RECEIPT.json","SCIENCE_FILE_MANIFEST.json",
        "SOURCE_AFTER.json","GENERATION_CLOSED.json","SCORING_SAVED_READBACK.json","TARGET_RELEASE_RECEIPT.json",
        "ACTUAL_PREFIX.json","ADMISSION.json","GROUP_STORAGE_ADMISSION.json",
        "GENERATION_TYPED_READBACK.json","SCORING_TYPED_READBACK.json",
        "GENERATION_GROUP_CLOSE_RETURN.original.json","SCORING_GROUP_CLOSE_RETURN.original.json",
        "ACTUAL_STORAGE_ACCOUNTING.json","ACTUAL_RESOURCE_USAGE.json")}
    mf=values["SCIENCE_FILE_MANIFEST.json"]
    need(mf.get("primary_error") is None and mf.get("finalization_errors")==[],"Science manifest finalized")
    for name,pin in mf["members"].items():
        need(file_identity(relative(root,name),1024**3)==pin,"Every actual science prefix member")
    for name in values:
        if name not in ("CHILD_RECEIPT.json","SCIENCE_FILE_MANIFEST.json"):
            need(mf["members"].get(name)==identity(stable(root/name,8*1024**2)),"Complete science control membership")
    process,receipt,result=values["PROCESS.json"],values["CHILD_RECEIPT.json"],values["RESULT.json"]
    need(process.get("status")=="PASSED" and process.get("error") is None
         and process.get("pending") is None and process.get("finalization_errors")==[]
         and values["OUTPUT_INDEX.json"].get("finalization_errors")==[]
         and values["OUTPUT_INDEX.json"].get("process")==identity(stable(root/"PROCESS.json",8*1024**2)),
         "Complete independent child output gate")
    need(receipt.get("status")=="PASSED" and receipt.get("primary_error") is None
         and receipt.get("finalization_errors")==[] and receipt.get("result_returned") is True
         and receipt.get("actual_source_commit")==args.commit
         and receipt.get("source_manifest_sha256")==args.source_manifest
         and receipt.get("input_binding_sha256")==args.inputs_sha256
         and receipt.get("normal_job_before")==receipt.get("normal_job_after")==os.environ.get("HEPTA_RUNTIME_JOB_ID"),
         "Complete actual child receipt and normal identity")
    after=values["SOURCE_AFTER.json"]
    need(after.get("same") is True and after.get("files")=={k:identity(v) for k,v in source.items()},
         "Every frozen source byte unchanged")
    need(result.get("schema")=="natural400.ranged-generate-score.result.v3"
         and result.get("status")=="PASSED" and result.get("actual_source_commit")==args.commit
         and result.get("source_manifest_sha256")==args.source_manifest
         and result.get("input_binding_sha256")==args.inputs_sha256
         and result.get("actual_rows")==16 and result.get("actual_bundles")==48
         and result.get("actual_hard_payloads")==192 and result.get("private_descriptor_reads")==16
         and result.get("private_target_payload_reads")==64 and result.get("private_original_open_attempts")==80
         and result.get("parameter_updates")==result.get("new_foundation_forwards")==0
         and all(result.get(k)==0 for k in ("actual_physical_ticks","actual_actor_calls",
                 "actual_innovation_calls","actual_c0_calls")),
         "Complete actual generation/scoring role, no hidden extra phase")
    r=result["actual_paid_router_repairs"]
    need(type(r) is int and 0<=r<=16 and result["actual_generation_wrapper_calls"]==560+18*r
         and result["actual_scoring_wrapper_calls"]==176 and result["total_actual_wrapper_calls"]==736+18*r,
         "Actual finite branch-dependent wrapper counts")
    # Pure control checks on actual counts; importing this checker here would import NumPy.
    for phase,key,total in (("generation","actual_generation",560+18*r),("scoring","actual_scoring",176)):
        ledger=result[key]
        need(not ledger["logging_errors"] and not ledger["open_call_ids"] and ledger["arithmetic"]=={},
             "No failed or open actual wrapper")
        count=0
        for name,row in ledger["calls"].items():
            need(name.startswith(phase+":") and row["failed"]==row["refused_before_call"]==0
                 and row["requested"]==row["attempted"]==row["returned"]
                     ==ledger["recorded_by_role"][name]==ledger["retained_by_role"][name],
                 "Actual attempted/returned/recorded/durable wrapper accounting")
            count+=row["returned"]
        need(count==total==ledger["actual_returned_calls"]==ledger["recorded_return_calls"]
             ==ledger["durable_return_calls"]
             and ledger["pending_return_ids"]==ledger["actual_returned_without_complete_capture_ids"]==[],
             "Complete actual wrapper count, with no pending tail promoted")
    closed=values["GENERATION_CLOSED.json"];released=values["TARGET_RELEASE_RECEIPT.json"]
    need(closed.get("schema")=="natural400.ranged-generation-closed.v3"
         and closed.get("complete") is True and closed.get("bundles")==48 and closed.get("hard_payloads")==192
         and closed.get("target_bodies_opened")==0 and closed.get("storage_closed_before_readback") is True
         and closed.get("group_acknowledged_complete") is True
         and closed.get("all_complete_typed_captures_read") is True
         and closed.get("complete_typed_capture_count")==1220+36*r
         and closed.get("typed_readback")==identity(stable(root/"GENERATION_TYPED_READBACK.json",8*1024**2))
         and len(closed["payload_records"])==48 and released.get("complete") is True
         and released.get("generation_closed")==identity(stable(root/"GENERATION_CLOSED.json",4*1024**2))
         and released.get("original_target_descriptor_reads")==16
         and released.get("original_target_payload_reads")==64,
         "Generation was fully saved/read back before the one target-release phase")
    for row in closed["payload_records"]:
        need(len(row["payloads"])==4,"Four actual complete generated payloads")
        for record in row["payloads"]:
            need(file_identity(relative(root,record["name"]),32768)=={k:record[k] for k in ("bytes","sha256")},
                 "All 192 final hard payloads still exact")
    readback=values["SCORING_SAVED_READBACK.json"]
    need(readback.get("passed") is True and len(readback.get("returns",[]))==2
         and readback.get("group_acknowledged_complete") is True
         and readback.get("all_complete_typed_captures_read") is True
         and readback.get("complete_typed_capture_count")==503
         and readback.get("typed_readback")==identity(stable(root/"SCORING_TYPED_READBACK.json",8*1024**2))
         and readback.get("original_values_recomputed") is False and readback.get("model_or_codec_replayed") is False,
         "Complete original scalar/Fraction results were read back")
    grouped=grouped_gate(root,values,mf["members"],result,source)
    return {"status":"PASSED","RESULT":identity(stable(root/"RESULT.json",8*1024**2)),
            "actual_wrapper_calls":736+18*r,"actual_bundles":48,"actual_payloads":192,
            "all_science_members_verified":len(mf["members"]),"new_model_or_scoring_replays":0,
            "grouped_storage":grouped}

def main():
    p=argparse.ArgumentParser()
    for n in ("source-manifest","commit","authorization","inputs","inputs-sha256"):
        p.add_argument("--"+n,required=True)
    args=p.parse_args()
    source=Path(__file__).resolve().parent
    originals=source_originals(source,args.source_manifest);plan=parse(originals["PLAN_FIXED.json"])
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and str(source)==plan["source_root"] and COMMIT.fullmatch(args.commit),"Original isolated stdlib supervisor")
    root=Path(plan["output"])
    need(root.parent==Path(plan["workspace"]) and root.parent.is_dir() and root.resolve()==root,
         "Explicit one-time output")
    need(shutil.disk_usage(root.parent).free>=plan["free_bytes"],"Complete prefix/archive free-space gate")
    os.umask(0o077);root.mkdir(parents=False,exist_ok=False)
    start=time.monotonic();job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    errors=[];primary=None;process=None;gate=None;archive=None;child=None;streams={}
    def note(stage,exc):
        row={"stage":stage,"type":type(exc).__name__,"message":str(exc)}
        errors.append(row)
        try:sys.stderr.write(canonical(row).decode());sys.stderr.flush()
        except BaseException:pass
    try:
        need(type(job) is str and job and not [k for k in os.environ if k.startswith("HEPTA_")
             and k!="HEPTA_RUNTIME_JOB_ID"],"Normally inherited one job identity")
        pub_raw=stable(args.authorization,262144);input_raw=stable(args.inputs,4*1024**2)
        write(root/"ROOT_ACTUAL_PUBLICATION.original.json",pub_raw)
        write(root/"INPUT_BINDING.original.json",input_raw)
        pub=parse(pub_raw)
        need(pub.get("schema")=="natural400.ranged-generate-score.authorization.v3"
             and pub.get("actual_source_commit")==args.commit and pub.get("source_manifest_sha256")==args.source_manifest
             and pub.get("input_binding_sha256")==args.inputs_sha256==identity(input_raw)["sha256"]
             and pub.get("host")=="desktop" and pub.get("role")=="generate_all_then_score"
             and pub.get("output")==plan["output"] and pub.get("normal_h_idempotency_key")==plan["normal_h_idempotency_key"]
             and pub.get("execution_authorized") is True and pub.get("all_source_bytes_verified") is True
             and pub.get("actual_encoder_and_all_producers_accepted") is True
             and pub.get("original_accepted_owner_export_verified") is True
             and pub.get("source_only_template",False) is False,"Actual single-run root authority")
        for name,raw in originals.items():write(root/"source"/name,raw)
        resource.setrlimit(resource.RLIMIT_CPU,(plan["outer_cpu_seconds"],plan["outer_cpu_seconds"]+10))
        # The child must inherit its own admitted AS ceiling. Lowering the parent's
        # hard ceiling to the post-spawn supervisor limit first would make the
        # child's later 2 GiB limit an illegal hard-limit increase.
        inherited_as=max(plan["outer_memory_bytes"],plan["child_memory_bytes"])
        resource.setrlimit(resource.RLIMIT_AS,(inherited_as,)*2)
        need(tuple(resource.getrlimit(resource.RLIMIT_AS))==(inherited_as,)*2,
             "Actual child-inherited address-space limit")
        resource.setrlimit(resource.RLIMIT_FSIZE,(plan["archive_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        env=dict(os.environ)
        for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
            env[k]="1"
        command=[PYTHON,"-I","-B",str(source/"run_range_generate_score.py"),
            "--source-manifest",args.source_manifest,"--commit",args.commit,
            "--authorization",args.authorization,"--inputs",args.inputs,"--inputs-sha256",args.inputs_sha256]
        write(root/"CHILD_REQUEST.json",canonical({"argv":command,"cwd":str(source),
            "timeout_seconds":plan["child_wait_seconds"],"normal_job":job,"source_manifest":args.source_manifest,
            "child_inherited_address_space_bytes":inherited_as,
            "outer_post_spawn_address_space_bytes":plan["outer_memory_bytes"]}))
        for name in ("stdout","stderr"):streams[name]=open(root/(name+".original"),"xb",buffering=0)
        child=subprocess.Popen(command,cwd=source,env=env,stdout=streams["stdout"],stderr=streams["stderr"],
                               stdin=subprocess.DEVNULL,start_new_session=True)
        # Changing only this process after spawn does not change the child's limit.
        resource.setrlimit(resource.RLIMIT_AS,(plan["outer_memory_bytes"],)*2)
        need(tuple(resource.getrlimit(resource.RLIMIT_AS))==(plan["outer_memory_bytes"],)*2,
             "Actual post-spawn supervisor address-space limit")
        write(root/"OUTER_ADMISSION.json",canonical({
            "normal_job":job,"child_inherited_address_space_bytes":inherited_as,
            "outer_actual_rlimits":{"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
                "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
                "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                "CORE":list(resource.getrlimit(resource.RLIMIT_CORE))}}))
        timed_out=False
        try:code=child.wait(timeout=plan["child_wait_seconds"])
        except subprocess.TimeoutExpired:
            timed_out=True
            try:os.killpg(child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:code=child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                code=child.wait(timeout=3)
        process={"exit_code":code,"timed_out":timed_out,"wall_seconds":time.monotonic()-start,
                 "normal_job":job,"actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest}
        need(code==0 and not timed_out,"Original child did not complete; preserve failure without rerun")
        gate=child_gate(root/"science",originals,args)
        write(root/"READBACK.json",canonical(gate))
    except BaseException as exc:
        primary={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:write(root/"OUTER_FAILURE.json",canonical(primary))
        except BaseException as other:note("outer_failure_retention",other)
    finally:
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
            except BaseException as other:note("child_termination",other)
        for name,handle in streams.items():
            try:handle.flush();os.fsync(handle.fileno())
            except BaseException as other:note(name+"_sync",other)
            try:handle.close()
            except BaseException as other:note(name+"_close",other)
        try:
            report={} if process is None else dict(process)
            report.update(primary_error=primary,finalization_errors=list(errors))
            for name in streams:report[name]=file_identity(root/(name+".original"),plan["prefix_bytes"])
            write(root/"PROCESS.json",canonical(report))
        except BaseException as other:note("process",other)
        try:write(root/"OUTER_RESULT.json",canonical({"passed":primary is None and not errors and gate is not None,
                                                    "readback":gate,"error":primary,"finalization_errors":list(errors)}))
        except BaseException as other:note("outer_result",other)
        try:need(os.environ.get("HEPTA_RUNTIME_JOB_ID")==job,"Original normal job identity changed")
        except BaseException as other:note("normal_identity_after",other)
        try:archive=preserve(root,plan,primary,errors)
        except BaseException as other:note("full_original_archive",other)
    passed=primary is None and not errors and gate is not None and archive is not None
    receipt={"schema":"natural400.ranged-generate-score.outer-receipt.v3","status":"PASSED" if passed else "FAILED",
        "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
        "input_binding_sha256":args.inputs_sha256,"normal_job_before":job,
        "normal_job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "primary_error":primary,"finalization_errors":errors,"archive":archive,
        "automatic_retry":False,"normal_exit0_complete_durable_required_separately":True}
    try:write(root/"RECEIPT.json",canonical(receipt))
    except BaseException as other:
        note("receipt",other);passed=False
    print(canonical({"status":"PASSED" if passed else "FAILED","source_manifest":args.source_manifest,
                     "original_archive":archive,"normal_job":job}).decode(),end="",flush=True)
    return 0 if passed else 1

if __name__=="__main__":raise SystemExit(main())
