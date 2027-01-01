"""One fixed ROG source stage for a future Root-owned Colab task. No cloud/SDK call."""
from __future__ import annotations
import hashlib,json,os,resource,signal,sys,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-diagnosis-repair-colab-science-bd719729-v1")
def stop(signum,frame):raise TimeoutError("metadata stage bound")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
def need(v,m):
 if not v:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 f=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(f,"wb",closefd=False) as z:z.write(b);z.flush();os.fsync(z.fileno())
 finally:os.close(f)
 f=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(f)
 finally:os.close(f)
 need(p.read_bytes()==b,"metadata original-byte readback")
def guard(event,args):
 if event=="import" and args and str(args[0]).split(".")[0] in ("torch","numpy","scipy","torchvision"):
  raise PermissionError("no numerical imports")
 if event in ("subprocess.Popen","os.system","os.fork","os.posix_spawn","socket.connect"):
  raise PermissionError("no external work during metadata stage")
def main():
 raw=sys.stdin.buffer.read(524289);need(len(raw)<=524288,"stdin cap")
 payload=json.loads(raw)
 need(payload["schema"]=="hepta.diagnosis-repair.colab-source-stage.v1","stage schema")
 files=payload["files"];need(type(files) is list and len(files)<=32,"bounded files")
 seen=set();total=0
 for f in files:
  p=Path(f["path"]);need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==f["path"]
                        and f["path"] not in seen,"unique member")
  seen.add(f["path"]);b=f["content"].encode()
  need(len(b)==f["bytes"] and sha(b)==f["sha256"],"member identity");total+=len(b)
 need(total<=524288 and "SOURCE_FREEZE.json" in seen,"stage total and closure")
 ROOT.mkdir(mode=0o700,exist_ok=False)
 write(ROOT/"STAGE_INTENT.json",(json.dumps({"schema":"hepta.diagnosis-repair.colab-stage-intent.v1",
  "pid":os.getpid(),"files":len(files),"bytes":total,"automatic_retry":False,"scientific_calls":0},sort_keys=True)+"\n").encode())
 sys.addaudithook(guard);compiled=0
 for f in files:
  b=f["content"].encode();write(ROOT/f["path"],b)
  if f["path"].endswith(".py"):
   compile(b,str(ROOT/f["path"]),"exec",dont_inherit=True,optimize=0);compiled+=1
 sf=json.loads((ROOT/"SOURCE_FREEZE.json").read_bytes());by={f["path"]:f for f in files}
 for d in sf["files"]:
  need(d["path"] in by and by[d["path"]]["bytes"]==d["bytes"]
       and by[d["path"]]["sha256"]==d["sha256"],"fixed-source closure")
 result={"schema":"hepta.diagnosis-repair.colab-stage-result.v1","status":"completed_source_only",
  "root":str(ROOT),"files":len(files),"bytes":total,"Python_compile_only":compiled,
  "source_freeze_sha256":sha((ROOT/"SOURCE_FREEZE.json").read_bytes()),
  "scientific_execution_admitted":False,"cloud_allocations":0,"network_calls":0,"model_calls":0,
  "numerical_package_imports":0,"automatic_retry":False,
  "elapsed_before_result_fsync_s":time.monotonic()-START}
 write(ROOT/"STAGE_RESULT.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
 need(time.monotonic()-START<30,"stage final fsync bound")
 print(json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
