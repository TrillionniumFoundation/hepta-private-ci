import hashlib,json,os,resource,signal,stat,subprocess,sys,time
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-near-mirror-transfer-bd719729-r43-v1")
PYTHON="/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
PACKET_BYTES=26287
PACKET_SHA="216b37b74cc751a0910d7d24671258057a3ea50fe30e1b0f2895323d7bd6f769"
SOURCE_SHA="a983b9ea369c262a2110f3e75ccbbb8f67e01334642318216deb0a0cc99c5205"
PROJECTION_SHA="32110159b4bc18ac64a62bdb2743a39aaea71ba6b12b2c1ad76ba73af68508c5"
WORKER="import hashlib,json,os,resource,signal,sys,time,traceback\nfrom pathlib import Path\nROOT=Path(\"/home/qian-qi/HeptaRuntimeTasks/wsp-near-mirror-transfer-bd719729-r43-v1\")\nSOURCE_SHA=\"a983b9ea369c262a2110f3e75ccbbb8f67e01334642318216deb0a0cc99c5205\"\nPATHS={\n\"check\":\"/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/IDEAL.CHECK.private.json\",\n\"truth\":\"/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/UNPROTECTED_TRUTH_ROWS.private.json\",\n\"projection\":str(ROOT/\"DOMAIN_PROJECTION.private.json\")}\ndef save(name,obj):\n b=(json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(\",\",\":\"))+\"\\n\").encode()\n p=ROOT/name\n fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)\n try:\n  with os.fdopen(fd,\"wb\") as f:f.write(b);f.flush();os.fsync(f.fileno())\n finally:pass\n return {\"path\":name,\"bytes\":len(b),\"sha256\":hashlib.sha256(b).hexdigest()}\ndef alarm(signum,frame):raise TimeoutError(\"TRANSFER_WORKER_WALL_LIMIT\")\nresource.setrlimit(resource.RLIMIT_CPU,(4,5))\nresource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))\nresource.setrlimit(resource.RLIMIT_FSIZE,(512*1024,512*1024))\nif hasattr(sys,\"set_int_max_str_digits\"):sys.set_int_max_str_digits(50000)\nsignal.signal(signal.SIGALRM,alarm);signal.alarm(5)\nstart=time.monotonic();cpu=time.process_time();terminal={\"schema\":\"hepta.train30.near-mirror.worker-terminal.v1\",\"state\":\"failed\",\"source_sha256\":SOURCE_SHA}\ncode=1\ntry:\n raw=(ROOT/\"saved_transfer_bound.py\").read_bytes()\n assert len(raw)==10961 and hashlib.sha256(raw).hexdigest()==SOURCE_SHA,\"SOURCE_ID\"\n module={\"__name__\":\"saved_transfer_bound\",\"__file__\":str(ROOT/\"saved_transfer_bound.py\")}\n exec(compile(raw,str(ROOT/\"saved_transfer_bound.py\"),\"exec\"),module)\n result=module[\"analyze_verified\"](PATHS,time.monotonic()+4.0)\n terminal[\"result\"]=save(\"RESULT.private.json\",result)\n terminal[\"state\"]=\"succeeded\";code=0\nexcept BaseException as exc:\n terminal[\"error\"]={\"type\":type(exc).__name__,\"message\":str(exc)[:2000]}\nfinally:\n signal.alarm(0)\n terminal[\"wall_seconds_before_terminal_fsync\"]=time.monotonic()-start\n terminal[\"self_cpu_seconds_before_terminal_fsync\"]=time.process_time()-cpu\n terminal[\"LP_calls\"]=0;terminal[\"KKT_calls\"]=0;terminal[\"model_calls\"]=0\n save(\"WORKER_TERMINAL.private.json\",terminal)\nsys.exit(code)\n"
WORKER_SHA="2c4f25f5516421d7d7089fe8b0c95685b81cf5b3411e08e6c37383a2f6f37a70"
PINNED=[
("/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/IDEAL.CHECK.private.json",487837,"edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0"),
("/home/qian-qi/HeptaRuntimeTasks/wsp-train30-decision-cells-bd719729-r2/package/actual_once/UNPROTECTED_TRUTH_ROWS.private.json",189963,"d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66")]
def need(ok,code):
 if not ok:raise RuntimeError(code)
