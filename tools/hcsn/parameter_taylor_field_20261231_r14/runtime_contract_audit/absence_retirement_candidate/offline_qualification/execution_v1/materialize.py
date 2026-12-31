import time
START=time.monotonic()
import os,resource,signal
resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,20)
os.sched_setaffinity(0,{2})
os.umask(0o077)
import hashlib,json,sys,stat,uuid
from pathlib import Path
EXPECTED="627c6c7eccf4be957b718faf441089cadaf9d7722fd2a1c636e27f400a147c4e"
BASE=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r14-absence-offline-629f-20261231-v1")
result={"execution_id":str(uuid.uuid4()),"kind":"source_materialization_only","accepted":False,
        "candidate_imports":0,"provider_calls":0,"science":0,"files":[],"failures":[]}
receipt=None
def need(ok,code):
    if not ok:raise ValueError(code)
def save():
    if receipt is not None:
        raw=json.dumps(result,sort_keys=True,indent=2).encode()+b"\n"
        temporary=receipt.with_suffix(".pending")
        with temporary.open("wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(temporary,receipt)
try:
    raw=sys.stdin.buffer.read(1048577)
    need(len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()==EXPECTED,"INPUT_BUNDLE_IDENTITY")
    value=json.loads(raw)
    need(value["root"]==str(BASE) and len(value["files"])==43,"BUNDLE_ROOT_OR_COUNT")
    need(BASE.parent.resolve(strict=True)==BASE.parent,"PARENT_CANONICAL")
    free=os.statvfs(BASE.parent)
    result["free_bytes_before"]=free.f_bavail*free.f_frsize
    need(result["free_bytes_before"]>=sum(x["bytes"] for x in value["files"])+2*1024*1024,"CAPACITY")
    mounts=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left,right=line.split(" - ",1);parts=left.split()
        mount=Path(parts[4].replace("\\040"," "))
        if BASE.parent==mount or mount in BASE.parent.parents:
            mounts.append((len(mount.parts),right.split()[0],str(mount)))
    need(mounts,"MOUNTINFO")
    result["mount"]=max(mounts)
    need(result["mount"][1] not in ("tmpfs","ramfs"),"PERSISTENT_FILESYSTEM_REQUIRED")
    BASE.mkdir(mode=0o700,exist_ok=False)
    receipt=BASE/"MATERIALIZATION.json"
    result["phase"]="writing";save()
    names=set()
    for item in value["files"]:
        path=Path(item["path"])
        need(not path.is_absolute() and ".." not in path.parts and str(path) not in names,"FILE_PATH")
        names.add(str(path));data=item["content"].encode()
        need(len(data)==item["bytes"] and hashlib.sha256(data).hexdigest()==item["sha256"],"FILE_IDENTITY")
        destination=BASE/"tree"/path
        row={"path":str(path),"bytes":len(data),"sha256":item["sha256"],"write_attempted":True,"completed":False}
        result["files"].append(row);save()
        destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        need(destination.parent.resolve(strict=True)==destination.parent,"DESTINATION_CANONICAL")
        with destination.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        need(destination.read_bytes()==data,"FILE_READBACK")
        row["completed"]=True;save()
    result["accepted"]=all(x["completed"] for x in result["files"]) and len(result["files"])==43
    result["phase"]="complete"
except BaseException as exc:
    result["failures"].append({"type":type(exc).__name__,"code":str(exc) if isinstance(exc,ValueError) else None})
    result["phase"]="failed"
finally:
    result["elapsed_seconds"]=time.monotonic()-START
    result["cpu_affinity"]=sorted(os.sched_getaffinity(0))
    result["rlimit_as"]=list(resource.getrlimit(resource.RLIMIT_AS))
    result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    save()
    print(json.dumps({"accepted":result["accepted"],"execution_id":result["execution_id"],
        "receipt":str(receipt),"completed_files":sum(x["completed"] for x in result["files"]),
        "elapsed_seconds":result["elapsed_seconds"],"failures":result["failures"]},sort_keys=True),flush=True)
raise SystemExit(0 if result["accepted"] else 2)
