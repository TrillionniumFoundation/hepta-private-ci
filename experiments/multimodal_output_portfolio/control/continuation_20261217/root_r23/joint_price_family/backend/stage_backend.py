"""Create one fixed private backend observation package; no cloud or model call."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
start=time.monotonic()
raw=sys.stdin.buffer.read(65537)
if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=sys.argv[1]:raise ValueError("whole bounded staging input")
cfg=json.loads(raw)
root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-backend-profile-v1")
if cfg["schema"]!="hepta.j1.backend-stage.v1" or cfg["root"]!=str(root) or cfg["task"]!="ndu-j1-colab-backend-profile-v1":raise ValueError("fixed scope")
if not root.parent.is_dir() or root.parent.resolve()!=root.parent or root.exists() or root.is_symlink():raise ValueError("fresh private package")
def read(path,size,digest):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_size!=size:raise ValueError("ordinary whole file")
  with os.fdopen(fd,"rb",closefd=False) as f:body=f.read(size+1)
  b=os.fstat(fd);identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  if len(body)!=size or hashlib.sha256(body).hexdigest()!=digest or identity(a)!=identity(b) or identity(b)!=identity(os.lstat(path)):raise ValueError("stable file identity")
  return body
 finally:os.close(fd)
for spec in cfg["fixed_runtime"]:read(spec["path"],spec["bytes"],spec["sha256"])
want={"inputs/BACKEND_REQUEST.json","backend_probe.py","PRIVATE_INPUTS.json"}
if len(cfg["files"])!=3 or {r["path"] for r in cfg["files"]}!=want:raise ValueError("exact package files")
for r in cfg["files"]:
 body=r["text"].encode("utf-8")
 if len(body)!=r["bytes"] or hashlib.sha256(body).hexdigest()!=r["sha256"]:raise ValueError("package body")
 if r["path"].endswith(".py"):compile(body,r["path"],"exec",dont_inherit=True)
os.umask(0o077);root.mkdir(mode=0o700);(root/"inputs").mkdir(mode=0o700);records=[]
for r in cfg["files"]:
 body=r["text"].encode("utf-8");path=root/r["path"]
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  view=memoryview(body)
  while view:
   n=os.write(fd,view)
   if n<=0:raise ValueError("complete package write")
   view=view[n:]
  os.fsync(fd)
 finally:os.close(fd)
 info=os.lstat(path)
 if info.st_uid!=os.getuid() or info.st_nlink!=1 or stat.S_IMODE(info.st_mode)!=0o600 or read(path,r["bytes"],r["sha256"])!=body:raise ValueError("whole private postimage")
 records.append({k:r[k] for k in ("path","bytes","sha256")})
if time.monotonic()-start>20:raise ValueError("bounded staging")
print(json.dumps({"schema":"hepta.j1.backend-staged.v1","root":str(root),"task":cfg["task"],"files":records,"python_sources_compiled":1,"cloud_calls":0,"model_calls":0,"wall_seconds":time.monotonic()-start},sort_keys=True))
