"""Reserved output storage for one bounded local Rust qualification."""
import hashlib,json,os,stat
from pathlib import Path

MIB=1024**2
META_CAP=128*1024
LOG_CAP=4*MIB
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(path,cap):
 p=Path(path);s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>cap:
  raise ValueError("REGULAR_CAP:"+str(p))
 b=p.read_bytes()
 if len(b)!=s.st_size:raise ValueError("CHANGED_FILE")
 return b
def exact(path,row):
 b=read(path,row["bytes"])
 if pin(b)!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("IDENTITY:"+str(path))
 return b
def reserve(path,cap):
 fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:os.posix_fallocate(fd,0,cap);os.fsync(fd)
 finally:os.close(fd)
def write_all(fd,data,offset=0):
 v=memoryview(data)
 while v:
  n=os.pwrite(fd,v,offset)
  if n<=0:raise OSError("SHORT_RESERVED_WRITE")
  v,offset=v[n:],offset+n
 return offset
def reserved_json(path,value,cap=META_CAP):
 b=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 if len(b)>cap:raise ValueError("METADATA_CAP")
 fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
 try:
  st=os.fstat(fd)
  if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size!=cap:
   raise ValueError("RESERVATION_IDENTITY")
  write_all(fd,b);os.ftruncate(fd,len(b));os.fsync(fd)
 finally:os.close(fd)
 return pin(b)
def put(path,data,cap=META_CAP):
 if len(data)>cap:raise ValueError("METADATA_CAP")
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:write_all(fd,data);os.fsync(fd)
 finally:os.close(fd)
 return pin(data)
def json_put(path,value,cap=META_CAP):
 return put(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode(),cap)
def inventory(root):
 rows=[];total=0
 for path in sorted(Path(root).rglob("*")):
  if path.is_dir() and not path.is_symlink():continue
  data=read(path,LOG_CAP)
  rows.append({"path":path.relative_to(root).as_posix(),**pin(data)})
  total+=len(data)
  if len(rows)>128 or total>16*MIB:raise ValueError("RETAINED_CAP")
 return {"files":rows,"file_count":len(rows),"bytes":total}
def resource_state():
 import resource
 pid=os.getpid()
 lines=Path("/proc/"+str(pid)+"/cgroup").read_text().splitlines()
 parts=[x.split(":",2)[2] for x in lines if x.startswith("0::")]
 if len(parts)!=1 or ".." in Path(parts[0]).parts:raise ValueError("OWN_CGROUP_PATH")
 root=Path("/sys/fs/cgroup")/parts[0].lstrip("/")
 fields={n:(root/n).read_text().strip() for n in
         ("cpu.max","memory.max","memory.current","memory.events","cgroup.procs")}
 q,t=fields["cpu.max"].split()
 if q=="max" or int(q)!=int(t) or fields["memory.max"]!=str(2*1024**3):
  raise ValueError("EXACT_CPU_MEMORY")
 if str(pid) not in fields["cgroup.procs"].split():raise ValueError("OWN_PID")
 if len(os.sched_getaffinity(0))!=1:raise ValueError("SINGLE_CPU_AFFINITY")
 return {"pid":pid,"own_cgroup":str(root),"cgroup":fields,
         "affinity":sorted(os.sched_getaffinity(0)),
         "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
         "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))}
