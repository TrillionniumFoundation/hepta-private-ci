"""Public template. A private, whole-file capsule is appended by assemble.py."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import time

START=time.monotonic()
M=1<<20
def rawjson(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def save(path,data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb")as f:f.write(data);f.flush();os.fsync(f.fileno())
def digest(data):return hashlib.sha256(data).hexdigest()
def wait_owner(argv,output):
    """A failed owner ACK never licenses reading a still-written export tree."""
    child=None;fd=None;usage=None;reaped=False;timeout=False;wait_attempted=False;errors=[];logs=[]
    try:
        out=(output/"BOOTSTRAP_OWNER.stdout").open("xb");logs.append(out)
        err=(output/"BOOTSTRAP_OWNER.stderr").open("xb");logs.append(err)
        child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
        fd=os.pidfd_open(child.pid);started=time.monotonic()
        import select
        poll=select.poll();poll.register(fd,select.POLLIN)
        while not poll.poll(50):
            if time.monotonic()-started>590:
                timeout=True;signal.pidfd_send_signal(fd,signal.SIGKILL);break
        wait_attempted=True;pid,status,usage=os.wait4(child.pid,0)
        if pid!=child.pid:raise RuntimeError("unexpected waited owner identity")
        reaped=True;child.returncode=os.waitstatus_to_exitcode(status)
    except Exception as exc:
        errors.append(dict(stage="owner_supervision",type=type(exc).__name__,message=str(exc)))
        if child is not None and not reaped:
            try:
                if fd is not None:signal.pidfd_send_signal(fd,signal.SIGKILL)
                elif not wait_attempted:os.kill(child.pid,signal.SIGKILL)
                # The PID fallback is used only while this child's unreaped
                # identity is certain. A lost wait ACK cannot authorize it.
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    wait_attempted=True;pid,status,observed=os.wait4(child.pid,os.WNOHANG)
                    if pid==child.pid:
                        usage=observed;reaped=True;child.returncode=os.waitstatus_to_exitcode(status);break
                    if pid!=0:raise RuntimeError("unexpected cleanup wait identity")
                    time.sleep(.01)
            except Exception as cleanup:
                errors.append(dict(stage="owner_cleanup",type=type(cleanup).__name__,message=str(cleanup)))
    finally:
        if fd is not None:
            try:os.close(fd)
            except Exception as exc:errors.append(dict(stage="pidfd_close",type=type(exc).__name__,message=str(exc)))
        for log in logs:
            for operation in (log.flush,lambda log=log:os.fsync(log.fileno()),log.close):
                try:operation()
                except Exception as exc:errors.append(dict(stage="log_close",type=type(exc).__name__,message=str(exc)))
    return dict(child_started=child is not None,owner_pid=None if child is None else child.pid,
        owner_exit_code=None if child is None or not reaped else child.returncode,owner_reaped=reaped,
        owner_timed_out=timeout,supervision_errors=errors,
        waited_owner_cpu_seconds=None if usage is None else usage.ru_utime+usage.ru_stime)
def run(capsule,output=None,scratch=None):
    os.umask(0o077);output=Path(output or "/kaggle/working")
    if not output.is_dir() or output.is_symlink() or any(output.iterdir()):raise ValueError("fresh private Kaggle output directory required")
    scratch=Path(scratch or "/tmp")/("hepta-upper-kaggle-"+digest(capsule["config"]["request_id"].encode())[:24])
    scratch.mkdir(mode=0o700,exist_ok=False)
    for name,row in capsule["files"].items():
        if name not in ("owner.py","owned_group.py","original_job.py"):raise ValueError("complete three-source capsule")
        data=base64.b64decode(row["base64"],validate=True)
        if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:raise ValueError("source before fresh interpreter")
        save(scratch/name,data)
    if set(capsule["files"])!={"owner.py","owned_group.py","original_job.py"}:raise ValueError("three-source closure")
    save(scratch/"config.json",rawjson(capsule["config"]))
    argv=[os.path.abspath(__import__("sys").executable),"-B",str(scratch/"owner.py"),str(scratch/"config.json"),
          str(scratch/"original_job.py"),str(scratch/"owned_group.py"),str(scratch/"work"),str(output)]
    observed=wait_owner(argv,output)
    stable_export=observed["owner_reaped"] or not observed["child_started"]
    owner_path=output/"owner"/"OWNER_RESULT.json"
    owner=None
    if stable_export:
        try:owner=json.loads(owner_path.read_bytes())if owner_path.exists()else None
        except Exception as exc:observed["supervision_errors"].append(dict(stage="owner_receipt",type=type(exc).__name__,message=str(exc)))
    waited=observed["waited_owner_cpu_seconds"]
    known_cpu=0.0 if waited is None else waited
    supervision_ok=bool(observed["owner_reaped"] and not observed["owner_timed_out"] and not observed["supervision_errors"])
    u=resource.getrusage(resource.RUSAGE_SELF)
    result=dict(schema="hepta-upper-kaggle-bootstrap-v1",request_id=capsule["config"]["request_id"],
        original_code=capsule["config"]["original_code"],**observed,export_tree_read_permitted=stable_export,
        bootstrap_self_cpu_cumulative_seconds=u.ru_utime+u.ru_stime,wall_before_manifest=time.monotonic()-START,
        scientific_qualified=bool(supervision_ok and observed["owner_exit_code"]==0 and owner and owner["owner_qualified"]
            and known_cpu+u.ru_utime+u.ru_stime<=480 and time.monotonic()-START<=595),
        cleanup_unknown=not supervision_ok or not owner or not (owner.get("process")or{}).get("cleanup_certain",False),
        aggregate_cost_complete=bool(supervision_ok and owner and (owner.get("process")or{}).get("scientific_cost_complete",False)),
        scientific_qualification_requires_final_console_ack=True,
        provider_authentication=False,numerical_or_statistical_replay_performed=False,
        cost_tail="manifest hashing/write and final print are unmeasured; external provider terminal remains required")
    save(output/"BOOTSTRAP_RESULT.json",rawjson(result))
    if not stable_export:
        ack=dict(schema="hepta-upper-kaggle-final-ack-v1",request_id=result["request_id"],
            delivery_manifest_written=False,scientific_qualified=False,cleanup_unknown=True,
            aggregate_cost_complete=False,waited_cpu_prefix_seconds=known_cpu+u.ru_utime+u.ru_stime,
            wall_before_final_print_seconds=time.monotonic()-START,complete_provider_terminal_required=True,
            unmeasured_tail="owner may still be live; no export traversal or complete aggregate CPU claim")
        print(json.dumps(ack),flush=True);return ack
    files=[];total=0
    for path in sorted(output.rglob("*")):
        if path.is_dir():continue
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode)or s.st_nlink!=1 or s.st_size>128*M:raise ValueError("complete regular output")
        h=hashlib.sha256()
        with path.open("rb")as f:
            for data in iter(lambda:f.read(M),b""):h.update(data)
        total+=s.st_size;files.append(dict(path=path.relative_to(output).as_posix(),bytes=s.st_size,sha256=h.hexdigest()))
    manifest=rawjson(dict(schema="hepta-artifact-manifest-v1",request_id=result["request_id"],files=files))
    if len(manifest)>M or total+len(manifest)>512*M:raise ValueError("all outputs and small provider manifest fit512MiB")
    save(output/"KAGGLE_MANIFEST.json",manifest)
    end=resource.getrusage(resource.RUSAGE_SELF)
    final_cpu=end.ru_utime+end.ru_stime+known_cpu
    final_wall=time.monotonic()-START
    ack=dict(schema="hepta-upper-kaggle-final-ack-v1",delivery_manifest_written=True,
        scientific_qualified=bool(result["scientific_qualified"] and final_cpu<=480 and final_wall<=595),
        cleanup_unknown=result["cleanup_unknown"],retained_bytes=total+len(manifest),output_count=len(files)+1,
        artifact_manifest=dict(bytes=len(manifest),sha256=digest(manifest)),
        waited_cpu_prefix_seconds=final_cpu,aggregate_cost_complete=result["aggregate_cost_complete"],
        wall_before_final_print_seconds=final_wall,unmeasured_tail="final console write and interpreter exit",
        complete_provider_terminal_required=True,request_id=result["request_id"])
    print(json.dumps(ack),flush=True)
    return ack
