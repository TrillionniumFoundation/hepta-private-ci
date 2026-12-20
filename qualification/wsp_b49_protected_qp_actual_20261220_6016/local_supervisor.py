"""One local protected2271 QP scientific child; use only after explicit venue selection."""
import ctypes,hashlib,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-belief49-protected2271-qp-20261220-v1"
BOOTSTRAP=r'''import json,os,resource,runpy,sys
sys.dont_write_bytecode=True
limits={resource.RLIMIT_CPU:(43,44),resource.RLIMIT_AS:(1073741824,1073741824),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
for k,v in limits.items():resource.setrlimit(k,v)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
record={"schema":"hepta.protected2271-qp-local-child-resources.v1","pid":os.getpid(),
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
 a=json.loads(raw);need(a["schema"]=="hepta.protected2271-qp-local-continuation-amendment.v1" and a["scientific_key"]==KEY,"local amendment")
 need(a["automatic_retry"] is False and a["maximum_scientific_children"]==1 and a["cloud_result_claimed"] is False,"one local child only")
 need(a["other_venue_execution_permitted"] is False,"no alternative venue execution")
 need(a["scientific_process_index"]==2 and a["all_venues_combined_maximum_scientific_executions"]==2
 and a["remaining_QP_calls"]==1 and a["maximum_F32_candidates"]==1,"explicit two-process first-QP continuation")
 previous=json.loads(regular(Path(a["previous_stopped_supervisor"]["path"]),a["previous_stopped_supervisor"]))
 prior_claim=json.loads(regular(Path(a["previous_durable_claim"]["path"]),a["previous_durable_claim"]))
 need(previous["scientific_key"]==prior_claim["scientific_key"]==KEY and previous["child_stopped"] is True
 and previous["child_exit_code"]==2 and previous["timed_out"] is False
 and previous["input_and_source_pins_unchanged"] is True,"original completed stopped predecessor")
 need(previous["parent_RUSAGE_CHILDREN_CPU_delta_seconds"]<2 and previous["wall_seconds"]<2,"two-second prior resource charge")
 regular(Path(__file__).resolve(),a["supervisor"])
 py=Path(sys.executable).resolve();need(str(py)==a["python"]["path"],"exact chosen interpreter")
 regular(py,a["python"],67108864)
 inp=Path(a["input_root"]).resolve()
 need({x.name for x in inp.iterdir()}==set(a["inputs16"]),"exact local16 namespace")
 for n,v in a["inputs16"].items():regular(inp/n,v)
 protocol=inp/"PROTOCOL_FROZEN.json";p=json.loads(regular(protocol,a["protocol"]))
 need(p["scientific_key"]==KEY and p["execution_requires_separate_root_admission"] is True,"same frozen scientific protocol")
 worker=inp/p["worker"]["name"];regular(worker,p["worker"])
 entry_path=Path(a["entry"]["path"]);regular(entry_path,a["entry"])
 e=Path(a["execution_root"]);need(e.is_absolute() and not e.exists(),"persistent create-only scientific claim")
 durable=Path(a["durable_claim_root"])
 need(durable.is_absolute() and not durable.exists(),"workspace create-only durable claim")
 need(e.parent==Path("/tmp") and os.statvfs("/tmp").f_bavail*os.statvfs("/tmp").f_frsize>=33554432,"ordinary tmp output capacity")
 durable.mkdir(mode=0o700)
 claim=dump(durable/"EXECUTION_CLAIM.json",{"scientific_key":KEY,"amendment_sha256":sha(raw),
 "protocol_sha256":a["protocol"]["sha256"],"maximum_QP_calls":1,"maximum_candidate_checkpoints":1,
 "supervisor_pid":os.getpid(),"maximum_children":1,"scientific_child_dispatch_not_yet_confirmed":True,
 "physical_venue":"local_executor","cloud_result_claimed":False,"automatic_retry":False,
 "scientific_process_index":2,"maximum_cumulative_scientific_processes":2,
 "previous_stopped_supervisor":a["previous_stopped_supervisor"],"remaining_QP_calls":1,
 "ordinary_output_root":str(e),"durable_claim_root":str(durable)})
 e.mkdir(mode=0o700)
 with (e/"EXECUTION_CLAIM.json").open("xb") as f:f.write((durable/"EXECUTION_CLAIM.json").read_bytes())
 env=dict(os.environ);env.pop("HEPTA_PRIVATE_INPUT_ATTESTATION",None)
 env["HEPTA_PRIVATE_INPUT_ROOT"]=str(inp);env["PYTHONDONTWRITEBYTECODE"]="1"
 for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):env[k]="1"
 argv=[str(py),"-I","-B","-u","-c",BOOTSTRAP,str(entry_path)]
 dump(e/"CHILD_REQUEST.json",{"argv":argv,"cwd":str(e),"changed_environment_keys":sorted(k for k in env if os.environ.get(k)!=env[k]),
 "removed_environment_key":"HEPTA_PRIVATE_INPUT_ATTESTATION","child_CPU_seconds":[43,44],"child_wall_seconds":58,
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
   dump(durable/"CHILD_STARTED.json",{"pid":proc.pid,"process_group":proc.pid,"dispatch_confirmed":True,"output_root":str(e),"automatic_retry":False})
   resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
   resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
   resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
   def interrupted(signum,frame):raise RuntimeError("supervisor signal "+str(signum))
   for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGXCPU):signal.signal(sig,interrupted)
   while proc.poll() is None:
    if time.monotonic()-start>=58:timed_out=True;break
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
  regular(entry_path,a["entry"])
  source_unchanged=True
  r=e/KEY/"scientific/RESULT.json"
  if r.is_file():
   need(r.stat().st_size<=131072,"bounded scientific result");scientific=json.loads(r.read_bytes())
   need(scientific["scientific_key"]==KEY,"original scientific result")
  er=e/KEY/"ENTRY_RESULT.json"
  if er.is_file():
   need(er.stat().st_size<=65536,"bounded entry result");entry=json.loads(er.read_bytes())
   need(entry["scientific_key"]==KEY,"original entry result")
   if entry.get("output_archive") is not None:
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
 child_cpu_delta=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
 supervisor_elapsed=time.monotonic()-start
 result={"schema":"hepta.protected2271-qp-local-continuation-supervisor-result.v1","scientific_key":KEY,"physical_venue":"local_executor",
 "cloud_result_claimed":False,"dispatch_attempted":attempted,"child_started":started,"child_stopped":stopped,"child_exit_code":exit_code,
 "scientific_completed":good,"ideal_protected2271_candidate_verified":bool(good and scientific.get("ideal_protected2271_R4_eta_feasibility_verified")),
 "ideal_protected_B49_excluded":bool(good and scientific.get("ideal_protected_B49_excluded")),
 "scientific_status":None if scientific is None else scientific.get("status"),"input_and_source_pins_unchanged":source_unchanged,
 "wall_seconds":supervisor_elapsed,"timed_out":timed_out,
 "parent_RUSAGE_CHILDREN_CPU_delta_seconds":child_cpu_delta,
 "prior_observed_child_CPU_seconds":previous["parent_RUSAGE_CHILDREN_CPU_delta_seconds"],
 "prior_observed_supervisor_wall_seconds":previous["wall_seconds"],
 "cumulative_observed_child_CPU_seconds":previous["parent_RUSAGE_CHILDREN_CPU_delta_seconds"]+child_cpu_delta,
 "cumulative_observed_supervisor_wall_seconds":previous["wall_seconds"]+supervisor_elapsed,
 "maximum_cumulative_scientific_processes":2,"scientific_children_started_including_predecessor":1+int(started),
 "parent_RUSAGE_CHILDREN_scope":"Parent reaped-child delta; not a kernel aggregate CPU quota.",
 "scientific_child_limits":{"CPU":[43,44],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],
 "NOFILE":[64,64],"CORE":[0,0],"wall_seconds":58,"affinity_count":1,"nice":15},
 "supervisor_limits_applied_after_child_spawn":{"CPU":[10,11],"AS":[536870912,536870912],"FSIZE":[4194304,4194304],
 "NOFILE":[64,64],"CORE":[0,0],"affinity_count":1,"nice":15},"aggregate_CPU_or_memory_limit_claimed":False,
 "files":files,"error":error,"automatic_retry":False,"actual_FP_exclusion_admitted":False,
 "actual_model_or_training_calls_admitted":0,"deployment_eligible":False}
 receipt=dump(e/"SUPERVISOR_RESULT.json",result)
 dump(durable/"SUPERVISOR_RESULT.json",result)
 print(json.dumps({"result":receipt,"scientific_completed":good,"scientific_status":result["scientific_status"],
 "ideal_protected2271_candidate_verified":result["ideal_protected2271_candidate_verified"],"child_exit_code":exit_code,"timed_out":timed_out,"error":error},sort_keys=True),flush=True)
 return 0 if good else 2
if __name__=="__main__":
 try:code=main()
 except BaseException as exc:
  print(json.dumps({"schema":"hepta.protected2271-qp-local-preflight-error.v1","type":type(exc).__name__,
  "message":str(exc),"traceback":traceback.format_exc(),"automatic_retry":False},sort_keys=True),flush=True);code=2
 sys.exit(code)
