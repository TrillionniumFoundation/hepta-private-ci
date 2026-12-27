import hashlib, json, os, stat, sys, time, warnings
from pathlib import Path
DIAG_STARTED=time.monotonic()
DIAG_SOURCE=Path("/dev/shm/ndu-fit64-risk-oracle-run-282018167c22-v1/source_v1")
DIAG_PIN={"bytes":1416,"sha256":"c8ce755972c485d4bad7ced3c18332905a70baa0283a900da3ac9ee8cebf9c9f"}
def diag_need(ok,why):
    if not ok: raise ValueError(why)
def diag_stamp(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def diag_read(path,p):
    diag_need(time.monotonic()-DIAG_STARTED<45,"diagnostic deadline")
    diag_need(path.resolve(strict=True)==path and not any(x.is_symlink() for x in (path,*path.parents)),"canonical source")
    s=path.lstat()
    diag_need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.getuid() and s.st_size==p["bytes"] and s.st_size<=131072,"bounded source")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        diag_need(diag_stamp(os.fstat(fd))==diag_stamp(s),"opened source")
        parts=[];total=0
        while total<=s.st_size:
            part=os.read(fd,min(65536,s.st_size-total+1))
            if not part: break
            total+=len(part);parts.append(part)
        raw=b"".join(parts)
        diag_need(total==s.st_size and hashlib.sha256(raw).hexdigest()==p["sha256"] and diag_stamp(os.fstat(fd))==diag_stamp(s) and diag_stamp(path.lstat())==diag_stamp(s),"whole stable source")
        return raw
    finally:
        os.close(fd)
DIAG_FREEZE=json.loads(diag_read(DIAG_SOURCE/"SOURCE_FREEZE.json",DIAG_PIN))
diag_need(len(DIAG_FREEZE["files"])==9 and set(os.listdir(DIAG_SOURCE))==set(DIAG_FREEZE["files"])|{"SOURCE_FREEZE.json"},"exact10 sources")
DIAG_BYTES={n:diag_read(DIAG_SOURCE/n,p) for n,p in DIAG_FREEZE["files"].items()}
diag_need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1,"isolated")
# Load the exact definitions into this main module. The launch guard is false.
__file__=str(DIAG_SOURCE/"risk_start.py")
__name__="hepta_readonly_runtime_diagnostic"
exec(compile(DIAG_BYTES["risk_start.py"],__file__,"exec"),globals())
__name__="__main__"
sys.path[:]=[str(DIAG_SOURCE),"/usr/lib/python314.zip","/usr/lib/python3.14","/usr/lib/python3.14/lib-dynload"]
import risk_entry
DIAG_ORACLE=risk_entry.import_pinned("finite_risk_oracle",DIAG_FREEZE)
DIAG_CLOCK=risk_entry.import_pinned("common_clock_reference",DIAG_FREEZE)
DIAG_ADAPTER=risk_entry.import_pinned("fit64_risk_oracle_adapter",DIAG_FREEZE)
DIAG_BEFORE=set(sys.modules)
DIAG_OUT={}
DIAG_ERROR=None
try:
    risk_entry.risk_runtime.snapshot(time.monotonic()+30,DIAG_OUT)
except BaseException as exc:
    DIAG_ERROR={"type":type(exc).__name__,"message":str(exc)}
DIAG_AFTER=set(sys.modules)
DIAG_ADDED=sorted(DIAG_AFTER-DIAG_BEFORE)
DIAG_ORIGINS={n:{"file":getattr(sys.modules[n],"__file__",None),"origin":getattr(getattr(sys.modules[n],"__spec__",None),"origin",None)} for n in DIAG_ADDED}
diag_need(RECORD["science"]["attempts"]==RECORD["science"]["returns"]==0 and not CREATED,"no science or output files")
diag_need(IO["opens"]==IO["closes"] and not CLEANUP,"closed diagnostic reads")
print(json.dumps({"schema":"hepta.fit64.runtime-warnings-preload-readonly-verification.v1","snapshot_error":DIAG_ERROR,"before_module_names":sorted(DIAG_BEFORE),"after_module_names":sorted(DIAG_AFTER),"added":DIAG_ADDED,"removed":sorted(DIAG_BEFORE-DIAG_AFTER),"added_origins":DIAG_ORIGINS,"snapshot_complete":DIAG_OUT.get("complete"),"snapshot_stage":DIAG_OUT.get("stage"),"snapshot_files":len(DIAG_OUT.get("files",{})),"adapter_calls":0,"oracle_calls":0,"flow_calls":0,"model_calls":0,"output_writes":0,"input_sources_full_pinned":10,"io":IO,"seconds":time.monotonic()-DIAG_STARTED},sort_keys=True,separators=(",",":")),flush=True)
