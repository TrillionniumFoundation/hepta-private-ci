"""Owned public subprocess accounting; a lost owner/result is never a success."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
digest=lambda b:hashlib.sha256(b).hexdigest()

def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(raw),sha256=digest(raw))

def bound(command,log_path,cpu,wall,cleanup=30,file_limit=1<<30):
    """One leader/group, sole wait4 reaper, complete log; no process retry."""
    if cpu<=0 or wall<=0:raise ValueError("no original budget remains")
    start=time.monotonic();pid=None;status=None;usage=None;error=None;timed_out=False
    def child_limit():
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU,(max(1,math.ceil(cpu)),max(2,math.ceil(cpu)+30)))
        resource.setrlimit(resource.RLIMIT_FSIZE,(file_limit,file_limit))
    with Path(log_path).open("xb") as stream:
        proc=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limit)
        pid=proc.pid
        try:
            while True:
                waited,observed_status,observed_usage=os.wait4(pid,os.WNOHANG)
                if waited:
                    status,usage=observed_status,observed_usage;break
                if time.monotonic()-start>=wall:
                    timed_out=True;os.killpg(pid,signal.SIGKILL);break
                time.sleep(.02)
        except BaseException as exc:
            error=type(exc).__name__
            try:os.killpg(pid,signal.SIGKILL)
            except ProcessLookupError:pass
        if usage is None:
            until=time.monotonic()+cleanup
            while time.monotonic()<until:
                waited,observed_status,observed_usage=os.wait4(pid,os.WNOHANG)
                if waited:
                    status,usage=observed_status,observed_usage;break
                time.sleep(.02)
        if usage is not None:proc.returncode=os.waitstatus_to_exitcode(status)
        group_clean=True
        try:os.killpg(pid,signal.SIGKILL)
        except ProcessLookupError:pass
        else:
            until=time.monotonic()+cleanup
            while True:
                try:os.killpg(pid,0)
                except ProcessLookupError:break
                if time.monotonic()>=until:group_clean=False;break
                time.sleep(.02)
        stream.flush();os.fsync(stream.fileno())
    raw=Path(log_path).read_bytes()
    return dict(command=command,reaped=usage is not None,returncode=proc.returncode,
        cleanup_confirmed=group_clean,timeout=timed_out,error=error,
        complete_wait4_cpu_seconds=None if usage is None else usage.ru_utime+usage.ru_stime,
        max_rss_kib=None if usage is None else usage.ru_maxrss,wall_seconds=time.monotonic()-start,
        log=dict(bytes=len(raw),sha256=digest(raw)))

def verify():
    raw=(HERE/"PROTOCOL.json").read_bytes();p=json.loads(raw)
    if p["status"]!="FROZEN_ONE_PUBLIC_REPLAY":raise ValueError("DRAFT cannot launch")
    for name,expected in p["source_files"].items():
        if digest((HERE/name).read_bytes())!=expected:raise ValueError("source: "+name)
    return p,digest(raw)

def main():
    p,pin=verify()
    if os.environ.get("GITHUB_RUN_ATTEMPT")!="1":raise ValueError("automatic or manual rerun forbidden")
    out=Path(sys.argv[1]);out.mkdir(mode=0o700,exist_ok=False)
    write(out/"CLAIM.json",dict(protocol_sha256=pin,run_id=os.environ.get("GITHUB_RUN_ID"),
        source_commit=os.environ.get("GITHUB_SHA"),source_bound_before_fork=True,retries=0))
    result=bound([sys.executable,str(HERE/"run_replay.py"),pin,str(out),str(out/"input")],
        out/"SCIENTIFIC_STDOUT.log",p["limits"]["science_cpu_seconds"],p["limits"]["science_wall_seconds"],
        p["limits"]["cleanup_wall_seconds"],p["limits"]["file_bytes"])
    science=None
    if (out/"RESULT.json").exists():
        raw=(out/"RESULT.json").read_bytes()
        result["scientific_result_identity"]=dict(bytes=len(raw),sha256=digest(raw))
        try:science=json.loads(raw)
        except Exception:result["scientific_result_decode_error"]=True
    result["complete"]=bool(result["reaped"] and result["cleanup_confirmed"] and not result["timeout"]
        and result["returncode"]==0 and result["error"] is None and science and science.get("complete")
        and result["complete_wait4_cpu_seconds"]<=p["limits"]["science_cpu_seconds"])
    result["protocol_sha256"]=pin
    result["process_terminal_known"]=bool(result["reaped"] and result["cleanup_confirmed"])
    result["no_retry"]=True
    # Inputs remain in the ephemeral runner; public outputs contain full logits and hashes, not a republished checkpoint.
    manifest=[]
    for f in sorted(out.iterdir()):
        if f.is_file():
            raw=f.read_bytes();manifest.append(dict(name=f.name,bytes=len(raw),sha256=digest(raw)))
    result["complete_output_members"]=manifest
    result["result_file_bytes"]=sum(row["bytes"] for row in manifest)
    if result["result_file_bytes"]>p["limits"]["public_result_archive_bytes"]:
        result["complete"]=False;result["quota_error"]="result cap"
    write(out/"OWNER_RESULT.json",result)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    if not result["complete"]:raise SystemExit(1)

if __name__=="__main__":main()
