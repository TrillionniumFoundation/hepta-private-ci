"""Unique executor-local saved-H head50 envelope; original14 science files unchanged."""
import ctypes,errno,hashlib,json,os,platform,resource,runpy,signal,subprocess,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
THREADS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def need(x,m):
 if not x:raise RuntimeError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(path,value):
 raw=encoded(value);need(len(raw)<=4194304,"envelope output cap")
 with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def pin(path,spec,maximum=4194304):
 p=Path(path);need(p.is_file() and not p.is_symlink(),"regular pinned file "+str(p))
 need(p.stat().st_size==spec["bytes"]<=maximum,"pin extent "+str(p))
 b=p.read_bytes();need(digest(b)==spec["sha256"],"pin identity "+str(p));return b
def load_protocol(expected):
 f=Path(__file__).resolve().parent/"EXECUTION_VENUE_PROTOCOL.json";b=f.read_bytes()
 need(len(b)<65536 and digest(b)==expected,"frozen venue protocol")
 p=json.loads(b);need(p["schema"]=="hepta.head50.executor-local-envelope.v1","venue schema")
 need(p["venue"]=="current_executor_local_not_ROG_not_Colab","explicit physical venue")
 need(Path(__file__).resolve()==Path(p["supervisor_source"]["path"]),"envelope location")
 pin(__file__,p["supervisor_source"])
 need(p["process_limits"]=={"CPU":[45,46],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],
  "NOFILE":[64,64],"CORE":[0,0],"wall_seconds":60,"affinity":[0],"nice":15},"unchanged scientific limits")
 need(len(p["original_inputs"])==14 and sum(x["bytes"] for x in p["original_inputs"])==1373051,"original complete14")
 root=Path(p["input_root"]).resolve()
 need({x.name for x in root.iterdir()}=={x["name"] for x in p["original_inputs"]},"exact private inputs")
 for x in p["original_inputs"]:
  need(Path(x["name"]).name==x["name"],"simple input name");pin(root/x["name"],x)
 for x in p["dependencies"]:pin(x["path"],x,maximum=67108864)
 py=p["python_executable"]
 need(str(Path(py["requested_path"]).resolve())==py["resolved_path"],"frozen Python target")
 need(str(Path(sys.executable).resolve())==py["resolved_path"],"actual Python executable")
 pin(py["resolved_path"],py,maximum=67108864)
 need(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.byteorder=="little","frozen ABI")
 need(platform.python_version()==py["python_version"],"frozen Python version")
 return p
def resource_gate(p):
 z=p["process_limits"]
 for n,kind in (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE),
                ("NOFILE",resource.RLIMIT_NOFILE),("CORE",resource.RLIMIT_CORE)):
  resource.setrlimit(kind,tuple(z[n]));need(list(resource.getrlimit(kind))==z[n],"actual limit "+n)
 need(set(z["affinity"])<=os.sched_getaffinity(0),"allowed selected CPU")
 os.sched_setaffinity(0,set(z["affinity"]));need(sorted(os.sched_getaffinity(0))==z["affinity"],"one CPU")
 prior=os.getpriority(os.PRIO_PROCESS,0);need(prior<=15,"cannot increase process priority")
 if prior<15:os.nice(15-prior)
 need(os.getpriority(os.PRIO_PROCESS,0)==15,"actual nice15")
 return {"limits":z,"observed_affinity":sorted(os.sched_getaffinity(0)),"observed_nice":os.getpriority(os.PRIO_PROCESS,0)}

def install_native_denials(p):
 lib=ctypes.CDLL(next(x["path"] for x in p["dependencies"] if x["role"]=="libseccomp"))
 lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
 lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
 lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
 lib.seccomp_rule_add.restype=ctypes.c_int
 lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_load.restype=ctypes.c_int
 lib.seccomp_release.argtypes=[ctypes.c_void_p];lib.seccomp_release.restype=None
 c=ctypes.CDLL(None,use_errno=True)
 c.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];c.prctl.restype=ctypes.c_int
 need(c.prctl(38,1,0,0,0)==0,"no_new_privs")
 deny=("fork","vfork","clone","clone3","execve","execveat","socket","socketpair","connect","bind","listen",
       "accept","accept4","sendto","sendmsg","sendmmsg","recvfrom","recvmsg","recvmmsg","shutdown",
       "io_uring_setup","io_uring_enter","io_uring_register")
 ctx=lib.seccomp_init(0x7fff0000);need(bool(ctx),"seccomp context")
 installed=[]
 try:
  for name in deny:
   nr=lib.seccomp_syscall_resolve_name(name.encode());need(nr>=0,"known native syscall "+name)
   need(lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,nr,0)==0,"native deny rule "+name)
   installed.append({"name":name,"number":nr})
  need(lib.seccomp_load(ctx)==0,"load native deny filter")
 finally:lib.seccomp_release(ctx)
 need(c.prctl(39,0,0,0,0)==1 and c.prctl(21,0,0,0,0)==2,"actual NNP and filter mode")
 return {"no_new_privs":1,"seccomp_mode":2,"deny_errno":errno.EPERM,"denied_syscalls":installed,
  "additional_processes_and_native_threads_denied":True,"network_syscalls_denied":True}
