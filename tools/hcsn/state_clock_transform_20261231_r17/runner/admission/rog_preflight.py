"""R17 ordinary ROG admission; no scientific module imports or execution."""
import time
START=time.monotonic()
import os,sys,signal,resource
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,20-(time.monotonic()-START))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import pathlib,json,hashlib,stat,uuid,datetime
BASE=pathlib.Path.home()/"work/hcsn-audit-3c210f35677b"
REQUEST="hcsn-state-clock-transform-r17-20261231-v1"
PAYLOAD=BASE/"r17_payload_rog_d671c891_20261231.py"
ARTIFACTS=BASE/"r17-rog-artifacts-20261231-v1"
RECEIPT=BASE/"r17_rog_preflight_20261231_v1.json"
r={"schema":"hepta.hcsn.r17.rog-preflight.v1","execution_id":str(uuid.uuid4()),
   "request_id":REQUEST,"scientific_calls":0,"accepted":False,"failures":[],
   "artifact_directory_created":False,"observed_at_UTC":datetime.datetime.now(datetime.timezone.utc).isoformat()}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
try:
    need(sys.platform.startswith("linux") and sys.implementation.name=="cpython"
         and sys.version_info.major==3 and 12<=sys.version_info.minor<=14,"Supported interpreter")
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,"Isolated no-bytecode Python")
    need(BASE.resolve(strict=True)==BASE and BASE.is_dir(),"Canonical existing base")
    for p in BASE.parents:need(not p.is_symlink(),"No symlink parent")
    allowed=sorted(os.sched_getaffinity(0));r["inherited_affinity"]=allowed
    need(0 in allowed,"CPU0 available in inherited affinity");os.sched_setaffinity(0,{0})
    need(PAYLOAD.is_file() and not PAYLOAD.is_symlink(),"Regular payload")
    a=PAYLOAD.stat();need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==138505,"Exact unaliased payload")
    b=PAYLOAD.read_bytes();z=PAYLOAD.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),"Stable payload")
    r["payload"]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    need(r["payload"]=={"bytes":138505,"sha256":"7295b18004344887608554a7abd0d2837d9f5bb543707cc4a89603e3252104c6"},"Frozen ROG variant")
    mounts=[]
    for line in pathlib.Path("/proc/self/mountinfo").read_text().splitlines():
        front,back=line.split(" - ",1)
        m=pathlib.Path(front.split()[4].replace("\\040"," ").replace("\\134","\\"))
        if BASE==m or m in BASE.parents:mounts.append((len(str(m)),str(m),back.split()[0]))
    need(mounts,"Mount observed");largest=max(x[0] for x in mounts)
    selected=[x for x in mounts if x[0]==largest];need(len(selected)==1,"Unambiguous longest mount")
    _,mount,filesystem=selected[0];need(filesystem not in {"tmpfs","ramfs","devtmpfs","hugetlbfs","overlay"},"Persistent backing")
    fs=os.statvfs(BASE);available=fs.f_bavail*fs.f_frsize
    r["storage"]={"mount":mount,"filesystem":filesystem,"available_bytes":available}
    need(available>=128<<20,"128MiB writable capacity")
    mem={}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        key,rest=line.split(":",1)
        if key in {"MemAvailable","MemTotal"}:mem[key]=int(rest.split()[0])*1024
    r["memory_observation"]=mem;need(mem["MemAvailable"]>=512<<20,"512MiB observed host headroom")
    for path in (BASE/REQUEST,BASE/(REQUEST+"-bootstrap"),ARTIFACTS,RECEIPT):
        need(not path.exists(),"Existing owned identity must be recovered")
    ARTIFACTS.mkdir(mode=0o700);r["artifact_directory_created"]=True
    r["artifact_directory"]=str(ARTIFACTS)
    r["accepted"]=True
except BaseException as e:r["failures"].append({"type":type(e).__name__,"message":str(e)})
r["elapsed_seconds"]=time.monotonic()-START
r["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"AS":list(resource.getrlimit(resource.RLIMIT_AS)),
                "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),"CORE":list(resource.getrlimit(resource.RLIMIT_CORE))}
raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
try:
    with RECEIPT.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(RECEIPT.read_bytes()==raw,"Preflight full byte readback")
except BaseException as e:
    r["accepted"]=False;r["receipt_error"]={"type":type(e).__name__,"message":str(e)}
print(json.dumps(r,sort_keys=True),flush=True)
raise SystemExit(0 if r["accepted"] else 2)
