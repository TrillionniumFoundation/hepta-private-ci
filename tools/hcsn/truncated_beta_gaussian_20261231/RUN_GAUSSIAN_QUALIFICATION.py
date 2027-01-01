"""Bounded qualification; retains original sources, outputs and terminal facts."""
import hashlib,json,os,platform,resource,stat,subprocess,sys,time,traceback,zipfile
from pathlib import Path
RAW_CAP=64*1024**2
ARCHIVE_CAP=30*1024**2
LOG_CAP=2*1024**2
def canonical(x):
    return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read_file(path,cap):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>cap:raise ValueError("bounded regular file: "+path.name)
    raw=path.read_bytes()
    if len(raw)!=st.st_size:raise ValueError("file changed: "+path.name)
    return raw
def write_new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def check_identity(path,row,cap):
    raw=read_file(path,cap)
    if identity(raw)!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("identity changed: "+path.name)
    return raw
def environment(env):
    exe=Path(sys.executable).resolve(strict=True)
    if str(exe)!=env["python"]["resolved_executable"] or sys.version!=env["python"]["version"]:raise ValueError("Python changed")
    check_identity(exe,env["python"],16*1024**2)
    if not(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):raise ValueError("isolated fresh flags")
    if platform.system()!="Linux" or platform.machine()!=env["platform"]["machine"]:raise ValueError("platform changed")
    for row in env["loaded_runtime_files"]:check_identity(Path(row["path"]),row,16*1024**2)
def sources(root,rows):
    if {p.name for p in root.iterdir()}!={x["name"] for x in rows}:raise ValueError("source namespace")
    return [dict(path=x["name"],**identity(check_identity(root/x["name"],x,65536))) for x in rows]
def members(root):
    if not root.exists():return []
    if root.is_symlink() or not root.is_dir():raise ValueError("raw directory type")
    files=sorted(root.iterdir())
    if len(files)>128:raise ValueError("raw member count")
    total=0
    for path in files:
        st=path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError("raw member type")
        total+=st.st_size
    if total>RAW_CAP:raise ValueError("raw tree cap")
    return files
def driver_check(root,protocol):
    raw=read_file(root/"RESULT.json",1048576);result=json.loads(raw)
    if not result.get("accepted") or result.get("rules_completed")!=10 or result.get("actual_totals")!=protocol["expected_totals"] or result.get("actual_rejections")!=20 or result.get("reflection_scalar_checks")!=276:raise ValueError("incomplete mathematical panel")
    manifest=json.loads(read_file(root/"MANIFEST.json",1048576));rows=manifest["files"]
    names={x["path"] for x in rows}
    if len(names)!=len(rows) or {p.name for p in members(root)}!=names|{"MANIFEST.json"}:raise ValueError("raw manifest namespace")
    for row in rows:
        if Path(row["path"]).name!=row["path"]:raise ValueError("raw path")
        check_identity(root/row["path"],row,8*1024**2)
    return {"result_identity":identity(raw),"rules_completed":10,"raw_members":len(rows)+1,"actual_totals":result["actual_totals"],"rejections":20}
def archive(root,files):
    if len(files)>160 or len(set(files))!=len(files):raise ValueError("closed member count")
    rows=[dict(path=str(p.relative_to(root)),**identity(read_file(p,RAW_CAP))) for p in files]
    if sum(x["bytes"] for x in rows)>72*1024**2:raise ValueError("closed payload cap")
    manifest=canonical({"schema":"hepta.gaussian-rule.closed-raw.v1","files":rows})
    path=root/"CLOSED_RAW.zip"
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,row in zip(files,rows):
            z.writestr(row["path"],check_identity(p,row,RAW_CAP))
            if z.fp.tell()>ARCHIVE_CAP:raise ValueError("archive cap")
        z.writestr("CUSTODY_MANIFEST.json",manifest)
    with path.open("rb") as f:os.fsync(f.fileno())
    raw=read_file(path,ARCHIVE_CAP)
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None or set(z.namelist())!={x["path"] for x in rows}|{"CUSTODY_MANIFEST.json"}:raise ValueError("archive namespace/CRC")
        for p,row in zip(files,rows):
            b=z.read(row["path"])
            if identity(b)!={k:row[k] for k in ("bytes","sha256")} or b!=read_file(p,RAW_CAP):raise ValueError("archive/original changed")
        if z.read("CUSTODY_MANIFEST.json")!=manifest:raise ValueError("custody manifest")
    sync_dir(root)
    return dict(**identity(raw),members=len(rows)+1,payload_bytes=sum(x["bytes"] for x in rows),all_members_read_back=True)
