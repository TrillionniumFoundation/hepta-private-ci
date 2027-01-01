"""Metadata-only create-once source staging and exact inherited input hashing.
No subprocess, SDK, NumPy, Torch, model, array decode, or numerical core import.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse,base64,hashlib,importlib.metadata,json,os,pathlib,resource,signal,stat,sys,traceback
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-scan-exposure-order-factorial-bd719729-v1")
KEY="wsp-bd719729-scan-exposure-order-metadata-v1"
SUCCESS_DEADLINE=STARTED+60.0
HARD_DEADLINE=STARTED+62.0
OWNED=False

def need(v,m):
    if not v:raise RuntimeError(m)
def stop(sig,frame):raise TimeoutError("metadata bound")
def due():need(time.monotonic()<SUCCESS_DEADLINE,"metadata60s success budget")
def sha(b):return hashlib.sha256(b).hexdigest()
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def describe(p):
    p=pathlib.Path(p);need(p.is_absolute(),"absolute bound path")
    a=p.lstat();need(stat.S_ISREG(a.st_mode) and not p.is_symlink(),"regular no-symlink file")
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024**2),b""):h.update(b);due()
    z=p.lstat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
         (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"file identity changed")
    return {"path":str(p),"bytes":a.st_size,"sha256":h.hexdigest()}
def check(d):
    v=describe(d["path"]);need(v["bytes"]==d["bytes"] and v["sha256"]==d["sha256"],"bound identity")
    return v
def create(p,b):
    p=pathlib.Path(p);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fsync_dir(p.parent);d=describe(p)
    need(d["bytes"]==len(b) and d["sha256"]==sha(b),"write readback")
    return d
def write_json(name,obj):
    return create(ROOT/name,(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode())

def main():
    global OWNED
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT,signal.SIGXCPU):signal.signal(sig,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,HARD_DEADLINE-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    ap=argparse.ArgumentParser();ap.add_argument("--payload-sha256",required=True);args=ap.parse_args()
    raw=sys.stdin.buffer.read(1024**2+1)
    need(len(raw)<=1024**2 and sha(raw)==args.payload_sha256,"exact bounded stdin payload")
    body=json.loads(raw);need(body["schema"]=="hepta.scan-exposure-order.stage-payload.v1"
       and body["key"]==KEY and body["task_root"]==str(ROOT),"fixed staging identity")
    entries=body["files"]
    names={e["path"] for e in entries}
    expected={"source/once_common.py","source/factorial_core.py","source/contrast_counts.py",
      "source/scan_factorial_worker.py","source/run_once_supervisor.py","source/materialize_once.py",
      "ORIGINAL_INPUT_FREEZE.json","SAVED_INPUTS.json","ENVIRONMENT_REQUIREMENTS.json",
      "PROTOCOL_ZH.md","PREPARATION_COSTS.json","SOURCE_DERIVATION.json",
      "RUN_CONFIG.template.json","FINAL_SOURCE_REVIEW.template.json","SOURCE_FREEZE.json"}
    need(len(entries)==len(names)==15 and names==expected,"exact source namespace")
    decoded={}
    for e in entries:
        name=pathlib.PurePosixPath(e["path"])
        need(not name.is_absolute() and ".." not in name.parts,"relative source name")
        b=base64.b64decode(e["base64"],validate=True)
        need(len(b)==e["bytes"] and sha(b)==e["sha256"] and len(b)<=200000,"exact original source bytes")
        decoded[e["path"]]=b
    need(sum(map(len,decoded.values()))<512*1024,"source total cap")
    need(sha(decoded["SOURCE_FREEZE.json"])==body["source_freeze_sha256"],"frozen source body")
    freeze=json.loads(decoded["SOURCE_FREEZE.json"])
    need(freeze["schema"]=="hepta.scan-exposure-order.execution-source-freeze.v1"
       and freeze["revision"]==2,"execution source freeze")
    fr=freeze["files"]
    need(len(fr)==14 and {d["relative_path"] for d in fr}==names-{"SOURCE_FREEZE.json"},"frozen source closure")
    for d in fr:
        b=decoded[d["relative_path"]];need(len(b)==d["bytes"] and sha(b)==d["sha256"],"freeze member bytes")
    prior=json.loads(decoded["ORIGINAL_INPUT_FREEZE.json"])
    need(sha(decoded["ORIGINAL_INPUT_FREEZE.json"])==
      "045daf1f47dc4de3463d6eaefe137ce3651b74c1fa436db814f7a4804737582f"
      and len(prior["files"])==355,"original355 freeze unchanged")
    saved=json.loads(decoded["SAVED_INPUTS.json"])
    need(saved["schema"]=="hepta.scan-exposure-order.bound-inputs.v1"
       and saved["complete_saved_input_plan"] is True and len(saved["files"])==13,"saved13")
    env=json.loads(decoded["ENVIRONMENT_REQUIREMENTS.json"])
    runtime=[d for d in prior["files"] if d["role"].startswith("runtime_key:")]
    need(len(runtime)==92 and env["runtime_key_files"]==runtime,"same original92 runtime anchors")
    need(sys.version==env["python_version"] and sys.platform=="linux" and sys.byteorder=="little"
       and os.path.abspath(sys.executable)==env["python_executable"],"actual original Python environment")
    check(env["python_binary"])
    need(str(pathlib.Path(sys.executable).resolve())==env["python_binary"]["path"],"binary resolved identity")
    need(importlib.metadata.version("numpy")==env["numpy_version"]
       and importlib.metadata.version("torch")==env["torch_version"],"distribution versions without import")
    need(not any(k=="numpy" or k.startswith("numpy.") or k=="torch" or k.startswith("torch.")
                 for k in sys.modules),"zero numerical imports")
    need(not ROOT.exists() and not ROOT.is_symlink() and ROOT.parent.is_dir(),"create-only new task")
    ROOT.mkdir(mode=0o700);OWNED=True;fsync_dir(ROOT.parent)
    write_json("METADATA_INTENT.json",{"schema":"hepta.scan-exposure-order.metadata-intent.v1",
       "key":KEY,"pid":os.getpid(),"payload_sha256":sha(raw),"source_freeze_sha256":body["source_freeze_sha256"],
       "scientific_execution_admitted":False,"no_retry_or_resume":True})
    written=[]
    for name,b in decoded.items():
        p=ROOT/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        written.append(create(p,b))
    compiled=[]
    for name,b in decoded.items():
        if name.endswith(".py"):
            compile(b,str(ROOT/name),"exec");compiled.append(name)
    need(len(compiled)==6,"six source-only compile calls")
    all_inputs=prior["files"]+saved["files"]
    need(len(all_inputs)==len({d["path"] for d in all_inputs})==368,"all368 input path uniqueness")
    before=[check(d) for d in all_inputs]
    for name,b in decoded.items():need((ROOT/name).read_bytes()==b,"source post-readback")
    after=[check(d) for d in all_inputs];need(before==after,"all368 originals preserved")
    cfg=json.loads(decoded["RUN_CONFIG.template.json"])
    need(cfg["execution_admitted"] is False and cfg["single_dispatch_authority"]=="root",
       "source template cannot admit science")
    need(not (ROOT/"execution_once").exists(),"no scientific output namespace")
    need(not any(k=="numpy" or k.startswith("numpy.") or k=="torch" or k.startswith("torch.")
                 for k in sys.modules),"metadata imported numerical module")
    result={"schema":"hepta.scan-exposure-order.metadata-result.v1",
       "status":"completed_source_input_metadata","key":KEY,
       "source_freeze_sha256":body["source_freeze_sha256"],
       "saved_inputs_sha256":sha(decoded["SAVED_INPUTS.json"]),
       "original_input_freeze_sha256":sha(decoded["ORIGINAL_INPUT_FREEZE.json"]),
       "original_files_verified":355,"additional_saved_files_verified":13,
       "all_bound_files_preserved":True,"verified_files":after,"written_sources":written,
       "source_only_compiled":compiled,"numeric_imports":0,"array_decode":0,"models":0,"forward":0,
       "source_execution_admitted":False,
       "actual_environment":{"python":sys.version,"executable":sys.executable,
          "numpy_distribution":importlib.metadata.version("numpy"),
          "torch_distribution":importlib.metadata.version("torch"),
          "affinity":sorted(os.sched_getaffinity(0))},
       "elapsed_before_result_fsync_s":time.monotonic()-STARTED,
       "runtime_scope":env["scope"]}
    rd=write_json("METADATA_RESULT.json",result);due()
    td=write_json("METADATA_TERMINAL.json",{"schema":"hepta.scan-exposure-order.metadata-terminal.v1",
       "status":"completed_pending_external_exit0","result":rd,
       "elapsed_before_terminal_fsync_s":time.monotonic()-STARTED,
       "requires_actual_external_exit0":True,"scientific_execution_admitted":False})
    due();print(json.dumps({"status":"completed_source_input_metadata","result":rd,"terminal":td,
       "elapsed_after_terminal_fsync_s":time.monotonic()-STARTED,"science":0}),flush=True)
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0

if __name__=="__main__":
    try:raise SystemExit(main())
    except BaseException as e:
        if isinstance(e,SystemExit) and e.code==0:raise
        if OWNED:
            try:
                signal.setitimer(signal.ITIMER_REAL,max(.001,HARD_DEADLINE-time.monotonic()))
                write_json("METADATA_FAILURE.json",{"key":KEY,"status":"failed","type":type(e).__name__,
                   "error":str(e),"traceback":traceback.format_exc(),"scientific_execution":0,
                   "no_automatic_retry":True})
            except BaseException:pass
        raise
