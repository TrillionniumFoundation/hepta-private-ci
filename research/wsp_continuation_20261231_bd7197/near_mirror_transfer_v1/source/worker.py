import hashlib,json,os,resource,signal,sys,time,traceback
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-near-mirror-transfer-bd719729-r43-v1")
SOURCE_SHA="a983b9ea369c262a2110f3e75ccbbb8f67e01334642318216deb0a0cc99c5205"
PATHS={
"check":"/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/IDEAL.CHECK.private.json",
"truth":"/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/UNPROTECTED_TRUTH_ROWS.private.json",
"projection":str(ROOT/"DOMAIN_PROJECTION.private.json")}
def save(name,obj):
 b=(json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n").encode()
 p=ROOT/name
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:pass
 return {"path":name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def alarm(signum,frame):raise TimeoutError("TRANSFER_WORKER_WALL_LIMIT")
resource.setrlimit(resource.RLIMIT_CPU,(4,5))
resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024,512*1024))
if hasattr(sys,"set_int_max_str_digits"):sys.set_int_max_str_digits(50000)
signal.signal(signal.SIGALRM,alarm);signal.alarm(5)
start=time.monotonic();cpu=time.process_time();terminal={"schema":"hepta.train30.near-mirror.worker-terminal.v1","state":"failed","source_sha256":SOURCE_SHA}
code=1
try:
 raw=(ROOT/"saved_transfer_bound.py").read_bytes()
 assert len(raw)==10961 and hashlib.sha256(raw).hexdigest()==SOURCE_SHA,"SOURCE_ID"
 module={"__name__":"saved_transfer_bound","__file__":str(ROOT/"saved_transfer_bound.py")}
 exec(compile(raw,str(ROOT/"saved_transfer_bound.py"),"exec"),module)
 result=module["analyze_verified"](PATHS,time.monotonic()+4.0)
 terminal["result"]=save("RESULT.private.json",result)
 terminal["state"]="succeeded";code=0
except BaseException as exc:
 terminal["error"]={"type":type(exc).__name__,"message":str(exc)[:2000]}
finally:
 signal.alarm(0)
 terminal["wall_seconds_before_terminal_fsync"]=time.monotonic()-start
 terminal["self_cpu_seconds_before_terminal_fsync"]=time.process_time()-cpu
 terminal["LP_calls"]=0;terminal["KKT_calls"]=0;terminal["model_calls"]=0
 save("WORKER_TERMINAL.private.json",terminal)
sys.exit(code)
