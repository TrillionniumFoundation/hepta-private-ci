import os, signal, time
start=time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,10)
import resource
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
os.sched_setaffinity(0,{2})
import hashlib,json,stat
from pathlib import Path
work=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r14-absence-runtime-package-20261231-v1")
expected={"prepare_runtime.py":{"sha256":"d408de5ff5ea29ee74ae0cffcee2a7a25ce616186448a380e11d99aed49eec7e","size":18869,"version":"66306:33709853:18869:1798753263201102713:1798753263201422409"},"PREPARE_PLAN.json":{"sha256":"e8b76ace15a762c121300910f1232b7bcd8acfe0c1356dc1d813b3179f374c98","size":35721,"version":"66306:33709855:35721:1798753269218453615:1798753269219407964"}}
result={"schema":"hepta.hcsn.r14.preparation-material-mode.v1","files":[],"provider_calls":0,"candidate_imports":0,"activation":False}
root_stat=work.lstat()
assert stat.S_ISDIR(root_stat.st_mode) and root_stat.st_uid==os.geteuid()
assert set(os.listdir(work))=={"prepare_runtime.py","PREPARE_PLAN.json"}
result["directory_before_mode"]=stat.S_IMODE(root_stat.st_mode)
opened=[]
try:
 for name,row in expected.items():
  p=work/name
  fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);opened.append(fd)
  s=os.fstat(fd)
  assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid()
  assert s.st_size==row["size"]
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read()
  assert hashlib.sha256(b).hexdigest()==row["sha256"]
  observed=f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}"
  assert observed==row["version"]
  result["files"].append({"path":str(p),"sha256":row["sha256"],"bytes":len(b),"before_version":observed,"before_mode":stat.S_IMODE(s.st_mode)})
 for fd,row in zip(opened,result["files"]):
  os.fchmod(fd,0o400);os.fsync(fd)
  s=os.fstat(fd);row["after_mode"]=stat.S_IMODE(s.st_mode)
  row["after_version"]=f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}"
 os.chmod(work,0o700,follow_symlinks=False)
 result["directory_after_mode"]=stat.S_IMODE(work.lstat().st_mode)
 result["elapsed_seconds"]=time.monotonic()-start
 result["accepted"]=all(x["after_mode"]==0o400 for x in result["files"]) and result["directory_after_mode"]==0o700
 body=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
 fd=os.open(work/"MATERIAL_MODE_RECEIPT.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
 try:os.write(fd,body);os.fsync(fd)
 finally:os.close(fd)
 d=os.open(work,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
 print(json.dumps(result,sort_keys=True))
finally:
 for fd in opened:os.close(fd)
