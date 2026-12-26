"""One new fixed residual597 candidate/control execution; no Actor, LP or DP."""
import ctypes,gzip,hashlib,io,json,math,os,resource,signal,stat,struct,sys,time,types
from fractions import Fraction
from pathlib import Path

KEY="wsp601614-saved597-residual-relu-capacity-20261221-v1"
MIB=1048576
COUNTS={}
DENIALS=[]
READS={"files":0,"bytes":0}
READ_SET=set()
WRITE_SET=set()
SOURCE_BYTES={}
CODE_IDS=set()
START_CPU=0
START_WALL=0
OUTPUT=None
FENV_LOADING=False
LIBM_PATH=None

def need(ok,why):
    if not ok:raise ValueError(why)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def charge(name,amount=1):
    COUNTS[name]=COUNTS.get(name,0)+amount

def budget():
    if time.process_time_ns()-START_CPU>6000000000:raise TimeoutError("worker cooperative CPU6")
    if time.monotonic_ns()-START_WALL>10000000000:raise TimeoutError("worker cooperative wall10")

def expired(signum,frame):
    raise TimeoutError("worker resource signal "+str(signum))

def limits():
    need(resource.getrlimit(resource.RLIMIT_CPU)==(7,8)
         and resource.getrlimit(resource.RLIMIT_AS)==(256*MIB,256*MIB)
         and resource.getrlimit(resource.RLIMIT_FSIZE)==(MIB,MIB)
         and resource.getrlimit(resource.RLIMIT_CORE)==(0,0)
         and resource.getrlimit(resource.RLIMIT_NOFILE)==(64,64)
         and os.sched_getaffinity(0)=={0}
         and os.getpriority(os.PRIO_PROCESS,0)==15,
         "all inherited fixed resource and scheduling limits")

def checked(item,platform=False):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"canonical pinned origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size==item["bytes"]
             and before.st_size<=16*MIB,"bounded regular pinned file")
        if platform:
            need((before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))==
                 (item["uid"],item["gid"],item["mode"])
                 and not(before.st_mode&0o022),"exact observed readonly platform identity")
        else:
            need(before.st_uid==os.getuid() and before.st_nlink==1,
                 "task-owned unique source or input")
        data=bytearray()
        while len(data)<=before.st_size:
            part=os.read(fd,min(1048576,before.st_size+1-len(data)))
            if not part:break
            data.extend(part)
        after=os.fstat(fd)
    finally:os.close(fd)
    need(all(getattr(before,k)==getattr(after,k) for k in
             ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid","st_mode")),
         "stable complete pinned read")
    raw=bytes(data)
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete original bytes")
    READS["files"]+=1;READS["bytes"]+=len(raw)
    return raw

def audit(event,args):
    deny=False
    if event=="open":
        path=args[0];flags=args[2]
        if type(path) is not str:deny=True
        else:
            p=str(Path(path).resolve())
            write=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            deny=p not in (WRITE_SET if write else READ_SET|WRITE_SET)
    elif event=="compile":
        raw,filename=args[:2]
        raw=raw.encode() if type(raw) is str else raw
        deny=SOURCE_BYTES.get(filename)!=raw
    elif event=="exec":
        deny=id(args[0]) not in CODE_IDS
    elif event=="import":
        deny=args[0] not in sys.modules
    elif event=="ctypes.dlopen":
        deny=not(FENV_LOADING and args[0]==LIBM_PATH)
    elif event=="ctypes.dlsym":
        deny=not(FENV_LOADING and getattr(args[0],"_name",None)==LIBM_PATH
                 and args[1] in {"fegetenv","fegetround"})
    elif event.startswith("ctypes."):
        deny=True
    elif event.startswith(("socket.","subprocess.","os.exec","os.spawn")) or event=="os.system":
        deny=True
    if deny:
        if len(DENIALS)<64:DENIALS.append({"event":event,"arguments":repr(args)[:500]})
        raise PermissionError("frozen residual audit refused "+event)

def module(name,item):
    raw=SOURCE_BYTES[item["path"]]
    obj=types.ModuleType(name);obj.__file__=item["path"];obj.__package__=""
    code=compile(raw,item["path"],"exec",dont_inherit=True)
    CODE_IDS.add(id(code));sys.modules[name]=obj
    exec(code,obj.__dict__)
    return obj

def emergency(name,value):
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+"\n").encode()
    need(len(raw)<=65536,"bounded emergency prefix receipt")
    fd=os.open(OUTPUT/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,"emergency write progress");at+=n
        os.fsync(fd)
    finally:os.close(fd)

