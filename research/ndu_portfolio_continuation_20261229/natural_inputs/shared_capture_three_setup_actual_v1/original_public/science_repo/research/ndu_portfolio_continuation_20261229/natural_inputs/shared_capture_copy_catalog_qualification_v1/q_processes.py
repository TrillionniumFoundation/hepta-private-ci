"""Bounded fresh children; whole-tree subreaper remains external, no native retry."""
import os,subprocess,sys,time
from pathlib import Path
from .q_io import read,write,decoded,identity,canonical,bound_time

def launch(entry,arguments,name,output,deadline,timeout):
    output=Path(output);bound_time(deadline)
    process=None;streams=[];primary=None;started=time.perf_counter()
    receipt=dict(name=name,argv=[sys.executable,"-B",str(entry),*arguments],
        spawn_attempted=False,pid=None,returncode=None,timed_out=False,
        separate_session=False,whole_tree_cleanup_is_external=True,retention_errors=[])
    try:
        for suffix in ("stdout","stderr"):
            streams.append((suffix,open(output/(name+"."+suffix+".log"),"xb")))
        receipt["spawn_attempted"]=True
        process=subprocess.Popen(receipt["argv"],stdout=streams[0][1],stderr=streams[1][1],
            start_new_session=False,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
        receipt["pid"]=process.pid
        receipt["returncode"]=process.wait(timeout=max(.001,min(timeout,deadline-time.monotonic())))
        return receipt
    except BaseException as error:
        primary=error;receipt["timed_out"]=isinstance(error,subprocess.TimeoutExpired)
        receipt.update(error_type=type(error).__name__,error=str(error)[:1024])
        if process is not None:
            for label,fn in (("kill",lambda:process.kill() if process.poll() is None else None),
                             ("reap",lambda:process.wait(timeout=5))):
                try:fn()
                except BaseException as secondary:receipt["retention_errors"].append(label+":"+type(secondary).__name__)
            receipt["returncode"]=process.returncode
        raise
    finally:
        first=None
        for suffix,stream in streams:
            for label,fn in (("flush",stream.flush),("fsync",lambda s=stream:os.fsync(s.fileno())),("close",stream.close)):
                try:fn()
                except BaseException as secondary:
                    receipt["retention_errors"].append(suffix+"."+label+":"+type(secondary).__name__)
                    first=first or secondary
            try:receipt[suffix]=identity(read(output/(name+"."+suffix+".log"),maximum=262144,empty=True))
            except BaseException as secondary:
                receipt["retention_errors"].append(suffix+".identity:"+type(secondary).__name__)
                first=first or secondary
        receipt["elapsed_seconds"]=time.perf_counter()-started
        try:write(output/(name+".receipt.json"),receipt)
        except BaseException as secondary:first=first or secondary
        if primary is None and first is not None:raise first

def child_arguments(args,mode,output):
    return ["--mode",mode,"--repo",str(args.repo),"--source-freeze",str(args.source_freeze),
        "--freeze-sha256",args.freeze_sha256,"--output",str(output)]

def recovery(args,inputs,output,bear,deadline):
    where=Path(output)/"recovery";where.mkdir(mode=0o700)
    entry=Path(__file__).with_name("qualify_copy.py")
    crash=launch(entry,child_arguments(args,"crash",where)+[
        "--inputs",str(inputs.root),"--inputs-sha256",args.inputs_sha256],"crash",where,deadline,150)
    if crash["returncode"]!=77:raise ValueError("actual slot1 post-commit exit77")
    first=decoded(read(where/"COMMITTED_EXIT_77.json"))
    if (first["exit_code"],first["db_slot"],first["local_slot"])!=(77,2,1):
        raise ValueError("DB slot2 and unreturned local slot1")
    fresh=where/"fresh_inputs";fresh.mkdir(mode=0o700);(fresh/"model_assets").mkdir(mode=0o700)
    files={}
    names=("POLICY_MANIFEST.json",*["model_assets/"+p.name for p in sorted(
        (inputs.root/"policy"/"model_assets").iterdir())])
    for name in names:files[name]=write(fresh/name,inputs.load("policy/"+name),raw=True)
    meta={k:inputs.manifest[k] for k in ("model_family_generation","bank_canonical_digest")}
    meta["bank_pin"]=inputs.pin_for("train_bank.json")
    config=dict(schema="hepta.copy-catalog-fresh-config.v1",
        policy_manifest_sha256=inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],
        metadata=meta,raw_files_provided=False,native_binary_provided=False,train_bank_provided=False,
        files=files,expected_slot1_commit=identity(read(where/"COMMITTED_EXIT_77.json")))
    pin=write(where/"RESUME_CONFIG.json",config)
    extra=["--resume-inputs",str(fresh),"--resume-config",str(where/"RESUME_CONFIG.json"),
           "--resume-config-sha256",pin["sha256"]]
    middle=launch(entry,child_arguments(args,"resume_cleanup",where)+extra,
                  "resume_cleanup",where,deadline,90)
    if middle["returncode"]!=78:raise ValueError("actual cleanup post-commit exit78")
    second=decoded(read(where/"COMMITTED_EXIT_78.json"))
    if (second["db_phase"],second["local_phase"],second["db_slot"],second["local_slot"])!=("CLEANED","READY",8,8):
        raise ValueError("cleanup committed before local return")
    last=launch(entry,child_arguments(args,"resume_close",where)+extra,"resume_close",where,deadline,60)
    if last["returncode"]!=0:raise ValueError("second fresh close failed")
    result=decoded(read(where/"RESULT.json"));gate=decoded(read(where/"RESUME_CLOSE_GATE.json"))
    keys=("selected_key","selected_plan","law","catalog_generation_intervals_f64_bits",
          "selected_generation_interval_f64_bits","native_completed_work","setup_fee_ticks")
    equal={k:result["value"][k]==bear["value"][k] for k in keys}
    equal.update(outputs=result["output"]==bear["output"],physical=result["actual_physical"]==bear["actual_physical"],
        costs=result["stage_fee_ticks"]==bear["stage_fee_ticks"],
        remaining=result["owner_run"]["remaining"]==bear["owner_run"]["remaining"],
        operations=result["owner_run"]["used_operations"]==bear["owner_run"]["used_operations"])
    pids=[crash["pid"],middle["pid"],last["pid"]]
    epochs={k:v["epoch"] for k,v in result["final_frontiers"].items()}
    copy=decoded(read(where/"RESUME_COPY_READOUT.json"))["copy_slot1"]
    before_close=second["owner"]["run"]
    report=dict(schema="hepta.copy-catalog-double-recovery.v1",passed=False,checks=equal,
        crash_pid=pids[0],resume_cleanup_pid=pids[1],resume_close_pid=pids[2],
        three_distinct_processes=len(set(pids))==3,final_epochs=epochs,
        first_resume_raw_calls=second["bank_raw_attempts"],first_resume_native_calls=0,
        first_resume_physical=second["local_physical"],second_resume_raw_calls=gate["raw_reads"],
        second_resume_native_calls=gate["native_calls"],second_resume_physical=gate["suffix_physical"],
        copy_slot1_actual=copy,coverage_complete=copy["covered"],
        before_close_operations=before_close["used_operations"],
        final_operations=result["owner_run"]["used_operations"],
        native_calls=len(first["value"]["native_evidence"]),physical=result["actual_physical"],
        logical_output_bytes=result["logical_output_bytes"],result=identity(read(where/"RESULT.json")),
        root_directory="recovery",no_native_replanning=True,raw_input_paths_not_supplied=True)
    report["passed"]=(gate.get("passed") is True and all(equal.values()) and report["three_distinct_processes"]
        and set(epochs)=={"controller","decision","image","video"} and set(epochs.values())=={2}
        and report["first_resume_raw_calls"]==report["second_resume_raw_calls"]==0
        and result["owner_run"]["used_operations"]==before_close["used_operations"]+1
        and all(v==0 for v in report["second_resume_physical"].values()))
    write(where/"RECOVERY_COMPARISON.json",report)
    if not report["passed"]:raise ValueError("actual two-fence recovered semantic path")
    return report
