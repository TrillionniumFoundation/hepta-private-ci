"""Independent offline seen437 preflight. Whole private capsule appended by assembler."""
import base64
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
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
def capsule_name(name):
    p=PurePosixPath(name)
    if p.is_absolute()or not p.parts or "\\"in name or any(x in ("",".","..")for x in name.split("/")):
        raise ValueError("safe complete capsule member")
    if p.parts[0]not in ("envelope","science","input"):raise ValueError("owned capsule namespace")
    return p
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
            if time.monotonic()-started>165:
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
    if not output.is_dir()or output.is_symlink()or any(output.iterdir()):raise ValueError("fresh private output required")
    cfg=capsule["config"]
    if cfg["schema"]!="hepta-seen437-private-provider-request-v1":raise ValueError("independent seen preflight")
    if not isinstance(cfg["request_id"],str)or not 1<=len(cfg["request_id"])<=128:raise ValueError("bounded original provider request identity")
    if set(capsule)!={"config","files"}or set(capsule["files"])!=set(cfg["capsule_files"])or not 7<=len(capsule["files"])<=32:
        raise ValueError("complete capsule file coverage")
    # Authenticate every inline whole object before creating or spawning anything.
    decoded={};total=0
    for name,row in capsule["files"].items():
        capsule_name(name);data=base64.b64decode(row["base64"],validate=True)
        p=dict(bytes=len(data),sha256=digest(data))
        if p!=cfg["capsule_files"][name]or p!={k:row[k]for k in ("bytes","sha256")}or len(data)>2*M:
            raise ValueError("inline whole file identity")
        total+=len(data)
        if total>2*M:raise ValueError("complete decoded input cap")
        decoded[name]=data
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard not in (-1,resource.RLIM_INFINITY)and hard<485:raise ValueError("original group inheritance needs hardCPU485")
    resource.setrlimit(resource.RLIMIT_CPU,(480,485))
    scratch=Path(scratch or "/tmp")/("hepta-seen437-"+digest(cfg["request_id"].encode())[:24])
    scratch.mkdir(mode=0o700,exist_ok=False)
    for name,data in decoded.items():save(scratch/name,data)
    save(scratch/"config.json",rawjson(cfg))
    argv=[os.path.abspath(__import__("sys").executable),"-B",str(scratch/"envelope/owner.py"),
        str(scratch/"config.json"),str(scratch),str(scratch/"work"),str(output)]
    observed=wait_owner(argv,output)
    stable=observed["owner_reaped"]or not observed["child_started"]
    owner=None
    if stable:
        p=output/"owner/OWNER_RESULT.json"
        try:owner=json.loads(p.read_bytes())if p.exists()else None
        except Exception as exc:observed["supervision_errors"].append(dict(stage="owner_receipt",type=type(exc).__name__,message=str(exc)))
    waited=observed["waited_owner_cpu_seconds"];known=0.0 if waited is None else waited
    supervised=bool(observed["owner_reaped"]and not observed["owner_timed_out"]and not observed["supervision_errors"])
    u=resource.getrusage(resource.RUSAGE_SELF)
    result=dict(schema="hepta-seen437-kaggle-bootstrap-v1",request_id=cfg["request_id"],mode=cfg["mode"],**observed,
        execution_profile=cfg["execution_profile"],scientific_protocol=cfg["scientific_protocol"],
        export_tree_read_permitted=stable,diagnostic_complete=bool(owner and owner.get("diagnostic_complete")),
        old_cache_parity=None if not owner else owner.get("old_cache_parity"),
        bootstrap_self_cpu_cumulative_seconds=u.ru_utime+u.ru_stime,wall_before_manifest=time.monotonic()-START,
        scientific_qualified=bool(supervised and observed["owner_exit_code"]==0 and owner and owner.get("owner_qualified")
            and known+u.ru_utime+u.ru_stime<=120 and time.monotonic()-START<=165),
        cleanup_unknown=not supervised or not owner or not(owner.get("process")or{}).get("cleanup_certain",False),
        aggregate_cost_complete=bool(supervised and owner and(owner.get("process")or{}).get("scientific_cost_complete",False)),
        independent_numpy213_diagnostic=True,old_numpy235_requalified=False,provider_authentication=False,
        cost_tail="Manifest and final print remain; provider terminal and whole delivery are required")
    save(output/"BOOTSTRAP_RESULT.json",rawjson(result))
    if not stable:
        ack=dict(schema="hepta-seen437-kaggle-final-ack-v1",request_id=cfg["request_id"],delivery_manifest_written=False,
            scientific_qualified=False,cleanup_unknown=True,aggregate_cost_complete=False,
            waited_cpu_prefix_seconds=known+u.ru_utime+u.ru_stime,wall_before_final_print_seconds=time.monotonic()-START,
            complete_provider_terminal_required=True,unmeasured_tail="Owner may still write; no export traversal")
        print(json.dumps(ack),flush=True);return ack
    paths=[]
    for path in sorted(output.rglob("*")):
        if path.is_symlink():raise ValueError("output symlink")
        if path.is_dir():continue
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode)or s.st_nlink!=1 or s.st_size>32*M:raise ValueError("bounded regular output")
        paths.append((path,s.st_size))
    if len(paths)>160 or sum(size for _,size in paths)>64*M-M:raise ValueError("complete output reservation before hash")
    files=[];total=0
    for path,size in paths:
        h=hashlib.sha256()
        with path.open("rb")as f:
            for data in iter(lambda:f.read(M),b""):h.update(data)
        total+=size;files.append(dict(path=path.relative_to(output).as_posix(),bytes=size,sha256=h.hexdigest()))
    manifest=rawjson(dict(schema="hepta-artifact-manifest-v1",request_id=cfg["request_id"],files=files))
    if len(manifest)>M or total+len(manifest)>64*M:raise ValueError("complete delivery64MiB")
    save(output/"KAGGLE_MANIFEST.json",manifest)
    end=resource.getrusage(resource.RUSAGE_SELF);cost=end.ru_utime+end.ru_stime+known;wall=time.monotonic()-START
    ack=dict(schema="hepta-seen437-kaggle-final-ack-v1",request_id=cfg["request_id"],delivery_manifest_written=True,
        scientific_qualified=bool(result["scientific_qualified"]and cost<=120 and wall<=165),
        diagnostic_complete=result["diagnostic_complete"],old_cache_parity=result["old_cache_parity"],
        cleanup_unknown=result["cleanup_unknown"],aggregate_cost_complete=result["aggregate_cost_complete"],
        retained_bytes=total+len(manifest),output_count=len(files)+1,
        artifact_manifest=dict(bytes=len(manifest),sha256=digest(manifest)),
        waited_cpu_prefix_seconds=cost,wall_before_final_print_seconds=wall,
        complete_provider_terminal_required=True,unmeasured_tail="Final console write and interpreter exit")
    print(json.dumps(ack),flush=True);return ack
