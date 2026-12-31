"""Bounded fresh children; the approved external subreaper owns whole-tree cleanup."""
import os
from pathlib import Path
import subprocess
import sys
import time

from .qualification_io import canonical, decoded, identity, read, write, bound_time

def launch(entry, arguments, name, output, deadline, timeout):
    output=Path(output);bound_time(deadline)
    process=None;stdout=stderr=b"";primary=None;started=time.perf_counter()
    receipt=dict(name=name,argv=[sys.executable,"-B",str(entry),*arguments],
        spawn_attempted=False,pid=None,returncode=None,timed_out=False,
        separate_session=False,whole_tree_cleanup_is_external=True,retention_errors=[])
    try:
        receipt["spawn_attempted"]=True
        process=subprocess.Popen(receipt["argv"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            start_new_session=False,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
        receipt["pid"]=process.pid
        stdout,stderr=process.communicate(timeout=max(.001,min(timeout,deadline-time.monotonic())))
        receipt["returncode"]=process.returncode
        if len(stdout)>262144 or len(stderr)>262144:raise ValueError("bounded scientific child logs")
        return receipt
    except BaseException as error:
        primary=error;receipt["timed_out"]=isinstance(error,subprocess.TimeoutExpired)
        receipt.update(error_type=type(error).__name__,error=str(error)[:1024])
        if process is not None and process.poll() is None:process.kill()
        if process is not None:
            try:
                stdout,stderr=process.communicate(timeout=5);receipt["returncode"]=process.returncode
            except BaseException as inner:receipt["retention_errors"].append("child reap:"+type(inner).__name__)
        raise
    finally:
        first=None
        for filename,raw in ((name+".stdout.log",stdout),(name+".stderr.log",stderr)):
            try:receipt[filename]=write(output/filename,raw,raw=True,maximum=max(262144,len(raw)))
            except BaseException as inner:
                receipt["retention_errors"].append(filename+":"+type(inner).__name__);first=first or inner
        receipt["elapsed_seconds"]=time.perf_counter()-started
        try:write(output/(name+".receipt.json"),receipt)
        except BaseException as inner:first=first or inner
        if primary is None and first is not None:raise first

def child_arguments(args,mode,output):
    return ["--mode",mode,"--repo",str(args.repo),"--source-freeze",str(args.source_freeze),
        "--freeze-sha256",args.freeze_sha256,"--output",str(output)]

def recovery(args,inputs,output,bear,deadline):
    output=Path(output);where=output/"recovery";where.mkdir(mode=0o700)
    entry=Path(__file__).with_name("qualify_selector.py")
    argv=child_arguments(args,"crash",where)+["--inputs",str(inputs.root),
        "--inputs-sha256",args.inputs_sha256]
    crash=launch(entry,argv,"crash",where,deadline,105)
    if crash["returncode"]!=77:raise ValueError("one original commit-window exit77 required")
    committed=decoded(read(where/"COMMITTED_EXIT.json"))
    if committed["exit_code"]!=77 or committed["db_slot"]!=1 or committed["local_slot"]!=0:
        raise ValueError("real DB first-slot commit crosslink")
    fresh=where/"fresh_inputs";fresh.mkdir(mode=0o700)
    (fresh/"model_assets").mkdir(mode=0o700)
    copied={}
    for name in ("POLICY_MANIFEST.json",*[ "model_assets/"+p.name for p in
                                           sorted((inputs.root/"policy"/"model_assets").iterdir())]):
        relative="policy/"+name
        raw=inputs.load(relative)
        copied[name]=write(fresh/name,raw,raw=True)
    config=dict(schema="hepta.conditional-selector-fresh-config.v1",
        policy_manifest_sha256=inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"],
        metadata={k:inputs.manifest[k] for k in ("model_family_generation","bank_canonical_digest")},
        raw_files_provided=False,native_binary_provided=False,train_bank_provided=False,
        files=copied,expected_commit=identity(read(where/"COMMITTED_EXIT.json")))
    pin=write(where/"RESUME_CONFIG.json",config)
    argv=child_arguments(args,"resume",where)+["--resume-inputs",str(fresh),
        "--resume-config",str(where/"RESUME_CONFIG.json"),"--resume-config-sha256",pin["sha256"]]
    resumed=launch(entry,argv,"resume",where,deadline,90)
    if resumed["returncode"]!=0:raise ValueError("fresh committed suffix failed")
    result=decoded(read(where/"RESULT.json"));gate=decoded(read(where/"RESUME_GATE.json"))
    pairs=("selected_key","selected_plan","law","catalog_generation_intervals_f64_bits",
        "selected_generation_interval_f64_bits","native_completed_work","setup_fee_ticks")
    equal={k:result["value"][k]==bear["value"][k] for k in pairs}
    equal.update(outputs=result["output"]==bear["output"],physical=result["actual_physical"]==bear["actual_physical"],
        costs=result["stage_fee_ticks"]==bear["stage_fee_ticks"],
        remaining=result["owner_run"]["remaining"]==bear["owner_run"]["remaining"],
        operations=result["owner_run"]["used_operations"]==bear["owner_run"]["used_operations"])
    report=dict(schema="hepta.conditional-selector-recovery-comparison.v1",
        passed=gate.get("passed") is True and all(equal.values()),checks=equal,
        crash_pid=crash["pid"],resume_pid=resumed["pid"],fresh_process=crash["pid"]!=resumed["pid"],
        whole_resume_raw_calls=0,whole_resume_native_calls=0,
        resumed_learned_work_is_recorded_not_assumed_zero=True,
        native_calls=len(committed["value"]["native_evidence"]),
        physical=result["actual_physical"],result=identity(read(where/"RESULT.json")),
        root_directory="recovery",zero_free_reexecution=True)
    write(where/"RECOVERY_COMPARISON.json",report)
    if not report["passed"] or not report["fresh_process"]:raise ValueError("recovered exact semantic trajectory")
    return report