def install_python_audit():
 denied=[]
 sdk={"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx"}
 def hook(event,args):
  if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.posix_spawn","os.exec","pty.spawn"):
   denied.append(event);raise PermissionError("extra process/network operation prohibited")
  if event=="import" and args:
   top=str(args[0]).split(".",1)[0]
   if top.startswith("hepta_") or top in sdk:
    denied.append("SDK import:"+top);raise PermissionError("cloud SDK prohibited")
 sys.addaudithook(hook);return denied
def prime_loaded_libc_only(p):
 # Frozen threadpoolctl _get_libc otherwise invokes ctypes.util.find_library,
 # which may spawn ldconfig. Cache its already loaded libc handle, not a fake
 # thread-count result or modified inspection function.
 dep=next(x for x in p["dependencies"] if x["role"]=="threadpoolctl_source")
 pin(dep["path"],dep)
 need("numpy" not in sys.modules,"no early NumPy import")
 import threadpoolctl
 need(Path(threadpoolctl.__file__).resolve()==Path(dep["path"]),"exact threadpoolctl module")
 cls=threadpoolctl.ThreadpoolController
 need(cls._system_libraries.get("libc") is None,"fresh library-inventory cache")
 libc=ctypes.CDLL("libc.so.6",mode=os.RTLD_NOLOAD)
 need(hasattr(libc,"dl_iterate_phdr"),"actual loaded libc inventory function")
 cls._system_libraries["libc"]=libc
 need(cls._get_libc() is libc and "numpy" not in sys.modules,"loaded libc only, still no NumPy")
 return {"strategy":"seed existing libc handle in frozen threadpoolctl inventory cache",
  "native_num_threads_functions_unchanged":True,"threadpool_info_not_replaced":True,
  "no_ldconfig_or_other_child":True,"module_path":dep["path"],"module_sha256":dep["sha256"]}