def digest(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def saved(name,raw):
 fd=os.open(ROOT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {"path":name,**digest(raw)}
def record(name,obj):return saved(name,(json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n").encode())
def verify(path,size,sha):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size==size,"PINNED_SHAPE")
  b=f.read(size+1);z=os.fstat(f.fileno())
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"INPUT_CHANGED")
 need(len(b)==size and hashlib.sha256(b).hexdigest()==sha,"PINNED_BYTES")
 return {"path":path,**digest(b)}
def alarm(signum,frame):raise TimeoutError("TRANSFER_OWNER_WALL_LIMIT")
need(sys.executable==PYTHON and sys.argv==["-c"] and sys.orig_argv[1:4]==["-I","-B","-c"],"FIXED_ENTRY")
resource.setrlimit(resource.RLIMIT_CPU,(6,7))
resource.setrlimit(resource.RLIMIT_AS,(192*1024*1024,192*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,1024*1024))
signal.signal(signal.SIGALRM,alarm);signal.alarm(9)
t0=time.monotonic();cpu0=time.process_time();deadline=t0+8.0
raw=sys.stdin.buffer.read(PACKET_BYTES+1)
need(digest(raw)=={"bytes":PACKET_BYTES,"sha256":PACKET_SHA},"PACKET_ID")
payload=json.loads(raw)
need(set(payload)=={"schema","execution_id","source","projection"} and payload["schema"]=="hepta.train30.near-mirror-transfer.packet.v1" and payload["execution_id"]=="wsp-bd719729-near-mirror-transfer-r43-v1","PACKET_SCHEMA")
need(digest(payload["source"].encode())=={"bytes":10961,"sha256":SOURCE_SHA},"SOURCE_ID")
need(digest(payload["projection"].encode())=={"bytes":13510,"sha256":PROJECTION_SHA},"PROJECTION_ID")
need(hashlib.sha256(WORKER.encode()).hexdigest()==WORKER_SHA,"WORKER_ID")
py=verify(os.path.realpath(PYTHON),8020928,"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f")
need(ROOT.parent.is_dir() and not ROOT.parent.is_symlink(),"EXISTING_PARENT")
ROOT.mkdir(mode=0o700)
record("INTENT.json",{"schema":"hepta.train30.near-mirror.owner-intent.v1","execution_id":payload["execution_id"],"saved_exact_fraction_evaluation_calls":1,"new_LP_calls":0,"new_KKT_calls":0,"model_calls":0,"native_calls":0,"labels":0,"production":0,"wall_owner":8,"wall_cleanup":9,"H_timeout":12,"CPU_worker":[4,5],"AS_worker_bytes":134217728,"worker_math_seconds":4.0,"original_KKT_inherited":True,"actual_backend_qualified":False})
saved("OWNER.source.py",sys.orig_argv[4].encode())
saved("PACKET.private.json",raw)
saved("saved_transfer_bound.py",payload["source"].encode())
saved("DOMAIN_PROJECTION.private.json",payload["projection"].encode())
saved("worker.py",WORKER.encode())
terminal={"schema":"hepta.train30.near-mirror.owner-terminal.v1","state":"failed","execution_id":payload["execution_id"],"input_before":[],"input_after":[],"child_started":False,"all_children_known_terminal":False,"source_sha256":SOURCE_SHA,"worker_sha256":WORKER_SHA,"python":py}
child=None;code=1
try:
 terminal["input_before"]=[verify(*p) for p in PINNED]
 out=open(ROOT/"stdout.log","xb");err=open(ROOT/"stderr.log","xb")
 try:
  child=subprocess.Popen([PYTHON,"-I","-B",str(ROOT/"worker.py")],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
  terminal["child_started"]=True
  remaining=deadline-time.monotonic();need(remaining>0,"OWNER_DEADLINE_BEFORE_WAIT")
  try:child.wait(timeout=remaining)
  except subprocess.TimeoutExpired:
   os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=.5);raise TimeoutError("OWNER_CHILD_TIMEOUT")
 finally:
  out.flush();os.fsync(out.fileno());out.close();err.flush();os.fsync(err.fileno());err.close()
 terminal["returncode"]=child.returncode;terminal["all_children_known_terminal"]=True
 terminal["input_after"]=[verify(*p) for p in PINNED]
 verify(os.path.realpath(PYTHON),8020928,"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f")
 verify(str(ROOT/"saved_transfer_bound.py"),10961,SOURCE_SHA)
 verify(str(ROOT/"DOMAIN_PROJECTION.private.json"),13510,PROJECTION_SHA)
 need(child.returncode==0,"CHILD_FAILED")
 need((ROOT/"stdout.log").stat().st_size==0 and (ROOT/"stderr.log").stat().st_size==0,"NO_UNEXPECTED_STREAM")
 wr=json.loads((ROOT/"WORKER_TERMINAL.private.json").read_bytes());need(wr["state"]=="succeeded","WORKER_TERMINAL")
 result=verify(str(ROOT/"RESULT.private.json"),wr["result"]["bytes"],wr["result"]["sha256"])
 terminal["result"]=result;terminal["worker_terminal"]=digest((ROOT/"WORKER_TERMINAL.private.json").read_bytes())
 terminal["state"]="succeeded";code=0
except BaseException as exc:
 terminal["error"]={"type":type(exc).__name__,"message":str(exc)[:2000]}
finally:
 signal.alarm(0)
 if child is not None and child.poll() is None:
  os.killpg(child.pid,signal.SIGKILL)
  try:child.wait(timeout=.5)
  except subprocess.TimeoutExpired:pass
 if child is not None:terminal["all_children_known_terminal"]=child.poll() is not None;terminal["returncode"]=child.returncode
 terminal["wall_seconds_before_terminal_fsync"]=time.monotonic()-t0
 terminal["self_cpu_seconds_before_terminal_fsync"]=time.process_time()-cpu0
 terminal["reaped_children_cpu_seconds"]=sum((resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime))
 terminal["LP_calls"]=0;terminal["KKT_calls"]=0;terminal["model_calls"]=0;terminal["native_calls"]=0;terminal["new_labels"]=0;terminal["production"]=0
 receipt=record("EXTERNAL_TERMINAL.private.json",terminal)
 fd=os.open(ROOT,os.O_DIRECTORY|os.O_RDONLY);os.fsync(fd);os.close(fd)
 print(json.dumps({"state":terminal["state"],"execution_id":payload["execution_id"],"terminal":receipt,"result":terminal.get("result"),"all_children_known_terminal":terminal["all_children_known_terminal"]},sort_keys=True))
sys.exit(code)
