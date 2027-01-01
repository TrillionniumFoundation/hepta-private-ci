import os,signal,time
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,15)
import resource
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
os.sched_setaffinity(0,{2});os.umask(0o077)
import hashlib,json,stat,sys,traceback,uuid
from pathlib import Path
ROOT=Path("/home/qian-qi/.local/state/hcsn-r14-runtime-package-20261231-v4")
EXPECTED="2c0b3351c5659975398259405bee3111ed380ca37e89f3ea7d2830dc5964ff08"
result={"schema":"hepta.hcsn.r14.private-runtime-materialization.v4","execution_id":str(uuid.uuid4()),"accepted":False,"writes":[],"provider_calls":0,"live_ledger_reads":0,"live_ledger_writes":0,"candidate_imports":0,"activation":False}
created=False
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError("DUPLICATE_JSON_KEY")
  d[k]=v
 return d
def write_once(path,body,mode):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(body);f.flush();os.fsync(fd)
  os.fchmod(fd,mode);os.fsync(fd)
 finally:os.close(fd)
def checkpoint():
 if not created:return
 b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
 p=ROOT/"MATERIALIZATION_PROGRESS.next"
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(fd)
 finally:os.close(fd)
 os.replace(p,ROOT/"MATERIALIZATION_PROGRESS.json")
 d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
exit_code=2
try:
 raw=sys.stdin.buffer.read(1048577)
 assert len(raw)<=1048576 and sha(raw)==EXPECTED
 obj=json.loads(raw,object_pairs_hook=unique)
 assert obj["schema"]=="hepta.hcsn.r14.private-runtime-material.v4" and obj["root"]==str(ROOT)
 assert len(obj["files"])==17 and not os.path.lexists(ROOT)
 for p in [Path("/"),*reversed(ROOT.parents)]:
  s=p.lstat();assert stat.S_ISDIR(s.st_mode) and s.st_uid in (0,os.geteuid()) and not s.st_mode&0o022
 fs=os.statvfs(ROOT.parent);result["available_bytes_before"]=fs.f_bavail*fs.f_frsize
 assert result["available_bytes_before"]>=8388608
 material={}
 for name,row in obj["files"].items():
  p=Path(name);assert not p.is_absolute() and ".." not in p.parts and p.parts
  body=row["content"].encode();assert sha(body)==row["sha256"] and len(body)==row["bytes"]
  material[name]=body
 os.mkdir(ROOT,0o700);created=True
 result["input_sha256"]=sha(raw);result["input_bytes"]=len(raw);checkpoint()
 for name,body in material.items():
  path=ROOT/name
  for ancestor in reversed(path.relative_to(ROOT).parents):
   if str(ancestor)==".":continue
   d=ROOT/ancestor
   if not d.exists():os.mkdir(d,0o700)
  row={"path":str(path),"sha256":sha(body),"bytes":len(body),"write_attempted":True,"write_completed":False}
  result["writes"].append(row);checkpoint()
  write_once(path,body,0o400)
  fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
  try:
   s=os.fstat(fd)
   with os.fdopen(fd,"rb",closefd=False) as f:actual=f.read(len(body)+1)
   assert actual==body and s.st_uid==os.geteuid() and s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o400
   row["version"]=f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}"
  finally:os.close(fd)
  row["write_completed"]=True;checkpoint()
 result["accepted"]=len(result["writes"])==17 and all(r["write_completed"] for r in result["writes"])
 assert result["accepted"]
 exit_code=0
except BaseException as exc:
 result["accepted"]=False;result["failure"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
 result["elapsed_seconds"]=time.monotonic()-START
 result["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
 if created:
  checkpoint()
  body=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
  write_once(ROOT/"MATERIALIZATION_RECEIPT.json",body,0o400)
  d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
 print(json.dumps(result,sort_keys=True))
raise SystemExit(exit_code)
