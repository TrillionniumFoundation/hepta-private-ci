"""Create-only metadata staging; no saved row or scientific decode."""
import time
ENTRY=time.monotonic()
import resource,signal
for k,c in ((resource.RLIMIT_CPU,5),(resource.RLIMIT_AS,128<<20),(resource.RLIMIT_FSIZE,2<<20),(resource.RLIMIT_CORE,0)):
    resource.setrlimit(k,(c,c))
signal.alarm(10)
import hashlib,json,os,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-whole-interval-bd719729-20261231-v1")
os.umask(0o077)
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def durable(p,b):
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==b,"Readback")
raw=sys.stdin.buffer.read(1048577)
need(len(raw)<=1048576 and sha(raw)==sys.argv[1],"Exact source-only bundle")
bundle=json.loads(raw);need(not ROOT.exists(),"Unique stage identity")
ROOT.mkdir(mode=0o700)
for item in bundle["files"]:
    p=Path(item["path"]);need(not p.is_absolute() and ".." not in p.parts,"Safe path")
    b=item["raw"].encode("utf-8")
    need(len(b)==item["bytes"] and sha(b)==item["sha256"],"Source bytes")
    durable(ROOT/p,b)
fraw=(ROOT/"SOURCE_FREEZE.json").read_bytes();freeze=json.loads(fraw)
need(sha(fraw)==bundle["source_freeze_sha256"],"Same freeze")
verified=[]
for item in freeze["files"]:
    d=item["descriptor"];p=Path(d["path"])
    need(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink(),"Resolved bound path")
    b=p.read_bytes();need(len(b)==d["bytes"] and sha(b)==d["sha256"],"Frozen exact bytes")
    verified.append(d)
env=json.loads((ROOT/"ENVIRONMENT_BINDING.json").read_bytes())
need(sys.version==env["python_version"] and list(sys.version_info[:3])==env["python_version_info"],"Actual Python")
need(dict(zip(("sysname","nodename","release","version","machine"),os.uname()))==env["uname"] and sys.byteorder=="little","Actual host")
need(str(Path(sys.executable).resolve())==env["python_executable"]["path"],"Actual interpreter")
compiled=[]
for p in (ROOT/"certify_whole_interval_once.py",ROOT/"stage_metadata_once.py"):
    compile(p.read_text(encoding="utf-8"),str(p),"exec",dont_inherit=True);compiled.append(p.name)
need(not any(x in sys.modules for x in ("numpy","scipy","torch","ctypes","gzip","fractions","random","secrets")),"No scientific imports")
r=dict(schema="hepta.posterior-ray-whole-interval.materialization.v1",status="completed_metadata_only",
    source_freeze_sha256=sha(fraw),bound_file_count=len(verified),bound_files=verified,
    compiled_syntax_only=compiled,worker_imports=0,saved_row_decodes=0,scientific_calls=0,
    actual_python=sys.version,actual_uname=list(os.uname()),numpy_or_native_loaded=False,
    elapsed_before_receipt_fsync_seconds=time.monotonic()-ENTRY)
durable(ROOT/"MATERIALIZATION_RECEIPT.json",(json.dumps(r,indent=2,sort_keys=True)+"\n").encode())
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
need(time.monotonic()-ENTRY<10,"Complete metadata deadline")
print(json.dumps(r),flush=True)
