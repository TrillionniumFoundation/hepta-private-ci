"""One bounded local process for a new edit; never retries or runs target functions in parent."""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,subprocess,sys,time,traceback,zipfile

def digest(raw):return hashlib.sha256(raw).hexdigest()
def dump(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with open(path,"xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def read_pin(item,image=False):
    p=Path(item["path"])
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink():raise ValueError("canonical pinned path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size!=item["bytes"] or a.st_size>(134217728 if image else 4194304) or a.st_mode&0o022:
            raise ValueError("bounded nonwritable input")
        if image:
            if (a.st_uid,a.st_gid,stat.S_IMODE(a.st_mode))!=(item["uid"],item["gid"],item["mode"]):
                raise ValueError("observed interpreter metadata")
        elif a.st_uid!=os.getuid() or a.st_nlink!=1:raise ValueError("owned unique task input")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    if len(raw)!=a.st_size or digest(raw)!=item["sha256"] or any(getattr(a,k)!=getattr(b,k) for k in
        ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid","st_mode")):
        raise ValueError("full stable pinned bytes")
    return raw
def usage(u):
    return {"user_seconds":u.ru_utime,"system_seconds":u.ru_stime,"maxrss_kib":u.ru_maxrss,
            "minor_faults":u.ru_minflt,"major_faults":u.ru_majflt,
            "voluntary_context_switches":u.ru_nvcsw,"involuntary_context_switches":u.ru_nivcsw}

def main():
    started=time.monotonic();cpu=time.process_time()
    ep=Path(sys.argv[1]);raw=ep.read_bytes()
    if digest(raw)!=sys.argv[2]:raise ValueError("envelope identity")
    e=json.loads(raw);L=e["limits"]
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    resource.setrlimit(resource.RLIMIT_CPU,tuple(L["parent_cpu_before"]))
    resource.setrlimit(resource.RLIMIT_AS,tuple(L["parent_as_before"]))
    os.sched_setaffinity(0,{e["cpu"]});os.nice(10)
    root=Path(e["execution_root"]);claim=Path(e["claim"])
    if root.exists() or claim.exists():raise RuntimeError("no replay of existing claim/execution")
    free=os.statvfs(root.parent).f_bavail*os.statvfs(root.parent).f_frsize
    if free<L["minimum_free_bytes"]:raise RuntimeError("frozen free-space gate")
    dump(claim,{"objective_key":e["objective_key"],"envelope_sha256":digest(raw),
                "attempt":"unique new edit; original three-arm failure retained"})
    root.mkdir(mode=0o700);control=root/"control";control.mkdir(mode=0o700)
    work=root/"work";work.mkdir(mode=0o700);(work/"tmp").mkdir(mode=0o700)
    frozen=root/"frozen";frozen.mkdir(mode=0o700)
    rec={"schema":"unused-unit-edit-process-v1","objective_key":e["objective_key"],
         "overall_passed":False,"child_launch_attempts":0,"child_pid":None,"child_returncode":None,
         "unknown_launch_outcome":False,"timed_out":False,"stream_cap_exceeded":False,
         "parent_direct_target_calls":0,"wait4":None,"errors":[],"before":{},"after":{}}
    child=None;status=None;wait_usage=None
    stdout=control/"stdout.log";stderr=control/"stderr.log"
    try:
        read_pin(e["interpreter"],True)
        for name,item in e["files"].items():
            b=read_pin(item);rec["before"][name]={"bytes":len(b),"sha256":digest(b)}
            if name in e["freeze_copy_names"]:
                p=frozen/name
                if p.name!=name:raise ValueError("flat frozen name")
                with open(p,"xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
        dump(control/"PREFLIGHT.json",{"files":rec["before"],"interpreter":e["interpreter"],
                                      "free_bytes_observed":free,"target_calls":0})
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,tuple(L["child_cpu"]))
            resource.setrlimit(resource.RLIMIT_AS,(L["child_as_bytes"],L["child_as_bytes"]))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            signal.alarm(L["child_wall_seconds"])
        env={"PATH":str(Path(e["interpreter"]["path"]).parent)+":/usr/bin:/bin",
             "LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TMPDIR":str(work/"tmp"),
             "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
             "BLIS_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"}
        dump(control/"LAUNCH_INTENT.json",{"argv":e["child_argv"],"limits":L,"single_process":True})
        rec["child_launch_attempts"]=1
        with open(stdout,"xb") as out,open(stderr,"xb") as err:
            child_start=time.monotonic()
            child=subprocess.Popen(e["child_argv"],cwd=str(work),env=env,stdin=subprocess.DEVNULL,
                 stdout=out,stderr=err,start_new_session=True,preexec_fn=limits)
            rec["child_pid"]=child.pid
            resource.setrlimit(resource.RLIMIT_CPU,tuple(L["parent_cpu_after"]))
            resource.setrlimit(resource.RLIMIT_AS,tuple(L["parent_as_after"]))
            dump(control/"CHILD_STARTED.json",{"pid":child.pid,"objective_key":e["objective_key"]})
            killed=False
            while True:
                pid,status,u=os.wait4(child.pid,os.WNOHANG)
                if pid:
                    wait_usage=u;child.returncode=os.waitstatus_to_exitcode(status);break
                over=max(stdout.stat().st_size,stderr.stat().st_size)>L["stream_each_bytes"]
                late=time.monotonic()-child_start>L["child_wall_seconds"]+2
                parent_late=time.monotonic()-started>L["parent_wall_seconds"]
                if (over or late or parent_late) and not killed:
                    rec["stream_cap_exceeded"]=over;rec["timed_out"]=late or parent_late
                    os.killpg(child.pid,signal.SIGKILL);killed=True
                time.sleep(0.02)
            out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
        rec["child_returncode"]=child.returncode;rec["wait4"]=usage(wait_usage)
        rec["child_wall_seconds"]=time.monotonic()-child_start
        for name,item in e["files"].items():
            b=read_pin(item);rec["after"][name]={"bytes":len(b),"sha256":digest(b)}
        read_pin(e["interpreter"],True)
        if rec["before"]!=rec["after"]:raise RuntimeError("input/source ending bytes")
        if child.returncode!=0 or rec["timed_out"] or rec["stream_cap_exceeded"]:
            raise RuntimeError("child contract incomplete")
        science=work/"scientific";idx=json.loads((science/"OUTPUT_INDEX.json").read_bytes())
        actual={p.name for p in science.iterdir() if p.is_file()}
        if actual!=set(idx["files"])|{"OUTPUT_INDEX.json"}:raise RuntimeError("output index complete set")
        for name,item in idx["files"].items():
            p=science/name;b=p.read_bytes()
            if p.name!=name or len(b)!=item["bytes"] or digest(b)!=item["sha256"]:
                raise RuntimeError("output index full bytes")
        result=json.loads((science/"RESULT.json").read_bytes())
        if result["execution_completed"] is not True:raise RuntimeError("worker ending guards incomplete")
        rec["scientific_status"]=result["status"]
        rec["candidate_accepted"]=result["candidate_accepted"]
        rec["overall_passed"]=True
    except BaseException as ex:
        rec["errors"].append({"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()})
        if rec["child_launch_attempts"] and child is None:rec["unknown_launch_outcome"]=True
        if child is not None and child.returncode is None:
            try:
                os.killpg(child.pid,signal.SIGKILL);pid,status,u=os.wait4(child.pid,0)
                child.returncode=os.waitstatus_to_exitcode(status)
                rec["child_returncode"]=child.returncode;rec["wait4"]=usage(u)
            except BaseException as second:
                rec["unknown_launch_outcome"]=True;rec["errors"].append({"termination_error":str(second)})
    rec["parent_cpu_increment_before_archive"]=time.process_time()-cpu
    rec["parent_rusage_before_archive"]=usage(resource.getrusage(resource.RUSAGE_SELF))
    rec["parent_wall_before_archive"]=time.monotonic()-started
    dump(control/"PROCESS_RECEIPT.json",rec)
    retained={};total=0;skipped=[]
    for base in (control,work,frozen):
        for p in sorted(base.rglob("*")):
            if p.is_file() and not p.is_symlink():
                name=str(p.relative_to(root));n=p.stat().st_size
                if n>L["retained_bytes"] or total+n>L["retained_bytes"] or len(retained)>=L["retained_files"]:
                    skipped.append({"path":name,"bytes":n,"reason":"frozen retention cap"});continue
                b=p.read_bytes();retained[name]={"bytes":len(b),"sha256":digest(b)};total+=len(b)
    dump(root/"RETAINED_OUTPUTS.json",{"files":retained,"total_bytes":total,
                 "skipped":skipped,"overall_passed":rec["overall_passed"],"prefixes_retained":True})
    archive=root/"OUTPUTS.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in retained:z.write(root/name,name)
        z.write(root/"RETAINED_OUTPUTS.json","RETAINED_OUTPUTS.json")
    with open(archive,"rb") as f:os.fsync(f.fileno())
    passed=rec["overall_passed"] and not skipped and archive.stat().st_size<=L["archive_bytes"]
    raw=archive.read_bytes()
    collection={"objective_key":e["objective_key"],"overall_passed":passed,
                "candidate_accepted":rec.get("candidate_accepted",False),
                "archive":{"path":str(archive),"bytes":len(raw),"sha256":digest(raw)},
                "parent_cpu_increment_after_archive":time.process_time()-cpu,
                "parent_wall_seconds":time.monotonic()-started,"new_target_calls_in_parent":0}
    dump(root/"COLLECTION_RESULT.json",collection)
    print(json.dumps(collection,sort_keys=True),flush=True)
    return 0 if passed else 2
if __name__=="__main__":sys.exit(main())