def child(p,expected):
 out=Path(p["execution_root"]);started=time.monotonic();worker_invoked=False;worker_exit=None
 state={"schema":"hepta.head50.executor-child-envelope.v1","physical_venue":p["venue"],
  "original_scientific_key":p["original_scientific_key"],"venue_protocol_sha256":expected,
  "scientific_worker_invoked":False,"worker_exit_code":None}
 denials=[]
 try:
  need(Path.cwd().resolve()==out,"fixed child output directory")
  claim=json.loads((out/"SUPERVISOR_CLAIM.json").read_bytes())
  need(claim["supervisor_pid"]==os.getppid() and claim["venue_protocol_sha256"]==expected,"single parent binding")
  state["resource_gate"]=resource_gate(p)
  save(out/"SCIENTIFIC_CHILD_CLAIM.json",{"pid":os.getpid(),"parent":os.getppid(),"venue_protocol_sha256":expected})
  for k in THREADS:os.environ[k]="1"
  os.environ["HEPTA_PRIVATE_INPUT_ROOT"]=p["input_root"];os.environ["PYTHONDONTWRITEBYTECODE"]="1"
  state["native_denials"]=install_native_denials(p);denials=install_python_audit()
  state["library_inventory_initialization"]=prime_loaded_libc_only(p)
  need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual scientific thread before worker")
  need("numpy" not in sys.modules,"original NumPy import gate preserved")
  save(out/"EXECUTOR_GATES_BEFORE_WORKER.json",state)
  worker=Path(p["input_root"])/"worker.py"
  sys.argv=[str(worker),p["original_scientific_protocol_sha256"]]
  worker_invoked=True;state["scientific_worker_invoked"]=True
  try:
   runpy.run_path(str(worker),run_name="__main__")
   worker_exit=0
  except SystemExit as e:
   worker_exit=0 if e.code is None else e.code if isinstance(e.code,int) else 1
  state["worker_exit_code"]=worker_exit
  return_code=worker_exit
 except BaseException as e:
  state["envelope_error"]={"type":type(e).__name__,"message":str(e)[:4096]}
  traceback.print_exc();return_code=70
 finally:
  state["scientific_worker_invoked"]=worker_invoked
  state["worker_exit_code"]=worker_exit
  state["denied_python_operation_attempts"]=denials
  state["elapsed_wall_seconds"]=time.monotonic()-started
  state["process_CPU_seconds"]=time.process_time()
  state["maxrss_KiB"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
  state["actual_thread_count_after_worker"]=len(list(Path("/proc/self/task").iterdir()))
  save(out/"EXECUTOR_CHILD_ENVELOPE_RESULT.json",state)
 return return_code
def supervise(p,expected):
 started=time.monotonic();out=Path(p["execution_root"]);out.mkdir(mode=0o700,exist_ok=False)
 save(out/"SUPERVISOR_CLAIM.json",{"schema":"hepta.head50.executor-supervisor-claim.v1",
  "supervisor_pid":os.getpid(),"venue_protocol_sha256":expected,"physical_venue":p["venue"],
  "original_scientific_key":p["original_scientific_key"],"maximum_scientific_children":1,"automatic_retry":False})
 (out/"temporary").mkdir(mode=0o700,exist_ok=False)
 keep=("PATH","LANG","LC_ALL","LD_LIBRARY_PATH","CODEX_PRIMARY_RUNTIME_ROOT","CODEX_PRIMARY_RUNTIME_BUNDLE_VERSION","CODEX_PRIMARY_RUNTIME_PYTHON")
 env={k:os.environ[k] for k in keep if k in os.environ}
 env.update({k:"1" for k in THREADS})
 env.update(HEPTA_PRIVATE_INPUT_ROOT=p["input_root"],PYTHONDONTWRITEBYTECODE="1",TMPDIR=str(out/"temporary"))
 command=[p["python_executable"]["requested_path"],"-I","-B",str(Path(__file__).resolve()),"--child",expected]
 proc=None;timed_out=False;error=None;child_code=None;child_wall_start=None
 try:
  with (out/"child_stdout.log").open("xb") as stdout,(out/"child_stderr.log").open("xb") as stderr:
   child_wall_start=time.monotonic()
   proc=subprocess.Popen(command,cwd=out,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                         close_fds=True,start_new_session=True)
   try:
    proc.wait(timeout=max(0,60-(time.monotonic()-child_wall_start)))
   except subprocess.TimeoutExpired:
    timed_out=True
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
    proc.wait(timeout=5)
   child_code=proc.returncode
 except BaseException as e:
  error={"type":type(e).__name__,"message":str(e)[:4096]}
  if proc is not None and proc.poll() is None:
   os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=5);child_code=proc.returncode
  traceback.print_exc()
 worker_result=None
 if (out/"RESULT.json").is_file():
  try:worker_result=json.loads((out/"RESULT.json").read_bytes())
  except Exception as e:error={"type":type(e).__name__,"message":"invalid worker result: "+str(e)[:4096]}
 unchanged=True
 try:load_protocol(expected)
 except Exception as e:unchanged=False;error={"type":type(e).__name__,"message":"post-run pinned source/input changed: "+str(e)[:4096]}
 files=[];total=0
 for f in sorted(out.iterdir()):
  if f.is_file():
   need(not f.is_symlink() and f.stat().st_size<=4194304,"bounded regular output")
   b=f.read_bytes();total+=len(b);files.append({"path":f.name,"bytes":len(b),"sha256":digest(b)})
 need(total+32768<=8388608,"complete execution output budget including final receipt reserve")
 counts=worker_result.get("counts",{}) if isinstance(worker_result,dict) else {}
 complete=(child_code==0 and not timed_out and error is None and unchanged and isinstance(worker_result,dict)
  and worker_result.get("qualified_only_as_this_finite_saved_H_head_readback") is True
  and counts.get("row_heads_completed")==50 and counts.get("sigmoid_completed")==50
  and counts.get("terminal_expressions_completed")==100 and counts.get("row_records_completed")==50)
 result={"schema":"hepta.head50.executor-supervisor-result.v1","physical_venue":p["venue"],
  "complete_frozen50_readback":complete,"scientific_children_started":int(proc is not None),
  "child_pid":proc.pid if proc else None,"child_exit_code":child_code,"child_wall_limit_seconds":60,
  "timed_out":timed_out,"child_stopped":proc is not None and proc.poll() is not None,
  "inputs_sources_dependencies_unchanged":unchanged,"worker_counts":counts,"error":error,
  "outputs":files,"output_bytes_before_supervisor_result":total,"automatic_retry":False,
  "Colab_or_ROG_result":False,"historical_runtime_equivalence":False,"actual_FP_all_candidate_certificate":False,
  "wall_seconds":time.monotonic()-started,"supervisor_CPU_seconds":time.process_time(),
  "child_CPU_seconds":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime}
 save(out/"EXECUTOR_SUPERVISOR_RESULT.json",result)
 print(json.dumps({"complete_frozen50_readback":complete,"child_exit_code":child_code,"timed_out":timed_out,
  "physical_venue":p["venue"],"worker_counts":counts},sort_keys=True),flush=True)
 return 0 if complete else 71
def main():
 os.umask(0o077)
 need(len(sys.argv)==3 and sys.argv[1] in ("--supervise","--child"),"exact envelope mode and protocol hash")
 mode,expected=sys.argv[1:];p=load_protocol(expected)
 if mode=="--child":return child(p,expected)
 return supervise(p,expected)
if __name__=="__main__":sys.exit(main())
