import os, sys, resource, time
START=time.monotonic()
if 0 not in os.sched_getaffinity(0): raise RuntimeError("CPU0 unavailable")
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
import ast, hashlib, json, platform, shutil, traceback
from pathlib import Path
from datetime import datetime, timezone
inp=json.load(sys.stdin)
base=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b")
target=base/"ctmc_signed_r8_source_v1"
logical=base/"hcsn-ctmc-signed-time-r8-20261231-v1"
rawpath=base/"ctmc_uniform_r7r2_replica_v3/archive_v3/unpacked/science/RESULTS.json"
result={"schema":"hepta.hcsn.r8-source-transport-preparation.v1","status":"started",
 "utc":datetime.now(timezone.utc).isoformat(),"provider":"rog","science_launches":0,
 "scientific_imports":0,"new_transform_jets":0,"preparation_only":True,
 "source_directory":str(target),"future_owned_output":str(logical),"input_path":str(rawpath),
 "operations":[],"python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),
 "as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
 "fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))}
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def hashfile(path):
 if not path.is_file() or path.is_symlink():raise ValueError("regular file required")
 before=path.stat();h=hashlib.sha256()
 with path.open("rb") as f:
  while True:
   b=f.read(65536)
   if not b:break
   h.update(b)
 after=path.stat()
 if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("file changed")
 return {"bytes":after.st_size,"sha256":h.hexdigest()}
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise ValueError("saved source byte mismatch")
def event(name):
 r={"name":name,"status":"started"};result["operations"].append(r);return r
def check(ok,msg):
 if not ok:raise ValueError(msg)
owned=False
try:
 check(base.resolve(strict=True)==base,"canonical persistent base")
 mounts=[]
 for line in Path("/proc/self/mountinfo").read_text().splitlines():
  left,right=line.split(" - ",1);m=left.split()[4]
  for a,b in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):m=m.replace(a,b)
  p=Path(m)
  if base==p or p in base.parents:mounts.append((len(p.parts),m,right.split()[0]))
 check(bool(mounts),"observable mount")
 depth=max(x[0] for x in mounts);best={(m,t) for d,m,t in mounts if d==depth}
 check(len(best)==1,"unambiguous mount");m,t=next(iter(best))
 check(t in ("ext4","ext3","xfs","btrfs","zfs"),"nonRAM persistent transport mount")
 result["mount"]={"path":m,"type":t};result["free_bytes_before"]=shutil.disk_usage(base).free
 check(result["free_bytes_before"]>=268435456,"256MiB free capacity")
 check(not target.exists() and not logical.exists(),"exclusive source and future output")
 check(rawpath.resolve(strict=True)==rawpath and base in rawpath.parents,"canonical input")
 pin={"bytes":7788518,"sha256":"4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"}
 e=event("preflight full input");actual=hashfile(rawpath);check(actual==pin,"original raw pin")
 doc=json.loads(rawpath.read_bytes());check(doc["execution_id"]=="e1e31f18-0265-4134-aec4-204203ba2d3a","input UUID")
 check(doc["status"]=="bound_method_rejected" and doc["acceptance"] is False and len(doc["rows"])==6,"input original status")
 check(all(n["status"]=="completed" for r in doc["rows"] for n in r["nodes"]),"complete node statuses")
 result["input"]={**actual,"execution_id":doc["execution_id"],"nodes":sum(len(r["nodes"]) for r in doc["rows"])}
 del doc;e["status"]="completed"
 contract=inp["formal_contract"]
 sdk=Path("/home/qian-qi/.hepta-kaggle-adoption-releases")/contract["release"]
 result["installed_provider_contract"]={}
 for name,p in contract["inspected_modules"].items():
  e=event("provider contract identity "+name);seen=hashfile(sdk/name)
  check(seen==p,"installed provider module changed "+name)
  result["installed_provider_contract"][name]=seen;e["status"]="completed"
 texts=inp["files"]
 check(set(texts)=={"signed_qualify.py","arithmetic.py","THEORY_ZH.md","PROTOCOL_ZH.md","SOURCE_MANIFEST.json",
   "runner/run_isolated.py","runner/RUNNER_MANIFEST.json","runner/PROTOCOL_ZH.md"},"exact eight prepared files")
 sm=json.loads(texts["SOURCE_MANIFEST.json"]["content"]);rm=json.loads(texts["runner/RUNNER_MANIFEST.json"]["content"])
 check(identity(texts["SOURCE_MANIFEST.json"]["content"].encode())["sha256"]==rm["scientific_manifest_sha256"],"frozen science manifest")
 check(rm["input"]["bytes"]==pin["bytes"] and rm["input"]["sha256"]==pin["sha256"] and rm["input"]["execution_id"]==result["input"]["execution_id"],"runner input identity")
 target.mkdir(mode=0o700);owned=True
 write(target/"transport/PREPARE_SOURCE.py",inp["preparer_source"].encode())
 write(target/"transport/FORMAL_INPUT_CONTRACT_REVIEW.json",inp["formal_contract_raw"].encode())
 result["files"]={}
 sourcepins={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]} for x in sm["files"]}
 for name,data in texts.items():
  e=event("restore "+name);raw=data["content"].encode();obs=identity(raw)
  check(obs["git_blob"]==data["git_blob"],"Git byte identity "+name)
  if name in sourcepins:check({k:obs[k] for k in ("bytes","sha256")}==sourcepins[name],"frozen science "+name)
  if name=="runner/run_isolated.py":check({k:obs[k] for k in ("bytes","sha256")}==rm["wrapper"],"runner frozen bytes")
  write(target/name,raw)
  if name.endswith(".py"):ast.parse(data["content"],filename=name)
  result["files"][name]={**obs,"source_commit":data["source_commit"],"ast_only":name.endswith(".py")}
  e.update(status="completed",**obs)
 e=event("postflight input and source")
 check(hashfile(rawpath)==pin,"input postflight")
 check(all(hashfile(target/n)=={k:v[k] for k in ("bytes","sha256")} for n,v in result["files"].items()),"source postflight")
 e["status"]="completed"
 result["wrapper_argv"]=["/usr/bin/python3",str(target/"runner/run_isolated.py"),
  "--provider","rog","--input",str(rawpath),"--runner-manifest-sha256",result["files"]["runner/RUNNER_MANIFEST.json"]["sha256"],
  "--runner-commit","769660241db8c4fc19fcfb671104bb91f375f299"]
 result["future_output_not_created"]=not logical.exists()
 check(result["future_output_not_created"],"science output exists")
 result["status"]="completed"
except BaseException as exc:
 result["status"]="failed";result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 if result["operations"] and result["operations"][-1]["status"]=="started":result["operations"][-1].update(status="failed",error=str(exc))
finally:
 result["seconds_before_final_write"]=time.monotonic()-START
 result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 if owned:write(target/"transport/PREPARATION_RECEIPT.json",(json.dumps(result,indent=2)+"\n").encode())
 print(json.dumps(result))
 sys.exit(0 if result["status"]=="completed" else 2)
