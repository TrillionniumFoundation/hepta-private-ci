"""One teacher-exposure Adam preparation; no model or optimizer execution."""
import time
START=time.monotonic()
import ast,hashlib,json,os,pathlib,resource,signal,stat,sys
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-exposure-adam-bd719729-v1")
PUBLISHED=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-once-bd719729-v1/execution_once/outputs")
ORIGINAL=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-bd719729-v1")
RUNTIME=pathlib.Path("/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv")
def need(x,m):
 if not x:raise RuntimeError(m)
def timeout(*args):raise TimeoutError("20-second complete metadata preparation deadline")
signal.signal(signal.SIGALRM,timeout)
signal.signal(signal.SIGXCPU,timeout)
signal.setitimer(signal.ITIMER_REAL,20)
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
os.umask(0o077)
def no_science(event,args):
 if event=="import" and args and str(args[0]).split(".")[0] in {"numpy","scipy","torch","hepta","ctypes","subprocess"}:raise PermissionError("metadata only")
 if event in {"socket.connect","subprocess.Popen","os.system","os.fork","ctypes.dlopen"}:raise PermissionError("metadata only")
sys.addaudithook(no_science)
def sha(b):return hashlib.sha256(b).hexdigest()
def within():need(time.monotonic()-START<20,"absolute deadline")
def check(d):
 within();p=pathlib.Path(d["path"])
 need(p.is_absolute() and p.resolve()==p and (p.is_relative_to(ORIGINAL) or p.is_relative_to(RUNTIME) or p.is_relative_to(ROOT) or p.is_relative_to(PUBLISHED)),"fixed input roots")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  s=os.fstat(fd);need(stat.S_ISREG(s.st_mode) and s.st_size==d["bytes"] and s.st_size<=1073741824,"bounded regular input")
  total=0;hh=hashlib.sha256()
  with os.fdopen(fd,"rb",closefd=False) as f:
   while True:
    b=f.read(1048576)
    if not b:break
    total+=len(b);hh.update(b);within()
  e=os.fstat(fd)
 finally:os.close(fd)
 fields=lambda z:(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 need(fields(s)==fields(e) and total==d["bytes"] and hh.hexdigest()==d["sha256"],"complete stable frozen identity")
 return {"path":str(p),"bytes":total,"sha256":hh.hexdigest()}
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def create(p,b):
 within();p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 sync(p.parent)
raw=sys.stdin.buffer.read(524289)
need(len(raw)<=524288,"payload cap")
payload=json.loads(raw)
need(set(payload)=={"files","runtime"},"payload keys")
need(sys.version==payload["runtime"]["python"] and sys.executable==payload["runtime"]["executable"],"bound interpreter version and entry")
need(not ROOT.exists() and ROOT.parent.is_dir() and ROOT.parent.resolve()==ROOT.parent,"fresh task root")
files=payload["files"];by={r["path"]:r for r in files}
need(len(files)==11 and len(by)==11,"exact metadata inventory")
for name,r in by.items():
 p=pathlib.PurePosixPath(name)
 need(not p.is_absolute() and ".." not in p.parts and str(p)==name,"safe relative output")
 b=r["raw"].encode("utf-8");need(len(b)==r["bytes"] and sha(b)==r["sha256"],"source payload identity")
executed=sys.orig_argv[sys.orig_argv.index("-c")+1]
need(by["METADATA_STAGER.py"]["raw"]==executed,"actual stager source binding")
freeze=json.loads(by["INPUT_FREEZE.json"]["raw"])
need(freeze["schema"]=="hepta.weightcode.scan.factorial-input-freeze.v1" and len(freeze["files"])==355,"input freeze inventory")
need(len({r["path"] for r in freeze["files"]})==355,"unique input files")
observed=[check(r) for r in freeze["files"]]
need(sum(r["bytes"] for r in observed)==532712258,"bound input total")
config=json.loads(by["RUN_CONFIG.json"]["raw"])
need(config["resources"]["physical_memory_max_bytes"]==2147483648 and config["resources"]["cpu_quota_cores"]==4,"fixed future resource profile")
need(config["schema"]=="hepta.weightcode.scan.exposure-config.v1" and config["execution_admitted"] is True and config["single_dispatch_authority"]=="root","explicit exposure adapter admission")
need(config["science_key"]==config["execution_id"]=="wsp-bd719729-weightcode-scan-exposure-adam-once-v1","fixed one-shot science identity")
source_freeze=json.loads(by["SOURCE_FREEZE.json"]["raw"])
need(source_freeze["schema"]=="hepta.weightcode.scan.exposure-source-freeze.v1" and len(source_freeze["files"])==6,"six-member wrapper closure")
for d in source_freeze["files"]:
 r=by[d["relative_path"]];need(r["bytes"]==d["bytes"] and r["sha256"]==d["sha256"],"source member identity")
review=json.loads(by["FINAL_SOURCE_REVIEW.json"]["raw"])
need(review["schema"]=="hepta.weightcode.scan.exposure-source-review.v1" and review["review_pass"] is True and review["scientific_execution_admitted"] is True,"final Root review")
for name,key in (("SOURCE_FREEZE.json","source_freeze"),("INPUT_FREEZE.json","input_freeze"),("FINAL_SOURCE_REVIEW.json","final_review"),("PREPARATION_COSTS.json","preparation_costs")):
 r=by[name];need(config[key]=={"path":str(ROOT/name),"bytes":r["bytes"],"sha256":r["sha256"]},"config descriptor closure")
need(review["source_freeze_sha256"]==by["SOURCE_FREEZE.json"]["sha256"] and review["input_freeze_sha256"]==by["INPUT_FREEZE.json"]["sha256"],"review frozen identities")
need(review["independent_review_sha256"]==by["INDEPENDENT_SOURCE_REVIEW.json"]["sha256"],"independent source review identity")
mem={}
for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
 k,v=line.split(":",1);mem[k]=int(v.split()[0])*1024
affinity=sorted(os.sched_getaffinity(0))
need(len(affinity)>=4 and mem["MemAvailable"]>=2415919104,"resource readiness for selected 2GiB profile")
resource_snapshot={"available_memory_bytes":mem["MemAvailable"],"total_memory_bytes":mem["MemTotal"],"affinity_cpus":affinity,"load_average":list(os.getloadavg()),"observation_atomic":False,"reservation_claimed":False}
ROOT.mkdir(mode=0o700)
written=[];parses=0
for r in files:
 p=ROOT/r["path"];b=r["raw"].encode("utf-8");create(p,b)
 d={"path":str(p),"bytes":r["bytes"],"sha256":r["sha256"]}
 written.append(check(d))
 if r["path"].endswith(".py"):ast.parse(b,filename=str(p));parses+=1
need(parses==4,"three wrappers and this stager AST parsed")
sync(ROOT);sync(ROOT.parent)
result={"schema":"hepta.weightcode.scan.exposure-input-preparation.v1","status":"prepared_no_science",
 "files":written,"input_count":len(observed),"input_bytes":sum(x["bytes"] for x in observed),
 "input_freeze_sha256":by["INPUT_FREEZE.json"]["sha256"],
 "wrapper_source_freeze_sha256":by["SOURCE_FREEZE.json"]["sha256"],
 "runtime":{"python":sys.version,"executable":sys.executable,"numpy_imported":False,"key_file_count":92},
 "resource_snapshot":resource_snapshot,"Python_AST_parses":parses,
 "program_calls":0,"model_forwards":0,"parameter_decodes":0,"optimizer_steps":0,
 "root_future_run_admission_materialized":True,"automatic_retry":False,
 "elapsed_before_result_fsync_seconds":time.monotonic()-START}
b=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
create(ROOT/"PREPARATION_RESULT.json",b)
receipt=check({"path":str(ROOT/"PREPARATION_RESULT.json"),"bytes":len(b),"sha256":sha(b)})
within()
print(json.dumps({"status":"prepared_no_science","receipt":receipt,
 "elapsed_including_result_fsync_seconds":time.monotonic()-START,
 "input_files":len(observed),"written_files":len(written),
 "scientific_calls":0,"parameter_decodes":0,"resource_snapshot":resource_snapshot},sort_keys=True),flush=True)
