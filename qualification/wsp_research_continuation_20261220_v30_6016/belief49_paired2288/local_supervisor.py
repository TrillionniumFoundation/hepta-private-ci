"""One local paired2288 scientific child; use only after explicit venue selection."""
import ctypes,hashlib,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-belief49-paired2288-20261220-v1"
BOOTSTRAP=r'''import json,os,resource,runpy,sys
sys.dont_write_bytecode=True
limits={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
for k,v in limits.items():resource.setrlimit(k,v)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
record={"schema":"hepta.paired2288-local-child-resources.v1","pid":os.getpid(),
 "python":sys.version,"python_executable":sys.executable,
 "rlimits":{str(k):list(resource.getrlimit(k)) for k in limits},
 "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
 "source_imports_before_limits":False,"cgroup_enforced":False,"aggregate_CPU_or_memory_claimed":False}
with open("CHILD_RESOURCES.json","x") as f:
 json.dump(record,f,sort_keys=True,separators=(",",":"));f.write("\n");f.flush();os.fsync(f.fileno())
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name="__main__")
'''
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(path,value):
 b=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 need(len(b)<=4194304,"bounded supervisor output")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":str(path),"bytes":len(b),"sha256":sha(b)}
def regular(path,pin,maximum=4194304):
 p=Path(path);need(p.is_absolute() and not p.is_symlink() and p.is_file(),"regular absolute source")
 need(p.stat().st_size==pin["bytes"]<=maximum,"bounded source extent")
 b=p.read_bytes();need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"source bytes "+p.name);return b
def group_live(pgid):
 try:os.killpg(pgid,0)
 except ProcessLookupError:return False
 except PermissionError:return True
 try:
  if int(Path("/proc/self").resolve().name)!=os.getpid():return True
 except (OSError,ValueError):return True
 for p in Path("/proc").iterdir():
  if not p.name.isdigit():continue
  try:
   f=(p/"stat").read_text().rsplit(")",1)[1].split()
   if int(f[2])==pgid and f[0]!="Z":return True
  except (OSError,ValueError,IndexError):continue
 return False
def stop(proc):
 for sig,grace in ((signal.SIGTERM,0.5),(signal.SIGKILL,1.5)):
  if proc.poll() is None or group_live(proc.pid):
   try:os.killpg(proc.pid,sig)
   except ProcessLookupError:pass
  end=time.monotonic()+grace
  while time.monotonic()<end:
   proc.poll()
   if proc.returncode is not None and not group_live(proc.pid):return True
   time.sleep(.05)
 proc.poll();return proc.returncode is not None and not group_live(proc.pid)
