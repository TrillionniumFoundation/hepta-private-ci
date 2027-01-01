"""Root-only create-only bindings after real metadata and independent source review."""
import time
START_NS=time.monotonic_ns()
import hashlib,json,os,resource,signal,stat,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ndu-u512-bound-bd719729-v1")
PYTHON="/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
def need(v,c):
    if not v:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def read(p):
    p=Path(p);need(p.resolve()==p and p.is_relative_to(ROOT),"ONLY_NEW_TASK_METADATA")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size<=8*1024**2,"METADATA_EXTENT")
        with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(8*1024**2+1)
        z=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b)==a.st_size,
             "STABLE_METADATA_BYTES")
    finally:os.close(fd)
    return b,{"path":str(p),"bytes":len(b),"sha256":sha(b)}
def create(name,b):
    p=ROOT/name;need(p.resolve()==p and len(b)<=8*1024**2,"BOUND_NEW_FILE")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    raw,d=read(p);need(raw==b,"BOUND_FSYNC_READBACK");return d
def main():
    def stop(*_):raise TimeoutError("NDU Root binding metadata budget")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    deadline=START_NS+15_000_000_000
    signal.setitimer(signal.ITIMER_REAL,max(.001,(deadline-time.monotonic_ns())/1e9))
    resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.umask(0o077)
    need(sys.executable==PYTHON and sys.flags.isolated and sys.dont_write_bytecode,"FIXED_ROOT_BINDING_PYTHON")
    raw=sys.stdin.buffer.read(1048577);need(len(raw)<=1048576,"ROOT_BINDING_MAX_INPUT")
    p=json.loads(raw)
    need(p["schema"]=="hepta.ndu-u512.root-binding-payload.v1" and
         p["root_authorized_one_scientific_execution"] is True and
         p["production_adoption_admitted"] is False,"ROOT_EXPLICIT_AUTHORITY_ONLY")
    sfraw,sf=read(ROOT/"SOURCE_FREEZE.json")
    need(sf["sha256"]==p["source_freeze_sha256"],"ROOT_FIXED_SOURCE_FREEZE")
    f=json.loads(sfraw);need(f["schema"]=="hepta.ndu-u512.source-freeze.v1" and
        f["scientific_execution_admitted"] is False,"UNMODIFIED_SOURCE_ONLY_FREEZE")
    for row in f["files"]:
        data,d=read(ROOT/row["path"])
        need(d["bytes"]==row["bytes"] and d["sha256"]==row["sha256"],"ALL_SOURCE_BYTES_MATCH")
    mr,md=read(ROOT/"metadata_once/RESULT.json");mt,mtd=read(ROOT/"metadata_once/TERMINAL.json")
    m=json.loads(mr);t=json.loads(mt)
    need(m["schema"]=="hepta.ndu-u512.actual-metadata.v1" and m["metadata_pass"] is True and
         m["source_freeze_sha256"]==sf["sha256"] and t["exit_code_planned"]==0 and t["error"] is None,
         "ACTUAL_METADATA_INTERNAL_RESULT")
    rr=p["independent_source_review"];rv=rr["content"].encode("utf-8")
    need(len(rv)==rr["bytes"] and sha(rv)==rr["sha256"],"COMPLETE_REVIEW_RAW_IDENTITY")
    r=json.loads(rv);need(r["schema"]=="hepta.ndu-u512.independent-source-review.v1" and
       r["review_pass"] is True and r["source_freeze_sha256"]==sf["sha256"],"REAL_INDEPENDENT_REVIEW")
    eo=p["metadata_external_observation"];er=eo["content"].encode("utf-8")
    need(len(er)==eo["bytes"] and sha(er)==eo["sha256"],"EXTERNAL_OBSERVATION_RAW_IDENTITY")
    e=json.loads(er);need(e["schema"]=="hepta.ndu-u512.metadata-external-observation.v1" and
       e["authoritative_exit_code"]==0 and e["terminal_confirmed"] is True and
       e["actual_result_sha256"]==md["sha256"] and e["actual_terminal_sha256"]==mtd["sha256"],
       "ROOT_REAL_PROVIDER_EXIT_BINDING")
    need(not (Path(str(ROOT)+".qualification_once")).exists(),"NO_PRIOR_QUALIFICATION_NAMESPACE")
    intent=create("ROOT_BINDING_INTENT.json",wire({"schema":"hepta.ndu-u512.root-binding-intent.v1",
       "payload_sha256":sha(raw),"source_freeze":sf,"metadata":md,"review_sha256":rr["sha256"],
       "root_authorized_one_scientific_execution":True,"executes_science":False,"retry":False}))
    review=create("INDEPENDENT_SOURCE_REVIEW.json",rv)
    observation=create("METADATA_EXTERNAL_OBSERVATION.json",er)
    config={"schema":"hepta.ndu-u512.run-config.v1","phase":"qualification",
       "source_root":str(ROOT),"run_root":str(ROOT)+".qualification_once","source_freeze":sf,
       "actual_metadata":md,"metadata_external_observation":observation,"source_review":review,
       "execution_id":"wsp-ndu-u512-bd719729-qualification-v1","production_adoption_admitted":False}
    cd=create("RUN_QUALIFICATION_CONFIG.json",wire(config))
    admission={"schema":"hepta.ndu-u512.root-admission.v1","phase":"qualification",
       "run_config_sha256":cd["sha256"],"source_freeze_sha256":sf["sha256"],
       "actual_metadata_sha256":md["sha256"],"source_review_sha256":review["sha256"],
       "metadata_external_observation_sha256":observation["sha256"],
       "scientific_execution_admitted":True,"production_adoption_admitted":False,
       "target_scope":"only original16 host cases /9 Core cases twice /2 compiles",
       "new_policy_acceptance":False,"automatic_retry":False}
    ad=create("ROOT_QUALIFICATION_ADMISSION.json",wire(admission))
    request={"host":"rog","executable":PYTHON,"args":["-I","-B",
       str(ROOT/"source/run_supervisor.py"),"--phase","qualification",
       "--config",cd["path"],"--config_sha256",cd["sha256"],
       "--admission",ad["path"],"--admission_sha256",ad["sha256"]],
       "cwd":str(ROOT),"env":{"PYTHONHASHSEED":"0","PYTHONDONTWRITEBYTECODE":"1","LC_ALL":"C.UTF-8"},
       "idempotency_key":"wsp-ndu-u512-bd719729-qualification-v1-once",
       "timeout_seconds":125,"cpu_quota_percent":100,"memory_max_bytes":1073741824,"nice":15}
    req=create("ROOT_SCIENCE_REQUEST.json",wire(request))
    create("ROOT_BINDING_RECEIPT.json",wire({"schema":"hepta.ndu-u512.root-binding-receipt.v1",
       "root_binding_pass":True,"intent":intent,"config":cd,"admission":ad,"request":req,
       "review":review,"metadata_external_observation":observation,
       "SDK_imports":0,"science_dispatched":False,"actual_outer_exit_required":True,
       "elapsed_before_receipt_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9}))
    need(time.monotonic_ns()<deadline,"ROOT_BINDING_FSYNC_DEADLINE")
    print(json.dumps({"config":cd,"admission":ad,"request":req,"science_dispatched":False},sort_keys=True))
    return 0
if __name__=="__main__":raise SystemExit(main())
