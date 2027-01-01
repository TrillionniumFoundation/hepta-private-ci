import os,sys,json,shutil,platform,time
from pathlib import Path
t=time.monotonic()
home=Path.home()
paths=[home,home/"work",home/"work"/"hcsn-audit-3c210f35677b"]
rows=[]
for p in paths:
 if p.exists():
  s=os.statvfs(p);rows.append({"path":str(p.resolve()),"available_bytes":s.f_bavail*s.f_frsize,"free_bytes":s.f_bfree*s.f_frsize})
mounts=[]
for line in Path("/proc/mounts").read_text().splitlines():
 a=line.split()
 if len(a)>=3 and (a[1]=="/" or a[1]==str(home) or str(home).startswith(a[1].rstrip("/")+"/")):mounts.append({"mount":a[1],"fstype":a[2]})
mem={}
for line in Path("/proc/meminfo").read_text().splitlines():
 if line.startswith(("MemAvailable:","MemTotal:")):mem[line.split(":")[0]]=int(line.split()[1])*1024
print(json.dumps({"python":sys.version,"platform":platform.system(),"paths":rows,"mounts":mounts,"memory":mem,"affinity":sorted(os.sched_getaffinity(0)),"loadavg":os.getloadavg(),"tools":{k:shutil.which(k) for k in ("python3","rustc","cargo","taskset","timeout")},"elapsed_seconds":time.monotonic()-t,"scientific_executions":0,"file_writes":0},ensure_ascii=False))
