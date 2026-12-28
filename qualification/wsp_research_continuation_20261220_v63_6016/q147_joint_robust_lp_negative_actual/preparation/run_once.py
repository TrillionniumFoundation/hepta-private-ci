"""Bounded one-child supervisor for one fixed Q147 LP and stored exact posterior."""
import hashlib,json,os,resource,signal,stat,subprocess,sys,time,traceback,zipfile
from pathlib import Path
KEY="wsp601614-six-root-Q147-joint-robust-lp-20261221-v1"
MIB=1048576
def need(ok,why):
    if not ok:raise ValueError(why)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def create(path,raw,cap=80*MIB):
    need(type(raw) is bytes and len(raw)<=cap,"bounded new file")
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,"write progress");at+=n
        os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)
def read_pin(item,cap=16*MIB):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"canonical fixed source")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=cap and a.st_uid==os.getuid(),
             "owned bounded regular source")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)
         for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),
         "stable source read")
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete source pin")
    return raw
def read_interpreter(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),
         "canonical pinned platform interpreter")
    need((item["uid"],item["gid"],item["mode"])==(65534,65534,0o755),
         "frozen observed platform interpreter metadata")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=16*MIB
             and a.st_uid==item["uid"] and a.st_gid==item["gid"]
             and stat.S_IMODE(a.st_mode)==item["mode"] and not(a.st_mode&0o022),
             "exact platform interpreter owner/mode; not group/world writable")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)
         for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns",
                   "st_uid","st_gid","st_mode")),"stable platform interpreter")
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"whole original interpreter pin")
    return raw
def usage(r):
    return {k:getattr(r,k) for k in ("ru_utime","ru_stime","ru_maxrss","ru_minflt",
        "ru_majflt","ru_inblock","ru_oublock","ru_nvcsw","ru_nivcsw")}
def interrupt(signum,frame):raise TimeoutError("parent resource signal "+str(signum))
def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{0})
    os.setpriority(os.PRIO_PROCESS,0,15)
def observed_tree(root):
    result=[];total=0
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"no output symlink")
        if p.is_dir():continue
        st=p.stat()
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1,
             "owned unique output file")
        need(st.st_size<=MIB,"one-MiB scientific/stream file cap")
        raw=p.read_bytes();need(len(raw)==st.st_size,"stable output extent")
        total+=len(raw);need(total<=66*MIB and len(result)<2050,"raw prefix envelope")
        result.append({"relative_path":str(p.relative_to(root)),**pin(raw)})
    return result,total
def qualify_scientific_files(work,result,retained):
    if not isinstance(result,dict) or result.get("scientific_completed") is not True:
        return False
    need(result.get("key")==KEY and not result.get("errors")
         and not result.get("denied_events") and result.get("output_poisoned") is False,
         "worker completed without retained errors or denials")
    sci=work/"scientific"
    entry=json.loads((sci/"ENTRY_RESULT.json").read_bytes())
    need(entry["key"]==KEY and entry["scientific_completed"] is True
         and entry["entry_exit_code"]==0 and not entry["errors"]
         and not entry["runtime_denials"] and entry["is_independent_watchdog"] is False,
         "self-reported entry plus independent parent observation")
    need(pin((sci/"RESULT.json").read_bytes())==
         {k:entry["result"][k] for k in ("bytes","sha256")},"entry/result bytes")
    raw=(sci/"OUTPUT_INDEX.json").read_bytes()
    need(pin(raw)=={k:result["output_index"][k] for k in ("bytes","sha256")},
         "complete worker index bytes")
    index=json.loads(raw);records=index["files"]
    need(index["poisoned"] is False and index["self_and_RESULT_and_ENTRY_excluded"] is True,
         "completed worker prefix index")
    actual={x["relative_path"][11:]:x for x in retained
            if x["relative_path"].startswith("scientific/")}
    need(len({x["name"] for x in records})==len(records)
         and set(actual)=={x["name"] for x in records}|{"RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json"},
         "all actual scientific files exactly indexed")
    for item in records:
        need(item["complete"] is True and item["fsync_completed"] is True
             and {k:item[k] for k in ("bytes","sha256")}==
                 {k:actual[item["name"]][k] for k in ("bytes","sha256")},
             "complete page, file and zero-partial byte identity")
    return True

