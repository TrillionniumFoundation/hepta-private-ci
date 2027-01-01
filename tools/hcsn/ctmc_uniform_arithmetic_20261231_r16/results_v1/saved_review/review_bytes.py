import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,20)
os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(15,18))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
import hashlib,json,zipfile,traceback
from pathlib import Path
BASE=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b")
ROOT=BASE/"hcsn-ctmc-uniform-arithmetic-r16-20261231-v1"
MATERIAL=BASE/"r16_rog_material_v1"
DEST=BASE/"r16_saved_bytes_v1"
DEST.mkdir(mode=0o700,exist_ok=False)
R={"schema":"hepta.hcsn.r16.saved-byte-review.v1","status":"started","acceptance":False,
   "scope":"Hash and complete ZIP/member/original-byte comparison only; no scientific imports or numerical recomputation.",
   "parts":[],"members":[],"checks":{},"failures":[],"new_scientific_executions":0}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write():
 raw=(json.dumps(R,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 p=DEST/"REVIEW.json"
 with p.open("wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def need(v,m):
 if not v:raise RuntimeError(m)
write()
try:
 wrraw=(MATERIAL/"R16_RECEIPT.json").read_bytes()
 need(sha(wrraw)=="1d4da5b487c2721a7f4ae87629baf937021d7d682c277557f4232f9161b4a447","fixed receipt")
 w=json.loads(wrraw)
 expected={v["name"]:v for v in w["archive"]["members"]}
 need(len(expected)==40,"forty original members")
 seen=set()
 for part in w["archive"]["parts"]:
  row={"name":part["name"],"status":"started"};R["parts"].append(row);write()
  path=MATERIAL/part["name"];raw=path.read_bytes()
  need(len(raw)==part["bytes"] and sha(raw)==part["sha256"],"whole ZIP identity")
  with zipfile.ZipFile(path) as z:
   for info in z.infolist():
    name=info.filename;need(name in expected and name not in seen,"member set")
    need(info.compress_type==zipfile.ZIP_STORED and not (info.flag_bits&1),"stored unencrypted")
    e=expected[name];data=z.read(name)
    need(len(data)==e["bytes"] and sha(data)==e["sha256"],"member hash")
    original=ROOT/name
    need(original.is_file() and not original.is_symlink() and original.read_bytes()==data,"original bytes")
    R["members"].append({"name":name,"bytes":len(data),"sha256":sha(data),"original_equal":True})
    seen.add(name)
  row.update(status="completed",bytes=len(raw),sha256=sha(raw));write()
 R["checks"]["complete_12_parts"]=len(R["parts"])==12
 R["checks"]["complete_40_original_members"]=seen==set(expected)
 boot=json.loads((MATERIAL/"R16_BOOTSTRAP_RECEIPT.json").read_bytes())
 result_raw=(ROOT/"science/RESULTS.json").read_bytes();s=json.loads(result_raw)
 R["checks"]["science_identity"]=sha(result_raw)=="12d0ecfc946c0592cbd70f452f2f2c5df5dabdf80edfb88d083c63187f3ba1e1" and s["execution_id"]=="47900efb-d130-4634-a9c5-fe37eaa469b5"
 R["checks"]["same_pid"]=boot["pid"]==w["runtime"]["pid"]==s["process_pid"]
 R["checks"]["accepted_fixed_original_records"]=s["acceptance"] is True and w["acceptance"] is True and all(s["checks"].values()) and all(w["gates"].values())
 R["checks"]["no_scientific_modules_loaded"]=not any(k=="tools" or k.startswith("tools.hcsn") or k=="numpy" for k in sys.modules)
 inputs=[MATERIAL/"inputs/R10_RESULTS.json",ROOT/"inputs/R10_RESULTS.json"]
 R["checks"]["complete_original_input_before_after"]=all(p.stat().st_size==3738658 and sha(p.read_bytes())=="961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221" for p in inputs)
 R["bootstrap_auxiliary"]=[]
 for name in ("BOOTSTRAP_STARTED.json","BOOTSTRAP_READY.json"):
  raw=(BASE/"hcsn-ctmc-uniform-arithmetic-r16-20261231-v1-bootstrap"/name).read_bytes()
  R["bootstrap_auxiliary"].append({"name":name,"bytes":len(raw),"sha256":sha(raw),"separate_from_12_zip_parts":True})
 R.update(status="completed",acceptance=all(R["checks"].values()))
except BaseException as e:
 R.update(status="failed",acceptance=False)
 R["failures"].append({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
R["elapsed_seconds"]=time.monotonic()-START
R["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"AS":list(resource.getrlimit(resource.RLIMIT_AS)),"CPU":list(resource.getrlimit(resource.RLIMIT_CPU))}
write()
print(json.dumps(R,sort_keys=True,allow_nan=False),flush=True)
sys.exit(0 if R["acceptance"] else 2)
