"""One original-venv capture process; create-only target and fixed31 Actor budget."""
import time
START=time.monotonic();CPU=time.process_time()
from pathlib import Path
import hashlib,io,json,os,resource,shutil,signal,sys,traceback,zipfile
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def write(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
need(len(sys.argv)==5,"source ZIP, ZIP SHA, protocol SHA, launcher SHA")
need(sha(Path(__file__).read_bytes())==sys.argv[4],"actual launcher identity")
blob=Path(sys.argv[1]).read_bytes();need(0<len(blob)<=262144 and sha(blob)==sys.argv[2],"frozen bounded source ZIP")
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    names=z.namelist();entries=z.infolist()
    need(len(names)==len(set(names))<=32,"bounded unique source members")
    need(all(not x.is_dir() and not Path(x.filename).is_absolute() and ".." not in Path(x.filename).parts
             and x.file_size<=1048576 for x in entries) and sum(x.file_size for x in entries)<=2097152,
         "safe bounded ordinary source members")
    records=json.loads(z.read("SOURCE_BUNDLE_MANIFEST.json"))["files"];pins={x["path"]:x for x in records}
    need(len(pins)==len(records) and set(names)==set(pins)|{"SOURCE_BUNDLE_MANIFEST.json"},"complete bundle manifest")
    contents={}
    for name,pin in pins.items():
        b=z.read(name);need((len(b),sha(b))==(pin["bytes"],pin["sha256"]),"source member "+name);contents[name]=b
    raw=contents["PROTOCOL_FROZEN.json"];need(sha(raw)==sys.argv[3],"frozen protocol")
    p=json.loads(raw);need(p["schema"]=="hepta.closed31-original-Actor-capture-execution.v1","one intended protocol")
    need(p["launcher"]["sha256"]==sys.argv[4] and contents["launch_once.py"]==Path(__file__).read_bytes(),"protocol binds launcher")
    root=Path(p["execution_root"])
    need(str(root)=="/tmp/wsp601614-closed31-hcapture-merge-20261218-v1" and not root.exists(),"unique create-only identity")
    need(p["limits"]=={"CPU_seconds_hard":30,"AS_bytes":536870912,"wall_seconds":60,
         "individual_output_bytes":2097152,"total_output_bytes":8388608,
         "minimum_free_bytes":16777216,"original_affinity":list(range(48))},"fixed resource budget")
    need(p["required_real_Actor_calls"]==31 and p["old_H_rows_reused"]==2241
         and p["existing_roots_not_recaptured"]==3 and p["combined_rows"]==2272,"fixed capture/merge scope")
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.executable==p["python_executable"],
         "original venv -I -B")
    need(shutil.disk_usage("/tmp").free>=16777216,"original host free-space gate")
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):os.environ[k]="1"
    resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152));os.sched_setaffinity(0,set(range(48)))
    need(sorted(os.sched_getaffinity(0))==list(range(48)),"original affinity0..47, not one physical core")
    def expired(signum,frame):raise TimeoutError("capture shared-process wall60")
    signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,max(.001,60-(time.monotonic()-START)))
    root.mkdir(mode=0o700);payload=root/"source_payload";payload.mkdir()
    for name,b in contents.items():write(payload/name,b)
    write(payload/"SOURCE_BUNDLE_MANIFEST.json",z.read("SOURCE_BUNDLE_MANIFEST.json"))
write(root/"LAUNCH_CLAIM.json",canonical({"bundle_sha256":sha(blob),"protocol_sha256":sha(raw),
 "launcher_sha256":sys.argv[4],"automatic_retry":False,"new_Actor_budget":31,"old_H_reused":2241,"before_worker_new_Actor":0})+b"\n")
code=1;error=None;worker={}
try:
    sys.path.insert(0,str(payload/"source"))
    worker={"__name__":"closed31_capture_worker","__file__":str(payload/"source/capture31_merge.py")}
    exec(compile(contents["source/capture31_merge.py"],str(payload/"source/capture31_merge.py"),"exec"),worker)
    code=worker["entry"](p,payload,sha(raw))
except BaseException as e:error={"error":repr(e),"traceback":traceback.format_exc()}
rp=root/"output/RESULT.json"
receipt={"schema":"hepta.closed31-capture-execution-receipt.v1","protocol_sha256":sha(raw),"bundle_sha256":sha(blob),
 "launcher_sha256":sys.argv[4],"exit_code":code,"error":error,"counts":worker.get("COUNTS",{}),
 "CPU_seconds":time.process_time()-CPU,"process_total_CPU_seconds":time.process_time(),
 "wall_seconds":time.monotonic()-START,"maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
 "result_sha256":sha(rp.read_bytes()) if rp.is_file() else None,"automatic_retry":False,
 "single_process_shared_limits":True,"original_affinity_preserved":sorted(os.sched_getaffinity(0))==list(range(48))}
write(root/"EXECUTION_RECEIPT.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(code)

