"""External wait4 observation of the one fixed-GD32 owner; never retries or infers cleanup."""
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import time

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if len(raw)>1<<20:raise ValueError("bounded external record")
    with path.open("xb") as f:
        if f.write(raw)!=len(raw):raise OSError("short external record")
        f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def main():
    start=time.monotonic()
    request_path,request_sha,output_path=sys.argv[1:]
    raw=Path(request_path).read_bytes()
    if pin(raw)["sha256"]!=request_sha:raise ValueError("original request bytes")
    request=json.loads(raw);source=Path(request["source_root"]).resolve(strict=True)
    protocol_raw=(source/"PROTOCOL.json").read_bytes()
    if pin(protocol_raw)["sha256"]!=request["protocol_sha256"]:raise ValueError("original protocol")
    p=json.loads(protocol_raw)
    if p["status"]!="FROZEN_FOR_ONE_FIXED_GD32_QUALITY_REPLAY" or request["study_identity"]!="wsp-fixed-gd32-quality-4cbd-v1":
        raise ValueError("no DRAFT or substituted identity execution")
    owner_source=Path(__file__).resolve().parent
    if owner_source!=source.parent/'owner_source':raise ValueError('fixed package/owner sibling layout')
    for name,expected in p["source_files"].items():
        path=source/name
        if path.is_symlink() or pin(path.read_bytes())!=expected:raise ValueError("whole execution source")
    if set(p['owner_source_files'])!={'owner.py','external_wait.py','entry.py','owned_process.py'}:raise ValueError('four fixed owner sources')
    for name,expected in p['owner_source_files'].items():
        path=owner_source/name
        if path.is_symlink() or pin(path.read_bytes())!=expected:raise ValueError('whole owner closure')
    try:os.waitid(os.P_ALL,0,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    except ChildProcessError as exc:
        if exc.errno!=errno.ECHILD:raise
    else:raise ValueError("fresh external observer with ECHILD only")
    if signal.getsignal(signal.SIGCHLD)!=signal.SIG_DFL:raise ValueError("default SIGCHLD")
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard!=resource.RLIM_INFINITY and hard<485:raise ValueError("original supervisor inherited hardCPU485")
    if p["execution_profile"]["external_observer"]!=dict(wall_deadline_seconds=155,termination_wait_seconds=5,whole_cpu_acceptance_seconds=100,whole_wall_acceptance_seconds=150):
        raise ValueError("fixed external timing/cost contract")
    output=Path(output_path);output.mkdir(mode=0o700,exist_ok=False)
    write(output/"DISPATCH.json",dict(request_sha256=request_sha,protocol_sha256=request["protocol_sha256"],
        study_identity=request["study_identity"],automatic_retry=False))
    stdout=(output/"STDOUT.log").open("xb");stderr=(output/"STDERR.log").open("xb")
    process=None;pidfd=None;usage=None;status=None;timed_out=False;error=None;observed=False
    close_errors=[]
    try:
        env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","TZ") if k in os.environ}
        process=subprocess.Popen([sys.executable,"-I","-B","-S",str(owner_source/"owner.py"),
            str(request_path),request_sha],stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
            start_new_session=True,env=env)
        pidfd=os.pidfd_open(process.pid);poll=select.poll();poll.register(pidfd,select.POLLIN)
        while not poll.poll(50):
            if time.monotonic()-start>155:timed_out=True;break
        if timed_out:
            signal.pidfd_send_signal(pidfd,signal.SIGKILL)
            # Owner death does not prove its separate science group has exited.
            stop=time.monotonic()+5
            while time.monotonic()<stop and not poll.poll(20):pass
        observed=bool(poll.poll(0))
        if observed:
            got,status,usage=os.wait4(process.pid,0)
            if got!=process.pid:raise RuntimeError("exact original owner wait4")
            process.returncode=os.waitstatus_to_exitcode(status)
    except BaseException as exc:
        error=dict(type=type(exc).__name__,message=str(exc)[:2048])
        # No blind relaunch or writer-tree traversal. A start without a known
        # terminal is an UNKNOWN owner regardless of the local exception.
    finally:
        if pidfd is not None:
            try:os.close(pidfd)
            except OSError as exc:close_errors.append(str(exc))
        for f in (stdout,stderr):
            try:f.flush();os.fsync(f.fileno());f.close()
            except OSError as exc:close_errors.append(str(exc))
    child_cpu=None if usage is None else usage.ru_utime+usage.ru_stime
    result=dict(schema="hepta-fixed-gd32-external-wait4-v1",
        request_sha256=request_sha,owner_reaped=usage is not None,
        owner_exit_code=None if status is None else os.waitstatus_to_exitcode(status),
        timed_out=timed_out,error=error,close_errors=close_errors,
        waited_owner_and_waited_descendants_cpu_seconds=child_cpu,
        observer_self_cpu_seconds=None,
        whole_cpu_seconds=None,whole_cost_complete=False,
        wall_seconds=None,
        complete_writer_cleanup=False,qualified=False,automatic_retry=False,
        output_manifest=None,unmeasured_tail="This final external receipt write/exit only.")
    if usage is not None and not timed_out and not error and not close_errors:
        owner_final=Path(request["output"])/"OWNER_FINAL.json"
        try:
            body=owner_final.read_bytes()
            if len(body)>1<<20:raise ValueError("bounded terminal owner receipt")
            final=json.loads(body)
            result["owner_final"]=pin(body)
            result["complete_writer_cleanup"]=bool(final.get("process",{}).get("cleanup_certain")
                and final.get("process",{}).get("process_group_terminated")
                and final.get("process",{}).get("child_reaped"))
            result["owner_status"]=final["status"]
        except BaseException as exc:result["owner_final_read_error"]=dict(type=type(exc).__name__,message=str(exc)[:1024])
    result["streams"]={name:pin((output/name).read_bytes()) for name in ("STDOUT.log","STDERR.log")}
    # Final measured accounting follows all terminal metadata and stream reads.
    own=resource.getrusage(resource.RUSAGE_SELF)
    own_cpu=own.ru_utime+own.ru_stime
    result["observer_self_cpu_seconds"]=own_cpu
    result["wall_seconds"]=time.monotonic()-start
    if child_cpu is not None and result["complete_writer_cleanup"]:
        result["whole_cpu_seconds"]=child_cpu+own_cpu
        result["whole_cost_complete"]=True
    result["qualified"]=(result["owner_exit_code"]==0 and not timed_out and not error
        and not close_errors and result.get("owner_status")=="COMPLETE"
        and result["complete_writer_cleanup"] and result["whole_cpu_seconds"] is not None
        and result["whole_cpu_seconds"]<=100 and result["wall_seconds"]<=150)
    write(output/"EXTERNAL_WAIT4.json",result)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result["qualified"] else 1

if __name__=="__main__":raise SystemExit(main())