def main():
    import signal
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(520,525))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE,(ARCHIVE_CAP,ARCHIVE_CAP))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    started=time.monotonic()
    def expired(signum,frame):raise TimeoutError("550 second complete wrapper watchdog")
    signal.signal(signal.SIGALRM,expired);signal.alarm(550)
    root=Path.cwd().resolve(strict=True);source=root/"source";output=root/"raw"
    env=json.loads(read_file(root/"FROZEN_ENVIRONMENT.json",1048576))
    protocol=json.loads(read_file(root/"QUALIFICATION_PROTOCOL.json",65536))
    envelope=json.loads(read_file(root/"EXECUTION_ENVELOPE.json",65536))
    if output.exists() or output.is_symlink():raise FileExistsError("raw output must be absent")
    for name in ("RUN_INTENT.json","CHILD_EXIT.json","WRAPPER_RESULT.json","CLOSED_RAW.zip","FAILURE.json","DRIVER_STDOUT.bin","DRIVER_STDERR.bin"):
        if (root/name).exists() or (root/name).is_symlink():raise FileExistsError("create-only run")
    command=[env["python"]["resolved_executable"],"-I","-S","-B",str(source/"qualify_rules.py"),"--protocol",str(root/"QUALIFICATION_PROTOCOL.json"),"--output",str(output)]
    write_new(root/"RUN_INTENT.json",canonical({"schema":"hepta.gaussian-rule.run-intent.v1","argv":command,"planned_driver_invocations":1,"automatic_retry":False,"resources":envelope["resources"]}))
    child=None;failure=None;driver=None;before=None;after=None
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started=None;child_elapsed=None
    try:
        environment(env);before=sources(source,env["source_files"])
        disk=os.statvfs(root)
        if disk.f_bavail*disk.f_frsize<256*1024**2:raise ValueError("minimum free disk")
        with (root/"DRIVER_STDOUT.bin").open("xb") as out,(root/"DRIVER_STDERR.bin").open("xb") as err:
            child_started=time.monotonic()
            child=subprocess.Popen(command,stdout=out,stderr=err,cwd=root,close_fds=True)
            while child.poll() is None:
                if time.monotonic()-child_started>510:raise TimeoutError("driver outer wall bound")
                if out.tell()+err.tell()>LOG_CAP:raise ValueError("combined child log cap")
                members(output)
                time.sleep(0.1)
            child_elapsed=time.monotonic()-child_started
            if child_elapsed>510:raise TimeoutError("completed driver exceeded outer wall bound")
            out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
        if child.returncode!=0:raise RuntimeError("original driver returncode "+str(child.returncode))
        driver=driver_check(output,protocol)
        after=sources(source,env["source_files"]);environment(env)
        if before!=after:raise ValueError("source mutation")
    except BaseException as exc:
        failure={"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            try:child.wait(timeout=10)
            except subprocess.TimeoutExpired:raise RuntimeError("child not reaped")
        if child_started is not None and child_elapsed is None:child_elapsed=time.monotonic()-child_started
    usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        if after is None:
            after=sources(source,env["source_files"]);environment(env)
        if before is not None and before!=after:raise ValueError("post-exit source identity")
        if sum((root/name).stat().st_size for name in ("DRIVER_STDOUT.bin","DRIVER_STDERR.bin") if (root/name).exists())>LOG_CAP:raise ValueError("complete child log cap")
    except BaseException as exc:
        extra={"class":type(exc).__name__,"message":str(exc)}
        failure=extra if failure is None else {"original":failure,"post_exit":extra}
    terminal={"schema":"hepta.gaussian-rule.child-terminal.v1","child_started":child is not None,"child_returncode":None if child is None else child.returncode,"child_reaped":child is not None and child.returncode is not None,"child_wall_seconds":child_elapsed,"child_cpu_user_seconds":usage_after.ru_utime-usage_before.ru_utime,"child_cpu_system_seconds":usage_after.ru_stime-usage_before.ru_stime,"child_maxrss_kib":None if child is None else usage_after.ru_maxrss,"sources_before":before,"sources_after":after}
    write_new(root/"CHILD_EXIT.json",canonical(terminal))
    if failure is not None:write_new(root/"FAILURE.json",canonical(failure))
    names=["RUN_GAUSSIAN_QUALIFICATION.py","FROZEN_ENVIRONMENT.json","QUALIFICATION_PROTOCOL.json","EXECUTION_ENVELOPE.json","RUN_INTENT.json","CHILD_EXIT.json","DRIVER_STDOUT.bin","DRIVER_STDERR.bin","FAILURE.json"]
    files=[root/name for name in names if (root/name).exists()]+sorted(source.iterdir())+members(output)
    snapshot=[str(x.relative_to(root)) for x in files]
    closed=archive(root,files)
    if [str(x.relative_to(root)) for x in files]!=snapshot:raise ValueError("closed file list changed")
    if {x.name for x in members(output)}!={Path(x).name for x in snapshot if x.startswith("raw/")}:raise ValueError("closed raw namespace changed")
    report={"schema":"hepta.gaussian-rule.wrapper-result.v1","accepted":failure is None and driver is not None,"driver":driver,"terminal":terminal,"failure":failure,"closed_archive":closed,"elapsed_before_final_result_seconds":time.monotonic()-started,"wrapper_cpu_user_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,"wrapper_cpu_system_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime,"wrapper_maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"actual_driver_invocations":int(child is not None),"HIA_calls":0,"native_calls":0,"owner_calls":0,"adoption_calls":0}
    write_new(root/"WRAPPER_RESULT.json",canonical(report));sync_dir(root)
    if time.monotonic()-started>550:raise TimeoutError("completed custody exceeded wrapper wall bound")
    signal.alarm(0)
    print(json.dumps({"accepted":report["accepted"],"driver_returncode":terminal["child_returncode"],"closed_archive":closed},sort_keys=True),flush=True)
    return 0 if report["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())
