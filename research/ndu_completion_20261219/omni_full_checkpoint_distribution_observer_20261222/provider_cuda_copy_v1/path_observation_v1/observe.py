"""Read-only observation of the two fixed CUDA paths; no imports of CUDA or model."""
import hashlib,json,os,stat,time
from pathlib import Path
PATHS=("/usr/local/lib/python3.13/dist-packages/nvidia/cu13/lib/libcudart.so.13",
 "/usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96")
started=time.monotonic()
def node(s):
 return dict(dev=s.st_dev,inode=s.st_ino,mode=s.st_mode,uid=s.st_uid,gid=s.st_gid,links=s.st_nlink,bytes=s.st_size,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)
def check():
 if time.monotonic()-started>=20:raise TimeoutError("fixed observation deadline")
def observe(path):
 row=dict(path=path,completed=False,parents=[])
 fds=[];fd=None
 try:
  parent=os.open("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC);fds.append(parent)
  prefix=Path("/")
  row["parents"].append(dict(path="/",stat=node(os.fstat(parent))))
  for part in Path(path).parts[1:-1]:
   check()
   parent=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=parent)
   fds.append(parent);prefix/=part
   row["parents"].append(dict(path=str(prefix),stat=node(os.fstat(parent))))
  before=node(os.stat(Path(path).name,dir_fd=parent,follow_symlinks=False));row["file_before"]=before
  if not stat.S_ISREG(before["mode"]) or not 0<=before["bytes"]<=2097152:raise ValueError("bounded regular file")
  fd=os.open(Path(path).name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=parent)
  if node(os.fstat(fd))!=before:raise ValueError("file changed before open")
  digest=hashlib.sha256();total=0
  while True:
   check();block=os.read(fd,min(65536,2097153-total))
   if not block:break
   total+=len(block)
   if total>2097152:raise ValueError("file byte cap")
   digest.update(block)
  after=node(os.fstat(fd));row["file_after"]=after
  if after!=before or total!=before["bytes"] or node(os.lstat(path))!=before:raise ValueError("file changed or extent")
  row.update(completed=True,identity=dict(bytes=total,sha256=digest.hexdigest()))
 except BaseException as error:
  row["failure"]=dict(type=type(error).__name__,message=str(error))
 finally:
  for f in ([fd] if fd is not None else [])+list(reversed(fds)):os.close(f)
  row["descriptors_closed"]=True
 return row
rows=[observe(path) for path in PATHS]
result=dict(schema="hepta.cuda.fixed-path-observation.v1",observations=rows,all_reads_complete=all(r["completed"] for r in rows),
 uid=os.geteuid(),gid=os.getegid(),groups=os.getgroups(),model_calls=0,CUDA_calls=0,network_calls=0,
 resource_limits_modified=False,permission_changes=0,qualification_claimed=False,wall_before_result_seconds=time.monotonic()-started)
raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
if len(raw)>65536:raise ValueError("result cap")
with Path("cuda_path_observation.json").open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
print(raw.decode(),end="",flush=True)