def main():
 need(len(sys.argv)==3 and len(sys.argv[2])==64,"frozen venue amendment and SHA")
 path=Path(sys.argv[1]).resolve();raw=path.read_bytes();need(sha(raw)==sys.argv[2],"amendment identity")
 a=json.loads(raw);need(a["schema"]=="hepta.paired2288-local-venue-amendment.v1" and a["scientific_key"]==KEY,"local amendment")
 need(a["automatic_retry"] is False and a["maximum_scientific_children"]==1 and a["cloud_result_claimed"] is False,"one local child only")
 need(a["other_venue_execution_permitted"] is False,"no alternative venue execution")
 regular(Path(__file__).resolve(),a["supervisor"])
 py=Path(sys.executable).resolve();need(str(py)==a["python"]["path"],"exact chosen interpreter")
 regular(py,a["python"],67108864)
 inp=Path(a["input_root"]).resolve()
 need({x.name for x in inp.iterdir()}==set(a["inputs16"]),"exact local16 namespace")
 for n,v in a["inputs16"].items():regular(inp/n,v)
 protocol=inp/"PROTOCOL_FROZEN.json";p=json.loads(regular(protocol,a["protocol"]))
 need(p["planned_venue"]=="local_executor_finite_amendment_v1" and p["scientific_key"]==KEY,"explicit local protocol")
 worker=inp/p["worker"]["name"];regular(worker,p["worker"])
 e=Path(a["execution_root"]);need(e.is_absolute() and not e.exists(),"persistent create-only scientific claim")
 e.mkdir(mode=0o700)
 claim=dump(e/"EXECUTION_CLAIM.json",{"scientific_key":KEY,"amendment_sha256":sha(raw),
 "protocol_sha256":a["protocol"]["sha256"],"candidate_sha256":p["candidate_sha256"],
 "supervisor_pid":os.getpid(),"maximum_children":1,"scientific_child_dispatch_not_yet_confirmed":True,
 "physical_venue":"local_executor","cloud_result_claimed":False,"automatic_retry":False})
 env=dict(os.environ);env.pop("HEPTA_PRIVATE_INPUT_ATTESTATION",None)
 env["HEPTA_PRIVATE_INPUT_ROOT"]=str(inp);env["PYTHONDONTWRITEBYTECODE"]="1"
 for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):env[k]="1"
 argv=[str(py),"-I","-B","-u","-c",BOOTSTRAP,str(worker),str(protocol),a["protocol"]["sha256"]]
 dump(e/"CHILD_REQUEST.json",{"argv":argv,"cwd":str(e),"changed_environment_keys":sorted(k for k in env if os.environ.get(k)!=env[k]),
 "removed_environment_key":"HEPTA_PRIVATE_INPUT_ATTESTATION","child_CPU_seconds":[45,46],"child_wall_seconds":60,
 "child_AS_bytes":1073741824,"child_FSIZE_bytes":4194304,"child_NOFILE":64,"child_CORE":0,"child_affinity_count":1,"child_nice":15})
 libc=ctypes.CDLL(None,use_errno=True);libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];libc.prctl.restype=ctypes.c_int
 parent=os.getpid()
 def pdeath():
  if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=parent:os._exit(125)
 proc=None;attempted=False;started=False;stopped=False;timed_out=False;error=None;exit_code=None;before=resource.getrusage(resource.RUSAGE_CHILDREN)
 start=time.monotonic()
 with (e/"child_stdout.log").open("xb",buffering=0) as stdout,(e/"child_stderr.log").open("xb",buffering=0) as stderr:
  try:
   attempted=True
   proc=subprocess.Popen(argv,cwd=e,env=env,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=pdeath)
   started=True
   dump(e/"CHILD_STARTED.json",{"pid":proc.pid,"process_group":proc.pid,"dispatch_confirmed":True,
   "scientific_functions_executed_not_inferred_from_start":True,"automatic_retry":False})
   resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
   resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
   resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
   def interrupted(signum,frame):raise RuntimeError("supervisor signal "+str(signum))
   for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGXCPU):signal.signal(sig,interrupted)
   while proc.poll() is None:
    if time.monotonic()-start>=60:timed_out=True;break
    need(stdout.tell()<=4194304 and stderr.tell()<=4194304,"bounded child logs")
    time.sleep(.05)
   if proc.poll() is None or group_live(proc.pid):stopped=stop(proc)
   else:stopped=True
   exit_code=proc.returncode
  except BaseException as exc:
   error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
   if proc is not None:stopped=stop(proc);exit_code=proc.returncode
  finally:
   if proc is not None and (proc.poll() is None or group_live(proc.pid)):
    stopped=stop(proc);exit_code=proc.returncode
   stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 source_unchanged=False;scientific=None;entry=None
 try:
  need(path.read_bytes()==raw,"frozen venue source unchanged");regular(Path(__file__).resolve(),a["supervisor"]);regular(py,a["python"],67108864)
  for n,v in a["inputs16"].items():regular(inp/n,v)
  source_unchanged=True
  r=e/KEY/"scientific/RESULT.json"
  if r.is_file():
   need(r.stat().st_size<=131072,"bounded scientific result");scientific=json.loads(r.read_bytes())
   need(scientific["scientific_key"]==KEY and scientific["candidate_sha256"]==p["candidate_sha256"],"original scientific result")
  er=e/KEY/"ENTRY_RESULT.json"
  if er.is_file():
   need(er.stat().st_size<=65536,"bounded entry result");entry=json.loads(er.read_bytes())
   need(entry["scientific_key"]==KEY,"original entry result")
   ar=e/KEY/entry["output_archive"]["path"];regular(ar,entry["output_archive"])
 except BaseException as exc:
  extra={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
  error={"original_error":error,"post_execution_custody_error":extra}
 good=bool(started and stopped and not timed_out and exit_code==0 and error is None and source_unchanged
 and scientific and scientific.get("scientific_completed") is True and entry and entry.get("scientific_completed") is True)
 files=[]
 for q in sorted(e.rglob("*")):
  if q.is_file():
   b=q.read_bytes();files.append({"path":q.relative_to(e).as_posix(),"bytes":len(b),"sha256":sha(b)})
 result={"schema":"hepta.paired2288-local-supervisor-result.v1","scientific_key":KEY,"physical_venue":"local_executor",
 "cloud_result_claimed":False,"dispatch_attempted":attempted,"child_started":started,"child_stopped":stopped,"child_exit_code":exit_code,
 "scientific_completed":good,"all2288_candidate_targets_passed":bool(good and scientific["actual_all2288_candidate_targets_passed"]),
 "no_baseline_correct_target_regressions":bool(good and scientific["no_baseline_correct_target_regressions"]),
 "scientific_status":None if scientific is None else scientific["status"],"input_and_source_pins_unchanged":source_unchanged,
 "wall_seconds":time.monotonic()-start,"timed_out":timed_out,
 "parent_RUSAGE_CHILDREN_CPU_delta_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
 "parent_RUSAGE_CHILDREN_scope":"Parent reaped-child delta; not a kernel aggregate CPU quota.",
 "scientific_child_limits":{"CPU":[45,46],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],
 "NOFILE":[64,64],"CORE":[0,0],"wall_seconds":60,"affinity_count":1,"nice":15},
 "supervisor_limits_applied_after_child_spawn":{"CPU":[10,11],"AS":[536870912,536870912],"FSIZE":[4194304,4194304],
 "NOFILE":[64,64],"CORE":[0,0],"affinity_count":1,"nice":15},"aggregate_CPU_or_memory_limit_claimed":False,
 "files":files,"error":error,"automatic_retry":False,"deployment_eligible":False}
 receipt=dump(e/"SUPERVISOR_RESULT.json",result)
 print(json.dumps({"result":receipt,"scientific_completed":good,"scientific_status":result["scientific_status"],
 "actual_all2288_candidate_targets_passed":result["all2288_candidate_targets_passed"],"child_exit_code":exit_code,"timed_out":timed_out,"error":error},sort_keys=True),flush=True)
 return 0 if good else 2
if __name__=="__main__":
 try:code=main()
 except BaseException as exc:
  print(json.dumps({"schema":"hepta.paired2288-local-preflight-error.v1","type":type(exc).__name__,
  "message":str(exc),"traceback":traceback.format_exc(),"automatic_retry":False},sort_keys=True),flush=True);code=2
 sys.exit(code)
