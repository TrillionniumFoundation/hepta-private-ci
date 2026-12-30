"""Bounded fresh children; whole-tree subreaper remains external, no native retry."""
import os,subprocess,sys,time
from pathlib import Path
from .tq_io import read,write,decoded,identity,canonical,bound_time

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


def recovery(args,inputs,output,ordinary,deadline):
    where=Path(output)/"recovery";where.mkdir(mode=0o700)
    entry=Path(__file__).with_name("qualify_three.py")
    started=time.perf_counter()
    crash=launch(entry,child_arguments(args,"crash",where)+[
        "--inputs",str(inputs.root),"--inputs-sha256",args.inputs_sha256],
        "crash",where,deadline,90)
    if crash["returncode"]!=79:raise ValueError("actual post-slot1 commit exit79")
    first=decoded(read(where/"COMMITTED_EXIT_79.json"))
    if (first["exit_code"],first["db_slot"],first["local_slot"])!=(79,2,1):
        raise ValueError("actual DB/local split at fixed slot1")
    fresh=where/"fresh_inputs";fresh.mkdir(mode=0o700);(fresh/"model_assets").mkdir(mode=0o700)
    files={}
    names=("POLICY_MANIFEST.json",*["model_assets/"+p.name for p in sorted(
        (inputs.root/"policy"/"model_assets").iterdir())])
    for name in names:files[name]=write(fresh/name,inputs.load("policy/"+name),raw=True)
    metadata={k:inputs.manifest[k] for k in ("model_family_generation","bank_canonical_digest")}
    metadata["bank_pin"]=inputs.pin_for("train_bank.json")
    config=dict(schema="hepta.copy-three-fresh-config.v1",
        policy_manifest_sha256=inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],
        metadata=metadata,raw_files_provided=False,native_binary_provided=False,train_bank_provided=False,
        files=files,expected_commit=identity(read(where/"COMMITTED_EXIT_79.json")))
    pin=write(where/"RESUME_CONFIG.json",config)
    extra=["--resume-inputs",str(fresh),"--resume-config",str(where/"RESUME_CONFIG.json"),
           "--resume-config-sha256",pin["sha256"]]
    resumed=launch(entry,child_arguments(args,"resume",where)+extra,"resume",where,deadline,60)
    if resumed["returncode"]!=0:raise ValueError("sole fresh successor failed")
    result=decoded(read(where/"RESULT.json"));gate=decoded(read(where/"FRESH_GATE.json"))
    keys=("selected_key","selected_plan","law","retained_keys","native_completed_work","setup_fee_ticks",
        "catalog_generation_intervals_f64_bits","selected_generation_interval_f64_bits","route")
    checks={k:result["value"][k]==ordinary["value"][k] for k in keys}
    checks.update(outputs=result["output"]==ordinary["output"],
        physical=result["actual_physical"]==ordinary["actual_physical"],
        fees=result["stage_fee_ticks"]==ordinary["stage_fee_ticks"],
        owner_remaining=result["owner_run"]["remaining"]==ordinary["owner_run"]["remaining"],
        owner_operations=result["owner_run"]["used_operations"]==ordinary["owner_run"]["used_operations"])
    epochs={k:r["epoch"] for k,r in result["final_frontiers"].items()}
    report=dict(schema="hepta.copy-three-recovery.v1",passed=False,checks=checks,
        crash_pid=crash["pid"],fresh_pid=resumed["pid"],epochs=epochs,
        first_boundary=identity(read(where/"COMMITTED_EXIT_79.json")),
        fresh_gate=identity(read(where/"FRESH_GATE.json")),result=identity(read(where/"RESULT.json")),
        actual_complete_trajectory=result["actual_physical"],
        fresh_native_calls=gate["native_calls"],fresh_raw_attempts=gate["raw_attempts"],
        prefix_native_invocations=len(first["value"]["native_evidence"]),
        process_receipts=[identity(read(where/"crash.receipt.json")),identity(read(where/"resume.receipt.json"))],
        host_recovery_supervisor_seconds=time.perf_counter()-started,
        fresh_result_host_seconds_are_fragment_only=True,raw_native_bank_absent_in_fresh=True,
        directory="recovery")
    report["passed"]=(all(checks.values()) and gate["passed"] is True
        and crash["pid"]!=resumed["pid"] and set(epochs)=={"controller","image","video"}
        and set(epochs.values())=={1} and gate["native_calls"]==gate["raw_attempts"]==0)
    write(Path(output)/"RECOVERY_REVIEW.json",report)
    if not report["passed"]:raise ValueError("same-task complete recovery projection")
    return result,report
