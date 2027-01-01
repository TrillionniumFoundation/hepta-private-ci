import os,signal,time
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM});signal.setitimer(signal.ITIMER_REAL,25)
import resource
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728));resource.setrlimit(resource.RLIMIT_CPU,(20,21));os.sched_setaffinity(0,{2});os.umask(0o077)
import hashlib,json,stat,sys,traceback,uuid
from pathlib import Path
EXPECTED="13144b92f8ab58cd36095308b4330bd4322ba614f80737bc35f29595fc44fc2c"
OUT=Path("/home/qian-qi/.local/state/hcsn-r14-runtime-package-20261231-v2/current_delegate_readonly_v1")
r={"schema":"hepta.hcsn.r14.current-delegation-readback.v1","execution_id":str(uuid.uuid4()),"accepted":False,"files":[],"interpreters":[],"provider_calls":0,"live_ledger_reads":0,"candidate_imports":0,"runtime_writes":0,"activation":False}
def sha(b):return hashlib.sha256(b).hexdigest()
def ver(s):return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,stat.S_IMODE(s.st_mode),s.st_uid,s.st_nlink]
def read(path,expected=None,cap=2097152):
 p=Path(path);fd=os.open("/",os.O_RDONLY|os.O_DIRECTORY)
 try:
  for part in p.parts[1:-1]:
   nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=nxt
   s=os.fstat(fd);assert s.st_uid in (0,os.geteuid()) and not s.st_mode&0o022
  leaf=os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
  try:
   a=os.fstat(leaf);assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid in (0,os.geteuid()) and not a.st_mode&0o022 and a.st_size<=cap
   with os.fdopen(leaf,"rb",closefd=False) as f:b=f.read(cap+1)
   assert len(b)==a.st_size and ver(a)==ver(os.fstat(leaf)) and ver(a)==ver(os.stat(p.name,dir_fd=fd,follow_symlinks=False))
   row={"path":str(p),"bytes":len(b),"sha256":sha(b),"version":ver(a)}
   if expected is not None:assert row["sha256"]==expected
   return row
  finally:os.close(leaf)
 finally:os.close(fd)
code=2
try:
 body=sys.stdin.buffer.read(1048577);assert len(body)<=1048576 and sha(body)==EXPECTED
 m=json.loads(body);assert m["schema"]=="hepta.hcsn.r14.current-delegation-read-only.v1" and len(m["files"])==116
 os.mkdir(OUT,0o700);r["input_sha256"]=sha(body)
 for path,pin in m["files"].items():
  r["files"].append({"path":path,"kind":pin["kind"],"started":True,"completed":False})
  item=r["files"][-1];item["before"]=read(path,pin["sha256"])
  if "bytes" in pin:assert item["before"]["bytes"]==pin["bytes"]
  item["completed"]=True
 for item in r["files"]:
  item["after"]=read(item["path"],item["before"]["sha256"]);assert item["after"]==item["before"]
 for pin in m["interpreters"]:
  p=Path(pin["path"]);v=ver(p.lstat());target=p.resolve(strict=True)
  row=read(target,pin["expected_sha256"],67108864)
  assert v==ver(p.lstat()) and target==p.resolve(strict=True)
  r["interpreters"].append({"role":pin["role"],"requested_path":str(p),"requested_version":v,"target":row,"expected_sha256":pin["expected_sha256"],"newly_observed_only":pin["expected_sha256"] is None})
 r["accepted"]=len(r["files"])==116 and all(x["completed"] and x["before"]==x["after"] for x in r["files"]) and len(r["interpreters"])==3
 assert r["accepted"];code=0
except BaseException as e:r["failure"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
 r["elapsed_seconds"]=time.monotonic()-START;r["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 r["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU)}
 data=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
 if OUT.exists():
  fd=os.open(OUT/"READBACK.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
  try:
   with os.fdopen(fd,"wb",closefd=False) as f:f.write(data);f.flush();os.fsync(fd)
  finally:os.close(fd)
  d=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
 print(json.dumps({"accepted":r["accepted"],"execution_id":r["execution_id"],"bytes":len(data),"sha256":sha(data),"result":str(OUT/"READBACK.json"),"files":len(r["files"]),"interpreters":r["interpreters"],"elapsed_seconds":r["elapsed_seconds"],"failure":r.get("failure")},sort_keys=True))
raise SystemExit(code)
