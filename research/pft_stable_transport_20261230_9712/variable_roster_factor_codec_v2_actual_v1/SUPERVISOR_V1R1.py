"""One owned, bounded V2 qualification; immutable source staging and full child output."""
import hashlib, json, os, resource, signal, stat, subprocess, sys, time
from pathlib import Path
BUNDLE_SHA = "76568e472d65471bb847b118e607715e27f89c3cbff05afcefeff986577f7ccb"
PINS = {"source/codec_v2_contract.py":{"bytes":8685,"sha256":"7025b2908586bea27671d5d5bf465aad25afda56e199f5b4856e5ddcea0822ad"},"source/codec_v2_exact.py":{"bytes":5651,"sha256":"bc1e262c349c947524a11a1a9b32b46e51102e1233003581b38d9fadae78a867"},"source/codec_v2.py":{"bytes":12807,"sha256":"53b5246ff8adbbc85c58cf8ce94078a8a11a7834fde4049d47b41c1f1ce6716d"},"source/codec_v2_gate.py":{"bytes":3391,"sha256":"6a602822cfe7453aaccc17c967d85f01e02b94520d9bb60f1e9a6c89f37de727"},"source/qualify_codec_v2.py":{"bytes":22771,"sha256":"e22a606b6415bc1958b3fecb5e7d015a88fbc259ca7c1f6fa0f82623eeb726fb"},"source/run_qualification.py":{"bytes":282,"sha256":"f3f6ce7fc9397a1d881515741a82c65ca4023be7ee44cd0912fb3cdf63d8bef2"},"input/LEGACY_INPUT_ORIGINAL.json":{"bytes":11398,"sha256":"111cb64df028daebe66f806dd6ada6d8663d065dbbc216c14fee77aa716427d8"},"API_AND_BOUNDS_V2_ZH.md":{"bytes":9191,"sha256":"85ead880926e5dbb6b4788f408f6902ecbc7a159789cca63f59f0fb05f2b9294"},"QUALIFICATION_PROTOCOL_V2_ZH.md":{"bytes":8160,"sha256":"f2b2f3fd2bed22ed3541e7646e5f8cbb96ee098fbb61fc7460c251e999ab2c50"},"ALGORITHM_SOURCE_FREEZE_V2.json":{"bytes":808,"sha256":"7f0ce28a98df436efaaeff7e15fe2c10eb4f416b1465f415cf6d799f43e800a2"},"PREPARATION_STATUS_V2.json":{"bytes":3798,"sha256":"65c33cfc5d92ec63b66662f5dea7d5160d6d5388c6cafd8b90b902f44070fca1"},"SOURCE_FREEZE_V2.json":{"bytes":2134,"sha256":"2f187ae5f5f1e8bfdff59526fa2a1df181256b2f7dfa8dc4dd3f1f6b23391c3b"}}

ROOT = Path("/home/qian-qi/pft971240-codec-v2-qualification-v1")
BUNDLE_BYTES = 93188
BUNDLE_CAP = 131072
STDOUT_CAP = 1048576
STDERR_CAP = 65536
CHILD_WALL = 40
CLEANUP_WALL = 5
META_CAP = 65536

def require(ok, code):
    if not ok:
        raise RuntimeError(code)