def main():
    global START_CPU,START_WALL,OUTPUT,FENV_LOADING,LIBM_PATH
    need(len(sys.argv)==4,"protocol path, SHA, output only")
    START_CPU=time.process_time_ns();START_WALL=time.monotonic_ns()
    limits()
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired)
    signal.alarm(10)
    protocol_path=Path(sys.argv[1])
    p_raw=protocol_path.read_bytes()
    need(len(p_raw)<=MIB and hashlib.sha256(p_raw).hexdigest()==sys.argv[2],"fixed protocol bytes")
    protocol=json.loads(p_raw)
    need(protocol["key"]==KEY and protocol["schema"]=="residual597-protocol-v1",
         "one new independent residual objective")
    OUTPUT=Path(sys.argv[3])
    need(str(OUTPUT)==protocol["scientific_output"] and OUTPUT.is_dir()
         and not any(OUTPUT.iterdir()),"exact fresh parent-created output")
    need(protocol["budgets"]=={
        "prepass_gates":4,"candidate_rows":597,"control_rows":597,"max_gate_calls":1198,
        "expected_gate_mul":101830,"expected_gate_add":103028,"exact_bound_rows":597,
        "unique_candidate":1,"alpha_zero_controls":1,"original_Actor":0,"DP":0,"LP":0,
        "training":0,"tanh_exp":0,"RN32":0,"additional_scale_selection":0},
         "literal scientific and zero-call budgets")
    source=protocol["sources"]
    need(set(source)=={"residual_gate_core","bind_residual_inputs","residual_evidence",
                        "residual_runtime","residual_problem"},"complete five-source closure")
    all_items=[protocol["worker"],protocol["runtime_metadata"],*source.values(),
               *protocol["inputs"].values(),*protocol["source_references"].values()]
    before={}
    for item in all_items:
        raw=checked(item);before[item["path"]]=pin(raw)
    metadata=json.loads(checked(protocol["runtime_metadata"]))
    need(metadata["target_source_imported"] is False and metadata["fenv_calls"]==0,
         "metadata-only provenance, not a prior target run")
    platform_items=metadata["runtime_files"]+[metadata["fenv_header"],metadata["interpreter"]]
    for item in platform_items:checked(item,True)
    need(str(Path(sys.executable).resolve())==metadata["interpreter"]["path"]
         and sys.version_info[:3]==(3,12,16) and sys.byteorder=="little",
         "same pinned interpreter")
    need(not any(name=="numpy" or name.startswith("numpy.") or
                 name=="scipy" or name.startswith("scipy.") for name in sys.modules),
         "no numerical package import")
    READ_SET.update(item["path"] for item in all_items+platform_items)
    READ_SET.add(str(protocol_path.resolve()))
    names={"STARTED.json","BEFORE_READBACK.json","AFTER_READBACK.json","INPUT_BINDING.json",
           "PREFLIGHT_PROFILE.json","FENV_SAMPLES.jsonl","EVENTS.jsonl",
           "SCALE_SELECTION.json","RESIDUAL_MODEL.json","CONTROL_MODEL.json",
           "RESIDUAL_PARAMETERS.f64le","CONTROL_PARAMETERS.f64le",
           "PREPASS_TRACE171.f64le","PREPASS_GATES.f64le",
           "CONTROL_TRACE171.f64le","CONTROL_Q6.f64le","CONTROL_ACTIONS.u8",
           "CANDIDATE_TRACE171.f64le","CANDIDATE_Q6.f64le","CANDIDATE_ACTIONS.u8",
           "GATE_QUALIFICATION_SUMMARY.json","PAIRED_SUMMARY.json","RESULT.json",
           "FAILURE.json","OUTPUT_MANIFEST.json"}
    names.update("GATE_BOUND_"+str(i).zfill(2)+".jsonl" for i in range(25))
    names.update("PAIRED_ROWS_"+str(i).zfill(2)+".jsonl" for i in range(25))
    WRITE_SET.update(str(OUTPUT/name) for name in names)
    for item in source.values():SOURCE_BYTES[item["path"]]=checked(item)
    LIBM_PATH=metadata["libm"]["path"]
    sys.addaudithook(audit)
    evidence=None;environment=None;result=None;error=None;ending=False;partial=[]
    emergency("STARTED.json",{"key":KEY,"protocol_sha256":sys.argv[2],
        "stage":"all pins read, audit installed, before target source load",
        "target_calls_before_marker":0,"PID":os.getpid()})
    try:
        modules={name:module(name,source[name]) for name in (
            "residual_evidence","residual_gate_core","bind_residual_inputs",
            "residual_runtime","residual_problem")}
        need(modules["residual_evidence"].allowed_names()==names,"same fixed writer namespace")
        evidence=modules["residual_evidence"].Evidence(OUTPUT)
        evidence.records["STARTED.json"]={"name":"STARTED.json",**pin((OUTPUT/"STARTED.json").read_bytes())}
        evidence.total=evidence.records["STARTED.json"]["bytes"]
        evidence.json("BEFORE_READBACK.json",before)
        FENV_LOADING=True
        try:
            environment=modules["residual_runtime"].Environment(
                metadata,lambda item:checked(item,True),charge)
        finally:FENV_LOADING=False
        def sample(label):
            value=environment.observe(label);evidence.fenv(value)
            return value
        profile=sample("before_problem")
        evidence.json("PREFLIGHT_PROFILE.json",{
            "interpreter":metadata["interpreter"],"version":sys.version,
            "uname":list(os.uname()),"runtime_files":[{k:x[k] for k in
                ("path","bytes","sha256","uid","gid","mode")} for x in metadata["runtime_files"]],
            "fenv_header":metadata["fenv_header"],"first_environment":profile,
            "profile_scope":"literal CPython scalar binary64 on the bound image; no BLAS assumption",
            "audit_scope":"Python audited operations and exact pins, not a new OS sandbox",
            "new_native_target_calls":0,"foreign_fenv_observation_is_counted_separately":True})
        body=modules["bind_residual_inputs"].bind_inputs(protocol,checked,charge)
        budget()
        result=modules["residual_problem"].run_problem(
            body,evidence,modules["residual_gate_core"],COUNTS,budget,sample,
            {k:source["residual_gate_core"][k] for k in ("bytes","sha256")})
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc)[:4000]}
    finally:
        FENV_LOADING=False
        try:
            if environment is not None and evidence is not None and not evidence.poisoned:
                evidence.fenv(environment.observe("ending_profile"))
            after={}
            for item in all_items:after[item["path"]]=pin(checked(item))
            for item in platform_items:checked(item,True)
            need(protocol_path.read_bytes()==p_raw and after==before,"all source/input ending bytes")
            limits();need(not DENIALS,"no rejected audited operation")
            ending=True
            if evidence is not None and not evidence.poisoned:
                evidence.json("AFTER_READBACK.json",after)
        except BaseException as exc:
            ending=False
            ending_error={"type":type(exc).__name__,"message":str(exc)[:4000]}
            error=ending_error if error is None else {"primary":error,"ending":ending_error}
        try:
            if evidence is not None:
                if not evidence.poisoned:
                    for name in ("EVENTS.jsonl","FENV_SAMPLES.jsonl"):
                        if name in evidence.streams:evidence.finish(name)
                partial=evidence.close_all()
                completed=(type(result) is dict and result.get("science_completed") is True)
                passed=(completed and result.get("passed") is True and ending and
                        not error and not DENIALS and not evidence.poisoned and not partial)
                out={"key":KEY,"status":result.get("status") if result else "FAILED_PREFIX_ONLY",
                     "passed":passed,"science_completed":completed,
                     "scientific_result":result,"counts":dict(COUNTS),"reads":dict(READS),
                     "input_and_source_ending_passed":ending,"denials":DENIALS,"error":error,
                     "partial_files":partial,"writer_poisoned":evidence.poisoned,
                     "new_original_Actor_DP_LP_training_calls":0,
                     "candidate_count":COUNTS.get("candidate_payloads_serialized",0),
                     "candidate_payloads_saved":COUNTS.get("candidate_payloads_saved",0),
                     "unreturned_gate_partial_trace_not_available_on_core_exception":True,
                     "counts_on_core_exception_include_completed_tick_calls_only":True,
                     "CPU_self_snapshot_ns":time.process_time_ns(),
                     "CPU_entry_increment_ns":time.process_time_ns()-START_CPU,
                     "wall_entry_ns":time.monotonic_ns()-START_WALL,
                     "wait4_parent_measurement_is_separate_and_overlapping":True,
                     "automatic_retry":False}
                if not evidence.poisoned:
                    evidence.json("OUTPUT_MANIFEST.json",{
                        "files":list(evidence.records.values()),"partial_files":partial,
                        "manifest_and_result_self_excluded":True})
                    evidence.json("RESULT.json",out)
                else:
                    emergency("FAILURE.json",{"key":KEY,"passed":False,"science_completed":False,
                        "error":error,"counts":dict(COUNTS),"writer_poisoned":True,
                        "partial_files":partial,"unknown_unreturned_work_not_claimed_zero":True})
            else:
                out={"key":KEY,"passed":False,"science_completed":False,"error":error,
                     "counts":dict(COUNTS),"denials":DENIALS,"input_and_source_ending_passed":ending}
                emergency("FAILURE.json",out)
        finally:signal.alarm(0)
    print(json.dumps({"key":KEY,"passed":out["passed"],
                     "status":out.get("status","FAILED_PREFIX_ONLY"),
                     "gate_calls":COUNTS.get("gate_calls",0)},sort_keys=True),flush=True)
    return 0 if out["passed"] else 2

if __name__=="__main__":
    raise SystemExit(main())

