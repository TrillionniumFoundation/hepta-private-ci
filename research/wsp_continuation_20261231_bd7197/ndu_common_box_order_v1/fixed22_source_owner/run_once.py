#!/usr/bin/env python3
"""Bounded single-use owner for the frozen common-box twenty-two cases."""
import os,sys,time,signal,resource
START=time.monotonic()
def terminate(sig,frame): os._exit(124 if sig==signal.SIGALRM else 152)
signal.signal(signal.SIGALRM,terminate);signal.signal(signal.SIGXCPU,terminate)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(98304,98304));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.setitimer(signal.ITIMER_REAL,max(.001,START+8-time.monotonic()))
import hashlib,importlib,json,pathlib,stat,types
ROOT=pathlib.Path("/dev/shm/bd719729_wsp/ndu_common_box22_owner_v1")
RUN="wsp-bd719729-ndu-common-box-fixed22-once-v1"
RUNTIME_NAMES=("fractions","decimal","numbers","math","json","json.decoder","json.encoder","json.scanner","hashlib","os","pathlib","signal","resource","importlib.util","types","stat","io","struct","re","re._compiler","re._parser","re._constants","enum","collections","collections.abc","functools","operator","_decimal","_hashlib","_json","_struct")
READ=0; WRITTEN=0; RECORDS=0; OUT=None; RECORD_FD=None; TARGET_ENTRIES=0; TARGET_RETURNS=0; TARGET_LOADS=0; FROZEN={}
def need(ok,message):
    if not ok: raise ValueError(message)
def due():
    need(time.monotonic()-START<7,"WORK_DEADLINE")
def digest(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path,cap=33554432):
    global READ
    p=pathlib.Path(path);need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_INPUT")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size<=cap,"BOUNDED_REGULAR_FILE")
        parts=[];total=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            total+=len(b);READ+=len(b);need(total<=cap and READ<=192<<20,"READ_LIMIT");parts.append(b)
        z=os.fstat(fd);need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and total==a.st_size,"STABLE_READ")
        return b"".join(parts)
    finally:os.close(fd)
