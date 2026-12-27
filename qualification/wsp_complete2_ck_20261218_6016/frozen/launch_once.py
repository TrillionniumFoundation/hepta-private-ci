"""One in-process bounded execution, guarded by create-only claim."""
from pathlib import Path
import hashlib,json,os,resource,runpy,shutil,signal,sys,time,traceback
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_pin(pin):
    p=Path(pin["path"]);need(p.is_file() and not p.is_symlink(),"regular pinned file")
    a=p.stat();b=p.read_bytes();z=p.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
         (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"stable pin")
    need((len(b),sha(b))==(pin["bytes"],pin["sha256"]),"pinned bytes")
    return b
def write_new(path,obj):
    b=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def timeout(signum,frame):raise TimeoutError("shared process wall20")
def main():
    start_cpu=time.process_time();start_wall=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,20)
    protocol_path=Path(sys.argv[1]);expected=sys.argv[2]
    raw=protocol_path.read_bytes();need(sha(raw)==expected,"protocol identity")
    p=json.loads(raw)
    need(p["schema"]=="hepta.complete-two-root-ck-protocol.v1","protocol version")
    need(p["budget"]=={"CPU_seconds_hard":10,"wall_seconds_shared":20,"AS_bytes":512<<20,
        "cpu_affinity_count":1,"minimum_free_bytes":32<<20,"output_bytes_max":16<<20},"exact budget")
    need(p["new_execution_requires_parent_review"] is True,"review contract")
    need(str(Path(sys.executable).resolve())==p["python"]["resolved_path"],"same Python path")
    need(sha(Path(sys.executable).resolve().read_bytes())==p["python"]["sha256"],"same Python bytes")
    available=os.sched_getaffinity(0);cpu=p["cpu_affinity"]
    need(cpu in available,"frozen CPU available");os.sched_setaffinity(0,{cpu})
    need(os.sched_getaffinity(0)=={cpu},"one CPU")
    for pin in p["sources"]+p["inputs"]:read_pin(pin)
    need(len({x["role"] for x in p["sources"]})==len(p["sources"]),"unique sources")
    lp=next(x for x in p["sources"] if x["role"]=="launcher")
    need(Path(lp["path"]).resolve()==Path(__file__).resolve(),"same launcher")
    root=Path(p["execution_root"]);need(not root.exists(),"no previous execution")
    need(shutil.disk_usage(root.parent).free>=32<<20,"unchanged32MiB storage gate")
    root.mkdir(exist_ok=False)
    claim={"protocol_sha256":expected,"request_identity":p["request_identity"],
        "argv":sys.argv.copy(),"pid":os.getpid(),"cpu_affinity":list(os.sched_getaffinity(0)),
        "limits":{"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),"AS":list(resource.getrlimit(resource.RLIMIT_AS))},
        "counts_at_claim":{"Boolean_passes":0,"new_value_DP":0,"new_Actor":0,"new_solver":0},
        "started_unix":time.time()}
    write_new(root/"CLAIM.json",claim)
    error=None;code=0
    try:
        w=next(x for x in p["sources"] if x["role"]=="worker")
        sys.argv=[w["path"],str(protocol_path),expected]
        runpy.run_path(w["path"],run_name="__main__")
    except BaseException as exc:
        code=1;error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        write_new(root/"EXECUTION_RECEIPT.json",{
            "protocol_sha256":expected,"request_identity":p["request_identity"],"exit_code":code,
            "CPU_seconds":time.process_time()-start_cpu,"wall_seconds":time.monotonic()-start_wall,
            "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"error":error,
            "limits_apply_to_same_process_before_input_pins":True,"review_is_external_not_inferred_from_receipt":True})
    return code
if __name__=="__main__":raise SystemExit(main())
