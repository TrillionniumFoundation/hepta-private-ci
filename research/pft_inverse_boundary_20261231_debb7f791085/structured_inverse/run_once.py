"""Single bounded child, complete wait4 accounting and no automatic retries."""
from pathlib import Path
import json,os,resource,signal,sys,time,hashlib
HERE=Path(__file__).resolve().parent
out=HERE/'result'
out.mkdir(exist_ok=False)
start=time.perf_counter();start_cpu=time.process_time()
pid=os.fork()
if pid==0:
 try:
  resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
  resource.setrlimit(resource.RLIMIT_CPU,(90,91))
  resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
  os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
  fd=os.open(str(out/'STDOUT.txt'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.dup2(fd,1);os.close(fd)
  fd=os.open(str(out/'STDERR.txt'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.dup2(fd,2);os.close(fd)
  os.execv(sys.executable,[sys.executable,str(HERE/'solve_clean_d2.py'),str(out/'STRUCTURED_RESULT.json')])
 except BaseException as exc:
  print(type(exc).__name__+': '+str(exc),flush=True);os._exit(127)
timeout=False
while True:
 got,status,usage=os.wait4(pid,os.WNOHANG)
 if got:break
 if time.perf_counter()-start>120:
  timeout=True;os.kill(pid,signal.SIGKILL);_,status,usage=os.wait4(pid,0);break
 time.sleep(.05)
report={'schema':'hepta.hcsn.structured-inverse-owned-child-cost.v1','wall_seconds':time.perf_counter()-start,
 'child_cpu_user_seconds':usage.ru_utime,'child_cpu_system_seconds':usage.ru_stime,
 'child_cpu_total_seconds':usage.ru_utime+usage.ru_stime,'child_peak_rss_kib':usage.ru_maxrss,
 'parent_cpu_seconds_before_receipt':time.process_time()-start_cpu,'exit_code':os.waitstatus_to_exitcode(status),
 'timed_out':timeout,'limits':{'wall_seconds':120,'cpu_soft_seconds':90,'cpu_hard_seconds':91,'address_space_bytes':512*1024**2,'file_bytes':8*1024**2},
 'automatic_retries':0,'artifact_identities':{}}
for p in sorted(out.iterdir()):
 data=p.read_bytes();report['artifact_identities'][p.name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
(out/'OPERATOR_COST.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2),flush=True)
sys.exit(0 if report['exit_code']==0 and not timeout else 1)