def wire(o): return (json.dumps(o,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def write_all(fd,raw):
    view=memoryview(raw);offset=0
    while offset<len(view):
        written=os.write(fd,view[offset:]);need(written>0,"FULL_WRITE_PROGRESS");offset+=written
    os.fsync(fd)
def save(name,raw):
    global WRITTEN
    need(OUT is not None and pathlib.Path(name).name==name and isinstance(raw,bytes) and len(raw)<=98304,"OUTPUT_NAME_CAP")
    WRITTEN+=len(raw);need(WRITTEN<=131072,"OUTPUT_TOTAL")
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:write_all(fd,raw)
    finally:os.close(fd)
    fsync_dir(OUT);need(read(OUT/name,98304)==raw,"OUTPUT_READBACK")
    return {"path":name,**digest(raw)}
def source_check(want):
    raw=read(ROOT/"SOURCE_FREEZE.json",65536);need(digest(raw)["sha256"]==want,"SOURCE_FREEZE_SHA")
    sf=json.loads(raw);need(sf["execution_id"]==RUN and 1<=len(sf["files"])<=32,"SOURCE_FREEZE_SCOPE")
    seen=set();total=0
    for d in sf["files"]:
        p=pathlib.PurePosixPath(d["path"]);need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==d["path"] and d["path"] not in seen,"SOURCE_PATH")
        seen.add(d["path"]);b=read(ROOT/d["path"],262144);need(digest(b)=={k:d[k] for k in ("bytes","sha256")},"SOURCE_HASH");total+=len(b)
    need(total<=2<<20 and {"run_once.py","root_outer.py","component/source/exact_box_monotonicity.py","fixture_runner.py","component/FIXED_CASES.json"}<=seen,"SOURCE_CLOSURE")
    return sf
def observe_runtime():
    modules={}
    for name in RUNTIME_NAMES:
        m=importlib.import_module(name);f=getattr(m,"__file__",None)
        modules[name]={"kind":"file","nominal":f,"regular":str(pathlib.Path(f).resolve(strict=True))} if f else {"kind":"builtin_or_frozen","origin":getattr(m.__spec__,"origin",None)}
    return {"python":sys.version,"implementation":sys.implementation.name,"byteorder":sys.byteorder,"executable":str(pathlib.Path(sys.executable).resolve(strict=True)),"modules":modules}
def runtime_keys(ob):
    paths={ob["executable"]}|{v["regular"] for v in ob["modules"].values() if v["kind"]=="file"}
    need(len(paths)<=64,"RUNTIME_PATH_COUNT")
    keys=[{"path":p,**digest(read(pathlib.Path(p)))} for p in sorted(paths)]
    need(sum(d["bytes"] for d in keys)<=64<<20,"RUNTIME_BYTE_COUNT")
    return keys
def check_env(env):
    ob=observe_runtime();need(ob==env["identity"],"RUNTIME_IDENTITY")
    need(runtime_keys(ob)==env["key_files"],"RUNTIME_FILES")
    cpu=env["selected_cpu"];need(cpu in os.sched_getaffinity(0),"CPU_AVAILABLE")
    os.sched_setaffinity(0,{cpu});need(os.sched_getaffinity(0)=={cpu},"ONE_CPU")
def metadata(key):
    global OUT
    sf=source_check(key);ob=observe_runtime();keys=runtime_keys(ob)
    OUT=ROOT/"metadata_once";OUT.mkdir(mode=0o700);fsync_dir(ROOT)
    env={"schema":"hepta.box22.environment.v1","execution_id":RUN,"identity":ob,"key_files":keys,"selected_cpu":min(os.sched_getaffinity(0)),"complete_OS_libc_closure":False}
    ed=save("ENVIRONMENT.json",wire(env));source_check(key);check_env(env)
    result=save("METADATA_RESULT.json",wire({"execution_id":RUN,"environment":ed,"source_files":len(sf["files"]),"runtime_key_files":len(keys),"source_and_runtime_postchecks":True,"target_imports":0,"target_calls":0}))
    due();print(json.dumps({"metadata":result,"environment":ed,"target_execution":False}),flush=True)
def audit_hook(event,args):
    blocked=("numpy","scipy","torch","random","secrets","socket","_socket","ssl","requests","urllib","http","subprocess","multiprocessing","ctypes")
    if event=="import" and args:
        n=str(args[0]);need(not any(n==p or n.startswith(p+".") for p in blocked),"FORBIDDEN_IMPORT")
    need(not event.startswith(("socket.","subprocess.","ctypes.")) and event not in ("os.system","os.fork","os.forkpty","os.posix_spawn","os.exec"),"FORBIDDEN_EFFECT")
    if event=="open" and len(args)>=3 and isinstance(args[2],int) and args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
        p=pathlib.Path(args[0]) if isinstance(args[0],str) else None;need(p is not None and p.is_absolute() and p.parent==OUT,"WRITE_OUTSIDE_OUTPUT")
def load_target(path,name):
    global TARGET_LOADS
    need(name not in sys.modules,"FRESH_MODULE")
    m=types.ModuleType(name);m.__file__=str(ROOT/path);raw=read(ROOT/path,65536)
    need(path in FROZEN and digest(raw)=={k:FROZEN[path][k] for k in ("bytes","sha256")},"CONSUMED_SOURCE_HASH")
    code=compile(raw,m.__file__,"exec",dont_inherit=True,optimize=0);sys.modules[name]=m
    exec(code,m.__dict__);TARGET_LOADS+=1;need(sys.modules[name] is m and m.__file__==str(ROOT/path),"MODULE_IDENTITY")
    return m
def emit(raw):
    global RECORDS,WRITTEN
    due();need(type(raw) is bytes and len(raw)<=16384 and raw.endswith(b"\n") and RECORDS<22,"RECORD_BOUND")
    WRITTEN+=len(raw);need(WRITTEN<=131072,"OUTPUT_TOTAL")
    need(RECORD_FD is not None,"OPEN_RECORD_FD");write_all(RECORD_FD,raw);RECORDS+=1
def run(key):
    global OUT,RECORD_FD,TARGET_ENTRIES,TARGET_RETURNS,FROZEN
    raw=read(ROOT/"ROOT_ADMISSION.json",32768);need(digest(raw)["sha256"]==key,"ROOT_ADMISSION_SHA")
    a=json.loads(raw);need(a["execution_id"]==RUN and a["fixed22_execution_admitted"] is True and a["actual_model_or_policy_adoption"] is False and a["automatic_retry"] is False,"EXACT_ROOT_SCOPE")
    sf=source_check(a["source_freeze_sha256"])
    FROZEN={d["path"]:d for d in sf["files"]}
    er=read(ROOT/"metadata_once/ENVIRONMENT.json",65536);need(digest(er)["sha256"]==a["environment_sha256"],"ENVIRONMENT_SHA");env=json.loads(er);check_env(env)
    peer=read(ROOT/"INDEPENDENT_OWNER_REVIEW.json",65536);need(digest(peer)["sha256"]==a["peer_review_sha256"],"PEER_SHA")
    po=json.loads(peer);need(po["review_pass"] is True and po["source_freeze_sha256"]==a["source_freeze_sha256"] and po["owner_source_sha256"]==digest(read(ROOT/"run_once.py",65536))["sha256"],"PEER_BINDING")
    outer=read(ROOT/"OUTER_CONTRACT.json",65536);need(digest(outer)["sha256"]==a["outer_contract_sha256"],"OUTER_SHA")
    oo=json.loads(outer);need(oo["wall_seconds"]==10 and oo["runner_sha256"]==digest(read(ROOT/"root_outer.py",65536))["sha256"],"OUTER_BINDING")
    OUT=ROOT/"actual_once";OUT.mkdir(mode=0o700);fsync_dir(ROOT)
    save("INTENT.json",wire({"execution_id":RUN,"admission_sha256":key,"fixed_target_API_calls":22,"expected_returns":16,"expected_ValueErrors":6,"target_internal_calls":"NOT_INSTRUMENTED","external_exit_required":True,"cpu_limit":[5,6],"AS_bytes":128<<20,"work_stop_s":7,"direct_exit_alarm_s":8,"outer_deadline_s":10}))
    sys.addaudithook(audit_hook)
    c=load_target("component/source/exact_box_monotonicity.py","_frozen_box22_component")
    f=load_target("fixture_runner.py","_frozen_box22_fixture")
    need(c.Fraction is sys.modules["fractions"].Fraction and TARGET_LOADS==2,"ORIGINAL_FRACTION_LINK")
    fixture=read(ROOT/"component/FIXED_CASES.json",65536)
    RECORD_FD=os.open(OUT/"RECORDS.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    fsync_dir(OUT)
    TARGET_ENTRIES+=1;answer=f.execute_fixed_cases(c,fixture,emit);TARGET_RETURNS+=1
    os.fsync(RECORD_FD);os.close(RECORD_FD);RECORD_FD=None
    need(RECORDS==22 and answer["counts"]["api_returns"]==16 and answer["counts"]["expected_rejections_completed"]==6,"EXACT_COUNTS")
    source_check(a["source_freeze_sha256"]);check_env(env)
    result=save("RESULT.json",wire({"schema":"hepta.box22.actual-result.v1","execution_id":RUN,"status":"COMPLETED_PENDING_EXTERNAL_EXIT","summary":answer,"target_entries":TARGET_ENTRIES,"target_returns":TARGET_RETURNS,"source_loads":TARGET_LOADS,"records":RECORDS,"source_runtime_postchecks":True,"wall_prefix":time.monotonic()-START,"CPU_from_process_origin":time.process_time(),"external_exit_required":True,"actual_task_covered":False,"production_adoption":False}))
    save("TERMINAL.json",wire({"execution_id":RUN,"intended_exit":0,"result":result,"actual_external_exit_required":True}))
    descriptors=[{"path":p.name,**digest(read(p,98304))} for p in sorted(OUT.iterdir())]
    save("ARTIFACT_MANIFEST.json",wire({"schema":"hepta.box22.actual-manifest.v1","execution_id":RUN,"files":descriptors,"excluded_self":"ARTIFACT_MANIFEST.json","external_exit_required":True}))
    members=list(OUT.iterdir());need(len(members)<=32 and all(p.is_file() and not p.is_symlink() for p in members) and sum(p.stat().st_size for p in members)<=131072,"FINAL_TREE_BOUND")
    fsync_dir(OUT);due();need(time.process_time()<5,"FINAL_CPU")
    print(json.dumps({"result":result,"files":len(members),"records":RECORDS,"intended_exit":0}),flush=True)
if __name__=="__main__":
    rc=1
    try:
        need(ROOT==pathlib.Path(__file__).resolve().parent and sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1 and sys.flags.optimize==0,"FIXED_ENTRY")
        need(len(sys.argv)==3 and sys.argv[1] in ("metadata","run"),"FIXED_ARGUMENTS")
        if sys.argv[1]=="metadata":metadata(sys.argv[2])
        else:run(sys.argv[2])
        rc=0
    except BaseException as e:
        fail={"execution_id":RUN,"status":"FAILED","error_type":type(e).__name__,"error":str(e)[:2048],"records_complete_lower_bound":RECORDS,"target_entries":TARGET_ENTRIES,"target_returns":TARGET_RETURNS,"unreturned_internal_work":"UNKNOWN","automatic_retry":False}
        if RECORD_FD is not None:
            try:os.fsync(RECORD_FD);os.close(RECORD_FD)
            except BaseException:pass
        if OUT is not None:
            try:save("FAILURE.json",wire(fail))
            except BaseException:pass
        print(json.dumps(fail),file=sys.stderr,flush=True)
    raise SystemExit(rc)
