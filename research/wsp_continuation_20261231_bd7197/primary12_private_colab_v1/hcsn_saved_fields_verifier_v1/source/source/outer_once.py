"""One child, WNOWAIT-held PGID cleanup, direct reap. No target import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

RUN="wsp-bd719729-primary12-hcsn-saved-fields-verifier-v1"
CHILD=None
REAPED=False

def need(ok,code):
    if not ok:raise ValueError(code)

def kill_group():
    if CHILD is not None and not REAPED:
        try:os.killpg(CHILD.pid,signal.SIGKILL)
        except ProcessLookupError:pass

def emergency(signum,frame):
    kill_group();os._exit(124 if signum==signal.SIGALRM else (143 if signum==signal.SIGTERM else 152))

def read(path,cap):
    p=Path(path);need(p.is_absolute() and str(p.resolve(strict=True))==str(p),"RESOLVED_REGULAR_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd);need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=cap,"READ_CAP")
        raw=b""
        while True:
            b=os.read(fd,min(65536,cap+1-len(raw)))
            if not b:break
            raw+=b;need(len(raw)<=cap,"READ_GROWTH")
        after=os.fstat(fd)
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"STABLE_READ")
        need(len(raw)==st.st_size,"READ_LENGTH");return raw
    finally:os.close(fd)

def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def save(directory,name,raw,cap=256<<10):
    need("/" not in name and len(raw)<=cap,"FLAT_SAVED_CAP")
    fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(raw)
        while v:
            n=os.write(fd,v);need(n>0,"WRITE_PROGRESS");v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    syncdir(directory)

def source_check(root,expected):
    raw=read(root/"SOURCE_FREEZE.json",256<<10);need(desc(raw)["sha256"]==expected,"SOURCE_FREEZE_SHA")
    f=json.loads(raw);need(f.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.source-freeze.v1" and
        f.get("execution_id")==RUN,"SOURCE_FREEZE_ID")
    files=f.get("files");need(type(files) is list and 0<len(files)<=64,"SOURCE_FILES_CAP")
    total=0;seen=set()
    for d in files:
        name=d["path"]
        need(type(name) is str and not name.startswith("/") and "\\" not in name and
             all(p not in ("",".","..") for p in name.split("/")) and name not in seen,"SOURCE_PATH")
        seen.add(name);b=read(root/name,256<<10);total+=len(b)
        need(desc(b)=={"bytes":d["bytes"],"sha256":d["sha256"]} and total<=1<<20,"SOURCE_BYTES")
    need({"source/outer_once.py","source/worker_once.py"}<=seen,"CONTROL_SOURCES_BOUND")
    return desc(raw)

def cleanup_and_reap(deadline):
    global REAPED
    if CHILD is None:return None,True
    kill_group()
    while time.monotonic()<deadline:
        info=os.waitid(os.P_PID,CHILD.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
        if info is not None:
            mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
            try:
                kill_group()
                pid,raw=os.waitpid(CHILD.pid,0)
                need(pid==CHILD.pid,"DIRECT_CHILD_REAP")
                REAPED=True;code=os.waitstatus_to_exitcode(raw);CHILD.returncode=code
            finally:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
            return code,True
        time.sleep(0.002)
    return None,False

def archive_prefix(root,out,mode):
    actual=root/("metadata_once" if mode=="metadata" else "actual_once")
    members=[];total=0
    for directory,label,limit in ((actual,"actual",3<<20),(out,"outer",512<<10)):
        subtotal=0
        if not directory.exists():continue
        for p in sorted(directory.iterdir()):
            need(p.is_file() and not p.is_symlink(),"ARCHIVE_FLAT_REGULAR")
            raw=read(p,2<<20);subtotal+=len(raw)
            need(subtotal<=limit,"ARCHIVE_TREE_CAP");members.append((label+"/"+p.name,raw))
        total+=subtotal
    need(len(members)+2<=64 and total<=3<<20,"ARCHIVE_MEMBER_CAP")
    predicted_zip=22+sum(76+2*len(name.encode("utf-8"))+len(raw) for name,raw in members)
    need(predicted_zip<=2<<20 and total+predicted_zip+4096<=3<<20,
         "COMBINED_RAW_ARCHIVE_AND_RECEIPT_3MIB_CAP")
    path=out/"COMPLETE_PREFIX.private.zip"
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb",closefd=True) as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_STORED) as z:
            for name,raw in members:
                i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.create_system=3
                i.external_attr=(stat.S_IFREG|0o600)<<16;i.compress_type=zipfile.ZIP_STORED
                z.writestr(i,raw)
        f.flush();os.fsync(f.fileno())
    syncdir(out);raw=read(path,2<<20)
    need(len(raw)==predicted_zip,"STORED_ZIP_EXACT_BYTE_ACCOUNT")
    return {"archive":desc(raw),"members":len(members),"expanded_bytes":total,
            "scope":"actual directory plus pre-archive outer files; receipt and this archive excluded"}

def main():
    global CHILD
    p=argparse.ArgumentParser()
    p.add_argument("--mode",required=True,choices=("metadata","science"))
    p.add_argument("--root",required=True);p.add_argument("--freeze-sha256",required=True)
    p.add_argument("--config",required=True);p.add_argument("--config-sha256",required=True)
    p.add_argument("--admission");p.add_argument("--admission-sha256")
    a=p.parse_args();started=time.monotonic()
    signal.signal(signal.SIGALRM,emergency);signal.signal(signal.SIGXCPU,emergency)
    signal.signal(signal.SIGTERM,emergency)
    signal.setitimer(signal.ITIMER_REAL,56)
    resource.setrlimit(resource.RLIMIT_CPU,(1,42))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    cpus=os.sched_getaffinity(0);need(bool(cpus),"AVAILABLE_CPU");os.sched_setaffinity(0,{min(cpus)})
    root=Path(a.root);need(root.is_absolute() and str(root.resolve(strict=True))==str(root),"ROOT_PATH")
    out=root/("metadata_outer" if a.mode=="metadata" else "science_outer")
    out.mkdir(mode=0o700);syncdir(root)
    save(out,"INTENT.json",encoded({"execution_id":RUN,"mode":a.mode,"started_monotonic":started,
         "source_freeze_sha256":a.freeze_sha256,"config_sha256":a.config_sha256,
         "worker_exit_gate_seconds":55,"cleanup_max_seconds":1,"outer_alarm_seconds":56,
         "automatic_retry":False}))
    fds=[];failure=None;returncode=None;reaped=False;observed=None;spawned=None
    final_log_pass=False;before=None
    try:
        before=source_check(root,a.freeze_sha256)
        need(desc(read(Path(a.config),256<<10))["sha256"]==a.config_sha256,"CONFIG_SHA")
        target=root/("metadata_once" if a.mode=="metadata" else "actual_once")
        need(not target.exists(),"FRESH_TARGET_NAMESPACE")
        argv=[sys.executable,"-I","-B",str(root/"source/worker_once.py"),"--mode",a.mode,
              "--root",str(root),"--freeze-sha256",a.freeze_sha256,"--config",a.config,
              "--config-sha256",a.config_sha256]
        if a.mode=="science":
            need(a.admission is not None and a.admission_sha256 is not None,"SCIENCE_ADMISSION_ARGS")
            argv.extend(["--admission",a.admission,"--admission-sha256",a.admission_sha256])
        else:need(a.admission is None and a.admission_sha256 is None,"METADATA_ONLY_ARGS")
        for name in ("stdout.log","stderr.log"):
            fds.append(os.open(out/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600))
        env=dict(os.environ)
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        oldmask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
        try:
            spawned=time.monotonic();argv.extend(["--spawned-monotonic",repr(spawned)])
            CHILD=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=fds[0],stderr=fds[1],
                                   close_fds=True,start_new_session=True,cwd=root,env=env)
            resource.setrlimit(resource.RLIMIT_CPU,(1,2))
            resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,oldmask)
        while True:
            now=time.monotonic()
            for fd in fds:need(os.fstat(fd).st_size<=65536,"RUNNING_LOG_CAP")
            info=os.waitid(os.P_PID,CHILD.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            if info is not None:
                observed=time.monotonic()-spawned
                need(observed<55,"CHILD_EXIT_OBSERVED_TOO_LATE")
                break
            need(now-spawned<55,"CHILD_55_SECOND_DEADLINE")
            time.sleep(0.005)
    except BaseException as e:
        failure={"type":type(e).__name__,"message":str(e)[:1000]}
    finally:
        if CHILD is not None:
            returncode,reaped=cleanup_and_reap(min(time.monotonic()+1,started+56))
        else:reaped=True
        for fd in fds:
            try:os.fsync(fd)
            finally:os.close(fd)
    try:
        logs={}
        for name in ("stdout.log","stderr.log"):
            if (out/name).exists():logs[name]=desc(read(out/name,2<<20))
        final_log_pass=len(logs)==2 and all(d["bytes"]<=65536 for d in logs.values())
        need(final_log_pass,"FINAL_LOG_CAP_AFTER_REAP")
        need(source_check(root,a.freeze_sha256)==before,"OUTER_SOURCE_AFTER_UNCHANGED")
        need(CHILD is not None and reaped and returncode==0 and observed is not None and observed<55,
             "TRUE_CHILD_EXIT_ZERO_REQUIRED")
        terminal=json.loads(read(target/"WORKER_TERMINAL.json",256<<10))
        need(terminal.get("execution_id")==RUN and terminal.get("mode")==a.mode and
             terminal.get("intended_exit_code")==0,"INNER_SUCCESS_REQUIRED_TOO")
        manifest=json.loads(read(target/"EVIDENCE_MANIFEST.private.json",256<<10))
        need(manifest.get("execution_id")==RUN and manifest.get("manifest_excludes_only_itself") is True,
             "INNER_MANIFEST_ID")
        named=set();total=0
        for d in manifest["files"]:
            name=d["path"];need(type(name) is str and "/" not in name and name not in named,"INNER_MEMBER_NAME")
            named.add(name);raw=read(target/name,2<<20);total+=len(raw)
            need(desc(raw)=={"bytes":d["bytes"],"sha256":d["sha256"]},"INNER_MEMBER_BYTE_MATCH")
        actual=set(x.name for x in target.iterdir())
        need(actual==named|{"EVIDENCE_MANIFEST.private.json"} and len(actual)<=64 and
             total+(target/"EVIDENCE_MANIFEST.private.json").stat().st_size<=3<<20,"FINAL_EVIDENCE_CAP_AND_CLOSURE")
    except BaseException as e:
        if failure is None:failure={"type":type(e).__name__,"message":str(e)[:1000]}
    success=failure is None
    observation={"schema":"hepta.primary12-hcsn.saved-fields-verifier.outer-observation.v1","execution_id":RUN,
        "mode":a.mode,"returncode":returncode,"child_reaped":reaped,"child_spawned":CHILD is not None,
        "WNOWAIT_observed_elapsed":observed,"success_exit_observed_before_55s":observed is not None and observed<55,
        "final_log_caps_pass":final_log_pass,"failure":failure,"success_before_archive":success,
        "automatic_retry":False,"source_freeze_sha256":a.freeze_sha256,
        "elapsed_before_observation":time.monotonic()-started,"outer_process_CPU":time.process_time(),
        "resource_scope":"parent1/2CPU+child39/40CPU; parent128MiB+child384MiB; same single CPU",
        "all_process_finalization_hard_bound_claimed_by_python_alarm":False,
        "authoritative_external_outer_exit_required":True}
    save(out,"OBSERVATION.json",encoded(observation))
    try:
        receipt=archive_prefix(root,out,a.mode)
        receipt.update({"execution_id":RUN,"mode":a.mode,"success_before_archive":success,
                        "authoritative_outer_exit_required":True})
        save(out,"ARCHIVE_RECEIPT.json",encoded(receipt));syncdir(out)
        final_files=[p for d in (target,out) if d.exists() for p in d.iterdir()]
        need(len(final_files)<=64 and all(p.is_file() and not p.is_symlink() and p.stat().st_size<=2<<20
             for p in final_files) and sum(p.stat().st_size for p in final_files)<=3<<20,
             "FINAL_RAW_PLUS_ARCHIVE_RECEIPT_TOTAL")
    except BaseException as e:
        success=False
        try:save(out,"ARCHIVE_FAILURE.json",encoded({"type":type(e).__name__,"message":str(e)[:1000],
                 "complete_unarchived_directories_must_be_collected":True}))
        except BaseException:pass
    print(json.dumps({"execution_id":RUN,"mode":a.mode,"child_returncode":returncode,
                      "child_reaped":reaped,"intended_outer_exit":0 if success else 1,
                      "elapsed_after_final_fsync":time.monotonic()-started,
                      "actual_external_outer_exit_required":True},sort_keys=True),flush=True)
    return 0 if success else 1

if __name__=="__main__":sys.exit(main())
