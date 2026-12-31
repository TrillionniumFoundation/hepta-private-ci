import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(20)
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
import ast,hashlib,json,uuid,platform
from pathlib import Path
source=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_refined_r9_source_v1")
root=source/"runner"/"dispatch_v1"
base=source.parent
future=base/"hcsn-ctmc-signed-refined-r9-20261231-v1"
body=sys.stdin.buffer.read(1048577)
if len(body)>1048576:raise ValueError("Preparation input cap")
payload=json.loads(body)
if source.resolve()!=source or not source.is_dir():raise ValueError("Canonical existing source")
if root.exists() or future.exists():raise ValueError("Existing dispatch/science identity: recover only")
root.mkdir()
receipt={"schema":"hepta.hcsn.r9.dispatch-preparation.v1","execution_id":str(uuid.uuid4()),"status":"started","accepted":False,"science_launches":0,"scientific_imports":0,"new_transform_jets":0,"operations":[],"files":[],"input_bytes":len(body),"input_sha256":hashlib.sha256(body).hexdigest(),"python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),"as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),"source_directory":str(source),"future_owned_output":str(future)}
def save():
 p=root/"PREPARATION_RECEIPT.json";tmp=root/"PREPARATION_RECEIPT.tmp"
 with tmp.open("wb") as f:
  f.write((json.dumps(receipt,indent=2)+"\n").encode());f.flush();os.fsync(f.fileno())
 os.replace(tmp,p)
def digest(path,cap=16777216):
 before=path.stat()
 if not path.is_file() or path.is_symlink() or before.st_size>cap:raise ValueError("Bounded regular file")
 h=hashlib.sha256();total=0
 with path.open("rb") as f:
  while True:
   chunk=f.read(65536)
   if not chunk:break
   total+=len(chunk);h.update(chunk)
   if total>cap:raise ValueError("Growing file")
 after=path.stat()
 if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):raise ValueError("Changed file")
 return {"bytes":total,"sha256":h.hexdigest()}
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 got=digest(path)
 if path.read_bytes()!=raw:raise ValueError("Written bytes mismatch")
 return got
def operation(name,fn):
 row={"name":name,"status":"started"};receipt["operations"].append(row);save()
 try:ans=fn()
 except BaseException as exc:
  row.update(status="failed",error=repr(exc));save();raise
 row.update(status="completed");save();return ans
save()
try:
 write(root/"PREPARATION_INPUTS.json",body)
 write(root/"PREPARE_DISPATCH.py",payload["preparer"].encode())
 matches=[]
 for line in Path("/proc/self/mountinfo").read_text().splitlines():
  left,right=line.split(" - ",1);raw=left.split()[4]
  for code,value in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):raw=raw.replace(code,value)
  mount=Path(raw)
  if base==mount or mount in base.parents:matches.append((len(mount.parts),str(mount),right.split()[0]))
 depth=max(r[0] for r in matches);best={r[1:] for r in matches if r[0]==depth}
 if len(best)!=1:raise ValueError("Ambiguous mount")
 mount,kind=next(iter(best))
 if kind not in {"ext4","ext3","xfs","btrfs","overlay","fuseblk","zfs","fuse.sshfs"}:raise ValueError("RAM/unknown mount")
 receipt["mount"]={"path":mount,"type":kind}
 st=os.statvfs(base);receipt["free_bytes_before"]=st.f_bavail*st.f_frsize
 if receipt["free_bytes_before"]<268435456:raise ValueError("Fixed 256MiB capacity gate")
 sci_raw=(source/"SOURCE_MANIFEST.json").read_bytes()
 if hashlib.sha256(sci_raw).hexdigest()!="e4fd6841c2438b2f9dffee08eab9280f0e38e768573dceafc2cb17c44032ac92":raise ValueError("Frozen science manifest")
 sci=json.loads(sci_raw);source_rows={}
 for item in sci["files"]:
  got=operation("science source "+item["path"],lambda p=source/item["path"]:digest(p))
  if got!={k:item[k] for k in ("bytes","sha256")}:raise ValueError("Frozen science bytes")
  source_rows[item["path"]]=got
 runner=source/"runner"/"run_isolated.py"
 runner_id=operation("frozen runner",lambda:digest(runner))
 if runner_id!={"bytes":27777,"sha256":"427a786ce27debaebecd287325c5df0c34208535f95a8b85117b4de0606eb2a6"}:raise ValueError("Frozen runner bytes")
 mpath=source/"runner"/"RUNNER_MANIFEST.json"
 if digest(mpath)["sha256"]!="bca1b96a85458a9d9b768a1cee7c1bcd6d4a624865034870ed834ecf944f7d9c":raise ValueError("Frozen runner manifest")
 manifest=json.loads(mpath.read_text())
 receipt["source_files"]=source_rows;receipt["runner"]=runner_id
 inputs=[(Path(payload["primary_path"]),manifest["input"]),(Path(payload["prior_path"]),manifest["prior_signed_input"])]
 receipt["inputs"]=[]
 for path,pin in inputs:
  if path.resolve()!=path or base not in path.parents:raise ValueError("Canonical persistent input")
  got=operation("full input hash "+str(path),lambda p=path:digest(p))
  if got!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Frozen full input")
  receipt["inputs"].append({"path":str(path),"execution_id":pin["execution_id"],**got})
 cli=Path("/home/qian-qi/.local/bin/hepta-compute").read_text()
 release=payload["formal"]["release"]
 if release+"/bootstrap_fixed.py compute" not in cli.splitlines()[-1]:raise ValueError("Current CLI contract selection changed")
 receipt["formal_contract"]={}
 for name,pin in payload["formal"]["current_modules"].items():
  got=operation("formal provider module "+name,lambda p=Path(pin["path"]):digest(p))
  if got!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Formal contract changed")
  receipt["formal_contract"][name]=got
 files=payload["files"]
 if files["LAUNCH_WRAPPER.py"]!=payload["request"]["args"][2]:raise ValueError("Inline H launcher differs from file")
 ast.parse(files["LAUNCH_WRAPPER.py"],filename="LAUNCH_WRAPPER.py")
 receipt["launcher_ast_only"]=True
 for name,text in files.items():
  got=operation("write "+name,lambda n=name,t=text:write(root/n,t.encode()))
  receipt["files"].append({"path":name,**got})
 for path,pin in inputs:
  if operation("postflight full input "+str(path),lambda p=path:digest(p))!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Input postflight")
 for name,pin in source_rows.items():
  if digest(source/name)!=pin:raise ValueError("Source postflight")
 if digest(runner)!=runner_id or (source/"SOURCE_MANIFEST.json").read_bytes()!=sci_raw:raise ValueError("Manifest/runner postflight")
 if future.exists():raise ValueError("Scientific identity created during preparation")
 receipt["future_output_not_created"]=True
 receipt["scientific_imports"]=int(any(n in sys.modules for n in ("arithmetic","model","legacy_signed","refined_qualify")))
 if receipt["scientific_imports"]:raise ValueError("Preparation imported scientific code")
 receipt.update(status="completed",accepted=True)
except BaseException as exc:
 receipt.update(status="failed",accepted=False,error=repr(exc))
finally:
 receipt["seconds_before_final_write"]=time.monotonic()-START
 receipt["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 save();print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(0 if receipt["accepted"] else 2)
