"""Create one exact owned hex-fix snapshot; never compile, test or deploy."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
RAW6_SHA = "eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"
REVISION_SHA = "f57f998250057165149fcca454aebdb9313563244d48f498ec0f67958244ba7d"
QUALIFIER_SHA = "a2ddeab4a8de9d3929395338f02fd0e6ec1de8a74bc9284a36919fcf354ac75a"
FIXED = {
 "HEXFIX_QUALIFICATION_INPUTS.json": "027297049314a13a32801d73729d8e92d2a2cc8928c658d96e774cbe5f8247c4",
 "launch_observer_hexfix.py": "d852728efbf6807602389fe33405266e5887e0d7813e96394d373904d6ad006f",
 "HEXFIX_REVISION.json": REVISION_SHA,
 "qualify_observer_hexfix.py": QUALIFIER_SHA,
 "hex_format_check.rs": "a8ed1fc97dcca7a3dd2499835a2ce867df9b1081b8f2049834f4016a559280d8",
 "hexfix_source/src/mcp/runtime/jobs_record_observe.rs": "14d65a16a62518d9a3645e17b2e363d2b62f98f4e2189666fb321ab8d2499ae7",
 "hexfix_source/src/mcp/runtime/jobs_record_observe_tests.rs": "92236e60995628b97d835e2aff568fbe2105fcecdf860f72f5e470a01c46b566",
}

def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def exact_files(root):
 if root.is_symlink() or not root.is_dir():raise ValueError("Real source directory required")
 files={}; pending=[root]
 while pending:
  path=pending.pop()
  with os.scandir(path) as entries:
   for entry in entries:
    p=Path(entry.path);st=entry.stat(follow_symlinks=False)
    if stat.S_ISDIR(st.st_mode):pending.append(p)
    elif stat.S_ISREG(st.st_mode) and st.st_nlink==1:files[p.relative_to(root).as_posix()]=st
    else:raise ValueError("Regular source without links required")
 return files

def read_regular(path):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  st=os.fstat(fd)
  if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError("Regular unaliased input required")
  with os.fdopen(fd,"rb",closefd=False) as handle:return handle.read()
 finally:os.close(fd)

def main(bundle):
 started=time.monotonic()
 signal.signal(signal.SIGALRM,signal.SIG_DFL)
 signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
 signal.setitimer(signal.ITIMER_REAL,60)
 resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
 resource.setrlimit(resource.RLIMIT_CPU,(60,65))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
 receipt=BASE/"HEXFIX_PREPARATION.json"
 if receipt.exists() or receipt.is_symlink():raise ValueError("Preparation identity already exists; read it, never rerun")
 result={"schema":"hepta.hcsn.observer.hexfix-preparation.v1","accepted":False,"copied_files":0,
  "compiler_calls":0,"test_calls":0,"original_hia_replays":0,"deployments":0,"failures":[],
  "source_before":{},"source_after":{},"artifact_inputs":{},"resources":{}}
 def save():
  tmp=receipt.with_suffix(".partial")
  with tmp.open("x") as out:
   json.dump(result,out,sort_keys=True,indent=2);out.write("\n");out.flush();os.fsync(out.fileno())
  os.replace(tmp,receipt)
 save()
 try:
  if sorted(os.sched_getaffinity(0))!=[1]:raise ValueError("CPU 1 singleton required")
  unified=[r.split(":",2)[2] for r in Path("/proc/self/cgroup").read_text().splitlines() if r.startswith("0::")]
  if len(unified)!=1:raise ValueError("Owned cgroup v2 required")
  group=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
  mem=(group/"memory.max").read_text().strip();cpu=(group/"cpu.max").read_text().split()
  free=os.statvfs(BASE).f_bavail*os.statvfs(BASE).f_frsize
  result["resources"]={"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),
   "affinity":sorted(os.sched_getaffinity(0)),"memory_max":mem,"cpu_max":cpu,"disk_free_before":free}
  if mem!="536870912" or len(cpu)!=2 or cpu[0]=="max" or int(cpu[0])!=int(cpu[1]) or free<6442450944:
   raise ValueError("512 MiB/one CPU/6 GiB disk preflight")
  files=bundle["files"];manifest=json.loads(files["HEXFIX_QUALIFICATION_INPUTS.json"])
  fixed=FIXED
  if set(files)!=set(fixed):raise ValueError("Exact preparation input membership")
  for name,text in files.items():
   raw=text.encode()
   if identity(raw)["sha256"]!=fixed[name]:raise ValueError("Preparation input hash: "+name)
   result["artifact_inputs"][name]=identity(raw)
  revision=json.loads(files["HEXFIX_REVISION.json"])
  if manifest["compatibility_revision"]["sha256"]!=REVISION_SHA or manifest["qualifier"]["sha256"]!=QUALIFIER_SHA:
   raise ValueError("Manifest revision binding")
  original=read_regular(BASE/"RAW6_PREPARATION.json")
  if hashlib.sha256(original).hexdigest()!=RAW6_SHA:raise ValueError("Original RAW6 receipt hash")
  result["raw6_receipt_sha256"]=RAW6_SHA
  expected=manifest["sources"]
  if len(expected)!=922 or sum(r["bytes"] for r in expected.values())!=25776015:
   raise ValueError("Exact 922-member manifest")
  old=BASE/"raw6_snapshot";new=BASE/"raw7_hexfix_snapshot"
  actual=exact_files(old)
  if set(actual)!=set(expected):raise ValueError("Original source membership")
  for path,row in expected.items():
   raw=read_regular(old/path);got=identity(raw)
   wanted=revision["changes"].get(path,{}).get("before",{k:row[k] for k in ("bytes","sha256","git_blob")})
   if got!=wanted:raise ValueError("Original source differs: "+path)
   if bool(actual[path].st_mode&0o111)!=bool(int(row["mode"],8)&0o111):raise ValueError("Original executable bit differs")
   result["source_before"][path]=got
  new.mkdir(exist_ok=False)
  for path,row in expected.items():
   if path in revision["changes"]:raw=files["hexfix_source/"+path].encode()
   else:raw=read_regular(old/path)
   if identity(raw)!={k:row[k] for k in ("bytes","sha256","git_blob")}:raise ValueError("Source changed during preparation")
   target=new/path;target.parent.mkdir(parents=True,exist_ok=True)
   with target.open("xb") as handle:handle.write(raw)
   target.chmod(0o755 if int(row["mode"],8)&0o111 else 0o644)
   result["copied_files"]+=1
  if set(exact_files(new))!=set(expected):raise ValueError("New exact source set")
  for path,row in expected.items():
   got=identity(read_regular(new/path))
   if got!={k:row[k] for k in ("bytes","sha256","git_blob")}:raise ValueError("New source readback")
   result["source_after"][path]=got
  for name,text in files.items():
   target=BASE/name;target.parent.mkdir(parents=True,exist_ok=True)
   if target.exists() or target.is_symlink():raise ValueError("Input destination already exists: "+name)
   with target.open("xb") as handle:handle.write(text.encode());handle.flush();os.fsync(handle.fileno())
   if identity(read_regular(target))!=result["artifact_inputs"][name]:raise ValueError("Input readback differs")
  if read_regular(BASE/"RAW6_PREPARATION.json")!=original:raise ValueError("Original receipt changed")
  if set(exact_files(old))!=set(expected):raise ValueError("Old source postflight membership")
  for path,wanted in result["source_before"].items():
   if identity(read_regular(old/path))!=wanted:raise ValueError("Old source changed")
  result["source_before_aggregate_sha256"]=hashlib.sha256(json.dumps(result["source_before"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
  result["source_after_aggregate_sha256"]=hashlib.sha256(json.dumps(result["source_after"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
  result["accepted"]=True
 except BaseException as error:
  result["failures"].append({"type":type(error).__name__,"message":str(error)})
 finally:
  result["elapsed_seconds"]=time.monotonic()-started
  result["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
  if result["elapsed_seconds"]>=60:result["accepted"]=False
  save()
  signal.setitimer(signal.ITIMER_REAL,0)
  summary={k:v for k,v in result.items() if k not in ("source_before","source_after")}
  summary["receipt"]=identity(receipt.read_bytes())
  print(json.dumps(summary,sort_keys=True),flush=True)
 return 0 if result["accepted"] else 1

if __name__=="__main__":
 raise SystemExit(main(json.load(sys.stdin)))