def identity(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def canonical(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def save(path, raw):
    with path.open("xb") as f:
        n=f.write(raw)
        require(n==len(raw),"SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    return identity(raw)

def read_same(path, pin):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_size==pin["bytes"],"SOURCE_TYPE_SIZE")
        raw=os.read(fd,pin["bytes"]+1)
        b=os.fstat(fd)
        fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        require(fields(a)==fields(b) and identity(raw)==pin,"SOURCE_IDENTITY")
        return identity(raw)
    finally:
        os.close(fd)

def fault(out, stage, exc):
    out["errors"].append({"stage":stage,"type":type(exc).__name__,"message":str(exc)[:512]})

def retain_partial(out, stdout, stderr, exc):
    values=(getattr(exc,"output",None),getattr(exc,"stderr",None))
    out.setdefault("partial_observations",[]).append({
        "stdout":identity(values[0]) if type(values[0]) is bytes else None,
        "stderr":identity(values[1]) if type(values[1]) is bytes else None})
    selected=[]
    for old,new in zip((stdout,stderr),values):
        if new is None:
            selected.append(old);continue
        require(type(new) is bytes,"PARTIAL_BYTES_TYPE")
        if len(new)>=len(old):
            require(new.startswith(old),"PARTIAL_PREFIX_INCONSISTENCY")
            selected.append(new)
        else:
            require(old.startswith(new),"PARTIAL_PREFIX_INCONSISTENCY")
            selected.append(old)
    return tuple(selected)

def main():
    os.umask(0o077)
    begin=time.monotonic()
    children0=resource.getrusage(resource.RUSAGE_CHILDREN)
    out={"schema":"pft.codec-v2.qualification.supervisor.v1","status":"entered",
         "completed":False,"errors":[],"owned_directory_created":False,
         "child_launch_attempted":False,"child_handle_returned":False,
         "child_pid":None,"child_exit_code":None,"child_termination_confirmed":False,
         "terminal_unknown":False,"timed_out":False,"whole_child_cost":None,
         "child_stdout_complete":False,"child_stderr_complete":False,
         "child_source_executions":0,"source_before":{},"source_after":{},
         "requested_limits":{"cpu_soft_seconds":20,"cpu_hard_seconds":25,
             "address_space_bytes":536870912,"affinity_count":1,"wall_seconds":40,
             "cleanup_seconds":5,"stdout_admission_bytes":STDOUT_CAP,
             "stderr_admission_bytes":STDERR_CAP},
         "automatic_retry":False,"model_calls":0,
         "cost_scope":"Single qualification child; parent snapshot precedes final receipt and stdout. H controller whole process cost not inferred."}
    proc=None
    stdout=stderr=b""
    pipe_r=pipe_w=None
    child0=None
    own=False
    try:
        require(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.platform.startswith("linux"),"OUTER_FLAGS")
        bundle_raw=sys.stdin.buffer.read(BUNDLE_CAP+1)
        require(len(bundle_raw)==BUNDLE_BYTES and hashlib.sha256(bundle_raw).hexdigest()==BUNDLE_SHA,"BUNDLE_IDENTITY")
        bundle=json.loads(bundle_raw)
        require(set(bundle)=={"schema","files"} and bundle["schema"]=="pft.codec-v2.qualification.bundle.v1","BUNDLE_SCHEMA")
        require(type(bundle["files"]) is dict and set(bundle["files"])==set(PINS),"FILE_ROSTER")
        ROOT.mkdir(mode=0o700,parents=False,exist_ok=False)
        own=True; out["owned_directory_created"]=True
        for rel,pin in sorted(PINS.items()):
            require(type(bundle["files"][rel]) is str,"FILE_TEXT_TYPE")
            raw=bundle["files"][rel].encode("utf-8")
            require(identity(raw)==pin,"BUNDLE_FILE_IDENTITY")
            path=ROOT/rel
            path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            save(path,raw)
            out["source_before"][rel]=read_same(path,pin)
        legacy=bundle["files"]["input/LEGACY_INPUT_ORIGINAL.json"].encode("ascii")
        require(len(legacy)==11398,"FIXED_LEGACY_BYTES")
        chosen=min(os.sched_getaffinity(0))
        pipe_r,pipe_w=os.pipe()
        def child_limits():
            os.sched_setaffinity(0,{chosen})
            resource.setrlimit(resource.RLIMIT_CPU,(20,25))
            resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            if os.nice(0)<10: os.nice(10-os.nice(0))
            actual={"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "address_space":list(resource.getrlimit(resource.RLIMIT_AS)),
                    "affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0)}
            raw=canonical(actual)
            require(os.write(pipe_w,raw)==len(raw),"LIMIT_PIPE_WRITE")
            os.close(pipe_w)
        command=["/usr/bin/python3","-I","-B",str(ROOT/"source/run_qualification.py")]
        out["argv"]=command
        out["child_launch_attempted"]=True
        child0=time.monotonic()
        proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,cwd=ROOT/"source",preexec_fn=child_limits,
            pass_fds=(pipe_w,),start_new_session=True,close_fds=True)
        out["child_handle_returned"]=True;out["child_pid"]=proc.pid
        out["child_source_executions"]=1
        os.close(pipe_w);pipe_w=None
        try:
            stdout,stderr=proc.communicate(input=legacy,timeout=CHILD_WALL)
        except subprocess.TimeoutExpired as exc:
            out["timed_out"]=True
            stdout,stderr=retain_partial(out,stdout,stderr,exc)
            raise TimeoutError("CHILD_WALL_CAP")
        elapsed=time.monotonic()-child0
        out["child_wall_to_terminal_observation_seconds"]=elapsed
        out["child_termination_confirmed"]=proc.returncode is not None
        out["child_exit_code"]=proc.returncode
        out["child_stdout_complete"]=out["child_stderr_complete"]=True
        limit_raw=os.read(pipe_r,4096)
        out["applied_limits"]=json.loads(limit_raw)
        require(out["applied_limits"]["cpu"]==[20,25] and
            out["applied_limits"]["address_space"]==[536870912,536870912] and
            out["applied_limits"]["affinity"]==[chosen] and out["applied_limits"]["nice"]>=10,
            "LIMITS_READBACK")
        require(not out["timed_out"] and elapsed<=CHILD_WALL,"CHILD_WALL_ADMISSION")
        require(len(stdout)<=STDOUT_CAP and len(stderr)<=STDERR_CAP,"CHILD_OUTPUT_ADMISSION")
        result=json.loads(stdout)
        out["child_result_summary"]={key:result.get(key) for key in
            ("schema","status","public_calls_attempted","api_returned","expected_rejections",
             "validated_cases","aggregate_major_attempted","model_calls","gate_queries","old_V1_calls")}
        require(proc.returncode==0 and result.get("status")=="passed" and
            result.get("public_calls_attempted")==46 and result.get("api_returned")==12 and
            result.get("expected_rejections")==34 and result.get("validated_cases")==46,
            "QUALIFICATION_TERMINAL")
    except BaseException as exc:
        fault(out,"run",exc)
    finally:
        if proc is not None and proc.returncode is None:
            cleanup0=time.monotonic()
            cleanup_deadline=cleanup0+CLEANUP_WALL
            out["cleanup"]={"attempted":True,"budget_seconds":CLEANUP_WALL,
                            "communicate_calls":0,"deadline_exceeded":False}
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            except BaseException as exc:
                fault(out,"kill_owned_group",exc)
            try:
                remaining=cleanup_deadline-time.monotonic()
                require(remaining>0,"CLEANUP_DEADLINE_BEFORE_REAP")
                out["cleanup"]["communicate_calls"]=1
                stdout,stderr=proc.communicate(timeout=remaining)
                out["child_termination_confirmed"]=proc.returncode is not None
                out["child_exit_code"]=proc.returncode
                out["child_stdout_complete"]=out["child_stderr_complete"]=True
                out["child_wall_to_terminal_observation_seconds"]=time.monotonic()-child0
                require(time.monotonic()<=cleanup_deadline,"CLEANUP_TERMINAL_OBSERVED_LATE")
            except subprocess.TimeoutExpired as exc:
                stdout,stderr=retain_partial(out,stdout,stderr,exc)
                fault(out,"bounded_reap",exc)
            except BaseException as exc:
                fault(out,"bounded_reap",exc)
            out["cleanup"]["wall_seconds"]=time.monotonic()-cleanup0
            out["cleanup"]["deadline_exceeded"]=time.monotonic()>cleanup_deadline
        out["terminal_unknown"]=(out["child_launch_attempted"] and
            (not out["child_handle_returned"] or not out["child_termination_confirmed"]))
        for fd in (pipe_r,pipe_w):
            if fd is not None:
                try: os.close(fd)
                except OSError as exc: fault(out,"close_pipe",exc)
        if own:
            for rel,pin in sorted(PINS.items()):
                try: out["source_after"][rel]=read_same(ROOT/rel,pin)
                except BaseException as exc: fault(out,"source_after:"+rel,exc)
            try:
                require(out["source_before"]==out["source_after"] and len(out["source_after"])==12,"ALL_SOURCES_UNCHANGED")
            except BaseException as exc: fault(out,"source_roster_after",exc)
            for name,data,cap,complete in (
                ("CHILD_STDOUT.json",stdout,STDOUT_CAP,out["child_stdout_complete"]),
                ("CHILD_STDERR.txt",stderr,STDERR_CAP,out["child_stderr_complete"])):
                try:
                    # Preserve an observed overshoot within the outer retention cap, then reject it.
                    require(len(data)<=2*STDOUT_CAP,"OUTER_RETENTION_CAP")
                    pin=save(ROOT/name,data)
                    out[name]={"path":str(ROOT/name),**pin,"complete":complete,
                               "within_child_output_admission":len(data)<=cap}
                    if len(data)>cap: raise RuntimeError("CHILD_OUTPUT_ADMISSION_OVERSHOOT_RETAINED")
                except BaseException as exc: fault(out,"artifact:"+name,exc)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        if out["child_handle_returned"] and out["child_termination_confirmed"]:
            out["whole_child_cost"]={"user_seconds":after.ru_utime-children0.ru_utime,
                "system_seconds":after.ru_stime-children0.ru_stime,"peak_rss_kib":after.ru_maxrss,
                "scope":"Exactly one child, reaped, including interpreter startup and final child output."}
        elif not out["child_launch_attempted"]:
            out["whole_child_cost"]={"user_seconds":0,"system_seconds":0,"peak_rss_kib":0,
                                    "scope":"Child launch was not attempted."}
        u=resource.getrusage(resource.RUSAGE_SELF)
        out["parent_snapshot"]={"user_seconds":u.ru_utime,"system_seconds":u.ru_stime,
            "peak_rss_kib":u.ru_maxrss,"wall_seconds":time.monotonic()-begin}
        out["completed"]=(not out["errors"] and out["child_termination_confirmed"] and
            out["child_exit_code"]==0 and not out["terminal_unknown"] and not out["timed_out"] and
            out["child_stdout_complete"] and out["child_stderr_complete"])
        out["status"]="completed" if out["completed"] else ("terminal_unknown" if out["terminal_unknown"] else "failed")
        raw=canonical(out)
        require(len(raw)<=META_CAP,"OUTER_METADATA_CAP")
        if own:
            try:
                pin=save(ROOT/"OUTER_RECEIPT.json",raw)
                brief={"schema":out["schema"],"status":out["status"],"completed":out["completed"],
                       "root":str(ROOT),"receipt":pin,"stdout":out.get("CHILD_STDOUT.json"),
                       "stderr":out.get("CHILD_STDERR.txt"),"terminal_unknown":out["terminal_unknown"]}
            except BaseException as exc:
                fault(out,"outer_receipt_save",exc)
                out["completed"]=False;out["status"]="failed_receipt_publication"
                brief=out
        else:
            brief=out
        emitted=canonical(brief)
        require(len(emitted)<=META_CAP,"OUTER_STDOUT_CAP")
        require(sys.stdout.buffer.write(emitted)==len(emitted),"OUTER_STDOUT_SHORT_WRITE")
        sys.stdout.buffer.flush()
    return 0 if out["completed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
