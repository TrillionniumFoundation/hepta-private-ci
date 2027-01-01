"""Run original public historical-record reconstruction once; no new model experiment."""
import time
START=time.monotonic()
import contextlib,hashlib,io,json,os,pathlib,resource,runpy,signal,stat,sys
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-diagnosis-repair-bd719729-v1")
OUT=ROOT/"records_once"
def need(x,m):
 if not x:raise RuntimeError(m)
def alarm(*a):raise TimeoutError("15-second record reconstruction deadline")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,15)
resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));os.umask(0o077)
def sha(b):return hashlib.sha256(b).hexdigest()
def due():need(time.monotonic()-START<15,"record deadline")
def identity(p,n,s):
 due();p=pathlib.Path(p);need(p.resolve()==p,"canonical source");fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size==n and n<=4194304,"bounded source")
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(n+1)
  c=os.fstat(fd)
 finally:os.close(fd)
 fields=lambda q:(q.st_dev,q.st_ino,q.st_size,q.st_mtime_ns,q.st_ctime_ns)
 need(fields(a)==fields(c) and len(b)==n and sha(b)==s,"stable source identity");return b
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def create(p,b):
 need(p.parent==OUT,"fixed output");fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 sync(OUT)
prep=identity(ROOT/"SOURCE_PREPARATION_RESULT.json",56183,"db483fa5c2f194f24dd8dd8dcd436c01274e5d517fe8d94109029016684c7103")
freeze=json.loads(prep);need(freeze["source_files"]==229 and freeze["source_bytes"]==22537403 and freeze["commit"]=="76a4b00513e4d1abb55794efd6617ce3dbd22168","complete source")
need(not OUT.exists(),"one shot");OUT.mkdir(mode=0o700);sync(ROOT)
create(OUT/"INTENT.json",(json.dumps(dict(schema="hepta.wsp.diagnosis-record-intent.v1",idempotency_key="wsp-bd719729-diagnosis-repair-records-once-v1",source_commit=freeze["commit"],input_files=229,model_calls_permitted=0,editor_sessions_permitted=0,training_steps_permitted=0),sort_keys=True)+"\n").encode())
create(OUT/"RECONSTRUCTION_OWNER.py",sys.orig_argv[sys.orig_argv.index("-c")+1].encode())
for d in freeze["files"]:identity(ROOT/"source"/d["path"],d["bytes"],d["sha256"])
def guard(event,args):
 if event=="import" and args and str(args[0]).split(".")[0] in {"numpy","torch","scipy","hepta","ctypes","subprocess"}:raise PermissionError("record reconstruction stdlib only")
 if event in {"socket.connect","socket.bind","subprocess.Popen","os.system","os.fork","os.posix_spawn","ctypes.dlopen"}:raise PermissionError("no network children or native model")
 if event=="open" and args:
  path,mode,flags=args
  writing=(isinstance(mode,str) and any(c in mode for c in "wax+")) or (isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
  if writing:
   need(isinstance(path,(str,bytes,os.PathLike)),"no untracked descriptor writes")
   q=pathlib.Path(os.fsdecode(path))
   need(q.is_absolute() and q.resolve()==q and q.is_relative_to(OUT),"only private reconstruction outputs")
sys.addaudithook(guard)
sys.argv=[str(ROOT/"source/scripts/reproduce.py"),"--out",str(OUT/"tables")]
capture=io.StringIO();call_start=time.monotonic()
with contextlib.redirect_stdout(capture):
 runpy.run_path(sys.argv[0],run_name="__main__")
original_interval=time.monotonic()-call_start
printed=capture.getvalue();need(len(printed)<=4096,"bounded original stdout");create(OUT/"original_stdout.txt",printed.encode())
totals=json.loads((OUT/"tables/totals.json").read_text())
need(tuple(totals.values())==(629,147,133,581,571,146),"original expected counts")
for d in freeze["files"]:identity(ROOT/"source"/d["path"],d["bytes"],d["sha256"])
artifacts=[]
for p in sorted((OUT/"tables").iterdir()):
 need(p.is_file() and p.name in {"panel.csv","totals.json"},"exact table files")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
 b=p.read_bytes();artifacts.append(dict(path=str(p),bytes=len(b),sha256=sha(b)))
sync(OUT/"tables")
result=dict(schema="hepta.wsp.diagnosis-record-result.v1",status="historical_record_reconstruction_complete",
 source_commit=freeze["commit"],source_preparation_sha256=sha(prep),source_files_verified_before_and_after=[229,229],
 source_bytes=22537403,original_script_sha256="1a8864abd8ca9db8d75a5be2bddddf190bea871f08c24b4e6443f1e37246ea46",
 original_call_interval_s=original_interval,elapsed_before_result_fsync_s=time.monotonic()-START,
 totals=totals,artifacts=artifacts,model_calls=0,array_decodes=0,training_steps=0,editor_sessions_run=0,
 claim_scope="Public records and fixed source-checkpoint hashes reconstructed; no new WSP edits, no fresh heldout evaluation, no Hepta quality conclusion.",automatic_retry=False)
b=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode();create(OUT/"RESULT.json",b);sync(OUT);due()
print(json.dumps(dict(status=result["status"],totals=totals,result=dict(path=str(OUT/"RESULT.json"),bytes=len(b),sha256=sha(b)),elapsed_including_fsync_s=time.monotonic()-START,model_calls=0),sort_keys=True),flush=True)
