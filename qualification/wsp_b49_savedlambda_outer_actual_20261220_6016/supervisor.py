"""Single create-only process envelope for original saved-lambda outer RHS transfer."""
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
def need(x,m):
 if not x:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def save(path,obj):
 b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode();need(len(b)<=4194304,"bounded receipt")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def pin(item,maximum=4194304):
 path=Path(item["path"]);need(path.is_file() and not path.is_symlink(),"regular pin")
 need(path.stat().st_size==item["bytes"]<=maximum,"pin extent")
 b=path.read_bytes();need(sha(b)==item["sha256"],"source/input identity "+str(path))
def verify(p):
 for x in p["inputs"].values():pin(x)
 pin(p["worker"]);pin(p["supervisor"]);pin(p["method"]);pin(p["python"],maximum=67108864)
 need(str(Path(sys.executable).resolve())==p["python"]["path"],"same pinned interpreter")
 need(p["limits"]=={"CPU":[5,6],"AS":[268435456,268435456],"FSIZE":[4194304,4194304],
 "NOFILE":[64,64],"CORE":[0,0],"wall_seconds":15,"affinity":[0],"nice":15},"frozen resource gate")
def gate():
 for kind,value in ((resource.RLIMIT_CPU,(5,6)),(resource.RLIMIT_AS,(256<<20,256<<20)),
 (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
  resource.setrlimit(kind,value)
 os.sched_setaffinity(0,{0})
 prior=os.getpriority(os.PRIO_PROCESS,0)
 if prior>15:raise RuntimeError("cannot raise priority")
 if prior<15:os.nice(15-prior)
def main():
 os.umask(0o077);need(len(sys.argv)==3,"protocol path and SHA")
 proto=Path(sys.argv[1]).resolve();raw=proto.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol")
 p=json.loads(raw);need(p["schema"]=="hepta.b49-savedlambda-outer-protocol.v1","protocol schema")
 need(Path(__file__).resolve()==Path(p["supervisor"]["path"]),"fixed supervisor")
 verify(p)
 out=Path(p["execution_root"]);out.mkdir(mode=0o700,exist_ok=False);science=out/"scientific";science.mkdir(mode=0o700)
 save(out/"SUPERVISOR_CLAIM.json",{"scientific_key":p["scientific_key"],"protocol_sha256":sha(raw),
 "maximum_children":1,"maximum_diagnostics":1,"automatic_retry":False,"physical_venue":"current_executor"})
 command=[p["python_requested"],"-I","-B",p["worker"]["path"],str(proto),sha(raw),p["data_root"],str(science)]
 env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","LD_LIBRARY_PATH") if k in os.environ}
 env["PYTHONDONTWRITEBYTECODE"]="1"
 started=time.monotonic();proc=None;code=None;timed_out=False;error=None
 try:
  with (out/"child_stdout.log").open("xb") as stdout,(out/"child_stderr.log").open("xb") as stderr:
   proc=subprocess.Popen(command,cwd=science,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
   close_fds=True,start_new_session=True,preexec_fn=gate)
   try:proc.wait(timeout=max(0,15-(time.monotonic()-started)))
   except subprocess.TimeoutExpired:
    timed_out=True
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
    proc.wait(timeout=2)
   code=proc.returncode
 except BaseException as e:
  error={"type":type(e).__name__,"message":str(e)};traceback.print_exc()
  if proc is not None and proc.poll() is None:
   os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=2);code=proc.returncode
 unchanged=True
 try:verify(p);need(proto.read_bytes()==raw,"protocol unchanged")
 except Exception as e:unchanged=False;error={"type":type(e).__name__,"message":str(e)}
 child_result=None
 if (science/"RESULT.json").is_file():
  try:child_result=json.loads((science/"RESULT.json").read_bytes())
  except Exception as e:error={"type":type(e).__name__,"message":str(e)}
 completed=(code==0 and not timed_out and error is None and unchanged and isinstance(child_result,dict)
 and child_result.get("diagnostic_completed") is True and child_result.get("counts",{}).get("stored_reserve_rows_read")==2271)
 files=[]
 for path in sorted(out.rglob("*")):
  if path.is_file():
   need(not path.is_symlink() and path.stat().st_size<=4194304,"bounded regular outputs")
   b=path.read_bytes();files.append({"path":str(path.relative_to(out)),"bytes":len(b),"sha256":sha(b)})
 need(sum(x["bytes"] for x in files)+32768<=8388608,"bounded total outputs")
 result={"schema":"hepta.b49-savedlambda-outer-envelope-result.v1","diagnostic_completed":completed,
 "scientific_key":p["scientific_key"],"child_exit_code":code,"timed_out":timed_out,
 "child_started":proc is not None,"child_stopped":proc is not None and proc.poll() is not None,
 "input_sources_unchanged":unchanged,"error":error,"outputs":files,"maximum_children":1,"automatic_retry":False,
 "wall_seconds":time.monotonic()-started,"supervisor_CPU_seconds":time.process_time(),
 "child_CPU_seconds":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
 "physical_venue":"current_executor","new_model_DP_weights":0,"HIA_common_reference_invoked":False,"original_dual_or_solver_replayed":False}
 save(out/"SUPERVISOR_RESULT.json",result)
 print(json.dumps({"diagnostic_completed":completed,"child_exit_code":code,"timed_out":timed_out,"error":error}),flush=True)
 return 0 if completed else 2
if __name__=="__main__":sys.exit(main())