def main():
    need(len(sys.argv)==3,"exact envelope and whole SHA")
    envelope_path=Path(sys.argv[1]);env_raw=envelope_path.read_bytes()
    need(len(env_raw)<=MIB and pin(env_raw)["sha256"]==sys.argv[2],"frozen envelope")
    env=json.loads(env_raw)
    need(env["scientific_key"]==KEY and env["schema"]=="six-root-Q147-joint-robust-lp-local-envelope-v1",
         "fixed scientific problem and supervisor schema")
    need(sys.version_info[:3]==(3,12,16) and sys.byteorder=="little","fixed Python")
    need(env["limits"]=={'parent_cpu_soft': 8, 'parent_cpu_hard_after_spawn': 10, 'parent_cpu_hard_until_spawn': 49, 'parent_wall_seconds': 90, 'parent_AS_soft_until_spawn': 536870912, 'parent_AS_hard_until_spawn': 1073741824, 'parent_AS_after_spawn': 536870912, 'child_cpu_soft': 45, 'child_cpu_hard': 46, 'child_wall_seconds': 60, 'child_AS_bytes': 1073741824, 'child_FSIZE_bytes': 1048576, 'child_NOFILE': 64, 'worker_alarm_seconds': 58, 'cooperative_cpu_seconds': 42, 'raw_work_bytes': 69206016, 'archive_bytes': 83886080, 'minimum_free_bytes': 201326592, 'affinity': [0], 'nice': 15},"literal independent resource envelope")
    need(0 in os.sched_getaffinity(0),"required available CPU0")
    start_wall,start_cpu=time.monotonic_ns(),time.process_time_ns()
    start_usage=usage(resource.getrusage(resource.RUSAGE_SELF))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(8,49))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(80*MIB,80*MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(96,96))
    signal.signal(signal.SIGALRM,interrupt);signal.signal(signal.SIGXCPU,interrupt)
    signal.alarm(90)
    root=Path(env["execution_root"]);claim=Path(env["claim_path"])
    need(root.is_absolute() and root.parent.resolve()==root.parent and not root.exists(),
         "new exact execution root")
    need(claim.is_absolute() and claim.parent.resolve()==claim.parent and not claim.exists(),
         "new durable scientific claim")
    need(env["scientific_output"]==str(root/"work"/"scientific"),
         "exact scientific subdirectory")
    disk=os.statvfs(root.parent)
    need(disk.f_bavail*disk.f_frsize>=env["limits"]["minimum_free_bytes"],
         "predeclared whole-archive free-space reserve")
    before={};errors=[];retained=[];raw_total=0;proc=None;waited=None;returncode=None
    launch_attempts=0;timeout=False;unknown=False;result=None;ending=False;archive=None;manifest_qualified=False
    claim_payload={"scientific_key":KEY,"envelope_sha256":sys.argv[2],
        "claim_semantics":"one launch maximum; failed or unknown claim is never reused",
        "new_independent_Q147_LP_and_stored_posterior":True,"automatic_retry":False,
        "source_only_until_this_claim":True}
    create(claim,encoded(claim_payload),MIB)
    directory_fd=os.open(claim.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    root.mkdir(mode=0o700);work=root/"work";work.mkdir(mode=0o700)
    scientific=work/"scientific";scientific.mkdir(mode=0o700)
    control=root/"control";control.mkdir(mode=0o700)
    frozen=root/"frozen";frozen.mkdir(mode=0o700)
    create(control/"ENVELOPE_FROZEN.json",env_raw,MIB)
    create(control/"CLAIM_ORIGINAL.json",encoded(claim_payload),MIB)
    try:
        read_interpreter(env["interpreter"]);read_pin(env["runner"])
        need(str(Path(sys.executable).resolve())==env["interpreter"]["path"],
             "actual interpreter origin")
        need(str(Path(__file__).resolve())==env["runner"]["path"],"actual runner origin")
        need(len(env["files"])==env["file_count"]
             and len({x["name"] for x in env["files"]})==env["file_count"],
             "unique complete source/input closure")
        for item in env["files"]:
            name=Path(item["name"])
            need(not name.is_absolute() and ".." not in name.parts,"archive relative source name")
            raw=read_pin(item);before[item["name"]]=pin(raw)
            dst=frozen/name;dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            create(dst,raw,4*MIB)
        create(control/"BEFORE_SOURCE_READBACK.json",encoded(before),MIB)
        protocol_raw=read_pin(env["protocol"],MIB);protocol=json.loads(protocol_raw)
        need(protocol["scientific_output"]==str(scientific)
             and protocol["key"]==KEY,"bound child output/key")
        argv=[env["interpreter"]["path"],"-I","-S","-B","-u",
              env["worker"]["path"],env["protocol"]["path"],
              env["protocol"]["sha256"],str(scientific)]
        need(argv==env["child_argv"],"exact frozen child argv")
        need(read_pin(env["worker"],MIB)==read_pin(protocol["worker"],MIB),
             "same protocol-bound worker")
        create(control/"LAUNCH_INTENT.json",encoded({"scientific_key":KEY,
            "argv":argv,"monotonic_ns":time.monotonic_ns(),"parent_limits":{
            "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS))},
            "parent_direct_scientific_target_calls":0,"child_launch_attempts_max":1}),MIB)
        stdout=os.open(work/"CHILD_STDOUT.log",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        stderr=os.open(work/"CHILD_STDERR.log",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        started=time.monotonic_ns()
        try:
            launch_attempts=1
            proc=subprocess.Popen(argv,cwd=str(work),env={
                "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
                "BLIS_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"},
                stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                close_fds=True,start_new_session=True,preexec_fn=child_limits)
            resource.setrlimit(resource.RLIMIT_CPU,(8,10))
            resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
            create(control/"CHILD_STARTED.json",encoded({
                "pid":proc.pid,"monotonic_ns":time.monotonic_ns(),
                "launch_attempts":launch_attempts}),MIB)
        except BaseException:
            unknown=True;raise
        finally:
            resource.setrlimit(resource.RLIMIT_CPU,(8,10))
            resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
            os.close(stdout);os.close(stderr)
        while True:
            pid,status,rusage=os.wait4(proc.pid,os.WNOHANG)
            if pid:
                returncode=os.waitstatus_to_exitcode(status)
                proc.returncode=returncode;waited=usage(rusage);break
            if time.monotonic_ns()-started>=60000000000:
                timeout=True
                os.killpg(proc.pid,signal.SIGKILL)
                pid,status,rusage=os.wait4(proc.pid,0)
                returncode=os.waitstatus_to_exitcode(status)
                proc.returncode=returncode;waited=usage(rusage);break
            time.sleep(0.01)
        create(control/"CHILD_WAIT4.json",encoded({"pid":proc.pid,"returncode":returncode,
            "timeout":timeout,"rusage":waited,
            "parent_observed_child_wall_ns":time.monotonic_ns()-started}),MIB)
    except BaseException as exc:
        errors.append({"stage":"preflight_or_launch_or_wait","type":type(exc).__name__,
            "message":str(exc)[:4000],"traceback":traceback.format_exc()[-12000:]})
        if proc is not None and proc.returncode is None:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
                pid,status,rusage=os.wait4(proc.pid,0)
                returncode=os.waitstatus_to_exitcode(status);proc.returncode=returncode
                waited=usage(rusage)
            except BaseException as cleanup:
                unknown=True;errors.append({"stage":"cleanup_wait","type":type(cleanup).__name__,
                                            "message":str(cleanup)[:4000]})
    try:
        after={}
        for item in env["files"]:
            after[item["name"]]=pin(read_pin(item))
        read_interpreter(env["interpreter"]);read_pin(env["runner"])
        need(envelope_path.read_bytes()==env_raw,"unchanged full envelope")
        ending=after==before and len(before)==env["file_count"]
        create(control/"AFTER_SOURCE_READBACK.json",encoded(after),MIB)
    except BaseException as exc:
        errors.append({"stage":"ending_source_readback","type":type(exc).__name__,
                       "message":str(exc)[:4000]})
    try:
        retained,raw_total=observed_tree(work)
        result_path=scientific/"RESULT.json"
        if result_path.exists():result=json.loads(result_path.read_bytes())
        manifest_qualified=qualify_scientific_files(work,result,retained)
    except BaseException as exc:
        errors.append({"stage":"raw_prefix_collection","type":type(exc).__name__,
                       "message":str(exc)[:4000]})
    scientifically_complete=(returncode==0 and not timeout and not unknown
        and manifest_qualified and ending and not errors)
    receipt={"schema":"six-root-Q147-joint-robust-lp-local-process-v1","scientific_key":KEY,
        "new_independent_Q147_LP_and_stored_posterior":True,"archive_profile_is_not_cloud_attestation":True,
        "physical_venue":"current-session normal local executor",
        "provider_attestation":False,"child_launch_attempts":launch_attempts,
        "child_pid":None if proc is None else proc.pid,"child_returncode":returncode,
        "timeout":timeout,"unknown_launch_outcome":unknown,"child_wait4":waited,
        "scientific_completed":scientifically_complete,
        "full_scientific_manifest_verified":manifest_qualified,
        "ending_source_readback_passed":ending,"retained_outputs":retained,
        "raw_output_bytes":raw_total,"errors":errors,
        "parent_direct_target_or_numeric_calls":0,"automatic_retry":False,
        "parent_cpu_increment_ns":time.process_time_ns()-start_cpu,
        "parent_process_cpu_ns":time.process_time_ns(),
        "parent_wall_ns":time.monotonic_ns()-start_wall,
        "parent_initial_rusage":start_usage,"parent_final_rusage":usage(resource.getrusage(resource.RUSAGE_SELF)),
        "overall_passed":scientifically_complete and ending and not errors}
    create(control/"PROCESS_BEFORE_ARCHIVE.json",encoded(receipt),MIB)
    try:
        manifest=[]
        for p in sorted(root.rglob("*")):
            need(not p.is_symlink(),"archive regular sources only")
            if p.is_file():
                b=p.read_bytes();manifest.append({"name":str(p.relative_to(root)),**pin(b)})
        need(len(manifest)<=2200 and sum(x["bytes"] for x in manifest)<=78*MIB,
             "complete raw+frozen archive input bound")
        create(root/"OUTPUT_MANIFEST.json",encoded({"files":manifest,
            "self_excluded":True,"archive_excluded":True}),MIB)
        target=root/"OUTPUTS.zip"
        with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for item in manifest:
                p=root/item["name"];raw=p.read_bytes();need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},
                    "unchanged archive input")
                z.writestr(item["name"],raw)
            z.writestr("OUTPUT_MANIFEST.json",(root/"OUTPUT_MANIFEST.json").read_bytes())
        raw=target.read_bytes();need(len(raw)<=80*MIB,"archive size cap")
        archive=pin(raw)
        with zipfile.ZipFile(target,"r") as z:
            expected={x["name"]:x for x in manifest}
            expected["OUTPUT_MANIFEST.json"]=pin((root/"OUTPUT_MANIFEST.json").read_bytes())
            need(set(z.namelist())==set(expected) and len(z.namelist())==len(expected),
                 "complete archive member set")
            for name,item in expected.items():
                need(pin(z.read(name))=={k:item[k] for k in ("bytes","sha256")},
                     "complete archive member bytes")
    except BaseException as exc:
        receipt["overall_passed"]=False;errors.append({"stage":"archive","type":type(exc).__name__,
                                                      "message":str(exc)[:4000]})
    receipt.update({"output_archive":archive,"collection_complete":archive is not None and not errors,"errors":errors,
        "parent_cpu_increment_ns_after_archive":time.process_time_ns()-start_cpu,
        "parent_wall_ns_after_archive":time.monotonic_ns()-start_wall})
    create(root/"PROCESS_RECEIPT.json",encoded(receipt),MIB)
    signal.alarm(0)
    print(json.dumps({"scientific_key":KEY,"execution_root":str(root),
        "overall_passed":receipt["overall_passed"],"child_returncode":returncode,
        "timeout":timeout,"unknown_launch_outcome":unknown,"output_archive":archive},
        sort_keys=True),flush=True)
    return 0 if receipt["overall_passed"] else 2
if __name__=="__main__":raise SystemExit(main())
