import os,resource,time,signal
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(20)
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
import ast,difflib,hashlib,json,sys,uuid,platform
from pathlib import Path
source=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_refined_r9_source_v1")
root=source/"runner"
body=sys.stdin.buffer.read(1048577)
if len(body)>1048576:raise ValueError("Bounded source-only input")
payload=json.loads(body)
if not source.is_dir() or source.resolve()!=source:raise ValueError("Existing owned source path")
if root.exists():raise ValueError("Runner preparation exists; recover original operation")
if os.statvfs(source).f_bavail*os.statvfs(source).f_frsize<67108864:raise ValueError("Preparation capacity")
root.mkdir()
prepdir=root/"preparation";prepdir.mkdir()
receipt={"schema":"hepta.hcsn.r9.runner-preparation.v1","execution_id":str(uuid.uuid4()),"status":"started","accepted":False,"new_scientific_calls":0,"scientific_modules_imported":False,"files":[],"ast":[],"affinity":sorted(os.sched_getaffinity(0)),"python":platform.python_version(),"limits":{"as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))},"input_bytes":len(body),"input_sha256":hashlib.sha256(body).hexdigest(),"output_directory":str(root)}
def write(path,raw):
 with path.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise ValueError("Exact preparation readback")
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def save():
 p=prepdir/"PREPARATION_RECEIPT.json"
 raw=(json.dumps(receipt,indent=2)+"\n").encode()
 tmp=p.with_suffix(".tmp")
 with tmp.open("wb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 os.replace(tmp,p)
save()
try:
 write(prepdir/"PREPARATION_INPUTS.json",body)
 write(prepdir/"PREPARE_WRAPPER.py",payload["preparer"].encode())
 science_raw=(source/"SOURCE_MANIFEST.json").read_bytes()
 if hashlib.sha256(science_raw).hexdigest()!=payload["manifest"]["scientific_manifest_sha256"]:raise ValueError("Science manifest identity")
 sci=json.loads(science_raw)
 before=[]
 for pin in sci["files"]:
  raw=(source/pin["path"]).read_bytes()
  row={"path":pin["path"],"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
  if row!=pin:raise ValueError("Frozen source changed")
  before.append(row)
 receipt["scientific_sources_before"]=before;save()
 old=payload["base_source"];new=payload["runner_source"]
 if hashlib.sha256(old.encode()).hexdigest()!="dce750628364c1f627bc677ec2e1e77a892fc284b578760e5b8a9129444bffe0":raise ValueError("Audited original wrapper identity")
 rebuilt=old
 for index,edit in enumerate(payload["edits"]):
  if rebuilt.count(edit["old"])!=1:raise ValueError("Unique replacement "+str(index))
  rebuilt=rebuilt.replace(edit["old"],edit["new"])
 if rebuilt!=new:raise ValueError("Declared replacements do not reconstruct full runner")
 receipt["declared_replacements"]=len(payload["edits"])
 receipt["original_wrapper_sha256"]=hashlib.sha256(old.encode()).hexdigest()
 for name,text in (("run_isolated.py",new),("PROTOCOL_ZH.md",payload["protocol"])):
  row={"path":name,"status":"started"};receipt["files"].append(row);save()
  identity=write(root/name,text.encode());row.update(identity,status="written")
  if name.endswith(".py"):
   ast.parse(text,filename=name);receipt["ast"].append({"path":name,"status":"parsed"})
  row["status"]="completed";save()
 write(prepdir/"ORIGINAL_R8_RUNNER.py",old.encode())
 edit_raw=(json.dumps(payload["edits"],indent=2,ensure_ascii=False)+"\n").encode()
 write(prepdir/"DECLARED_REPLACEMENTS.json",edit_raw)
 diff="".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="R8-769660/run_isolated.py",tofile="R9/run_isolated.py"))
 diff_id=write(root/"SOURCE_REVISION.diff",diff.encode())
 receipt["diff"]={"path":"SOURCE_REVISION.diff",**diff_id}
 manifest=payload["manifest"]
 manifest["wrapper"]={"bytes":len(new.encode()),"sha256":hashlib.sha256(new.encode()).hexdigest()}
 manifest_raw=(json.dumps(manifest,indent=2)+"\n").encode()
 manifest_id=write(root/"RUNNER_MANIFEST.json",manifest_raw)
 receipt["manifest"]={"path":"RUNNER_MANIFEST.json",**manifest_id}
 after=[]
 for pin in sci["files"]:
  raw=(source/pin["path"]).read_bytes()
  after.append({"path":pin["path"],"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
 if before!=after or (source/"SOURCE_MANIFEST.json").read_bytes()!=science_raw:raise ValueError("Frozen source postflight")
 receipt["scientific_sources_unchanged"]=True
 receipt["scientific_modules_imported"]=any(k in sys.modules for k in ("arithmetic","model","legacy_signed","refined_qualify"))
 if receipt["scientific_modules_imported"]:raise ValueError("Preparation imported science")
 receipt.update(status="completed",accepted=True)
except BaseException as exc:
 receipt.update(status="failed",accepted=False,error=repr(exc))
finally:
 receipt["seconds"]=time.monotonic()-START
 receipt["maximum_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 save()
 print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(0 if receipt["accepted"] else 2)
