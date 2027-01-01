"""Finalize custody of outputs already produced; no author/model rerun."""
import time
START=time.monotonic()
import csv,hashlib,io,json,os,pathlib,resource,signal,stat,sys
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-diagnosis-repair-bd719729-v1");OUT=ROOT/"records_once"
def need(v,m):
 if not v:raise RuntimeError(m)
def alarm(*a):raise TimeoutError("10-second custody deadline")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,10)
resource.setrlimit(resource.RLIMIT_CPU,(8,9));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,n,h):
 need(p.resolve()==p and time.monotonic()-START<10,"canonical bounded input")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size==n and n<=4194304,"size")
  chunks=[];total=0
  while total<n:
   b=os.read(fd,min(1048576,n-total))
   if not b:break
   chunks.append(b);total+=len(b)
  b=b"".join(chunks);c=os.fstat(fd);fields=lambda q:(q.st_dev,q.st_ino,q.st_size,q.st_mtime_ns,q.st_ctime_ns)
  need(fields(a)==fields(c) and len(b)==n and sha(b)==h,"stable identity")
 finally:os.close(fd)
 return b
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def create(name,b):
 p=OUT/name;need(p.parent==OUT,"fixed output");fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  offset=0
  while offset<len(b):offset+=os.write(fd,b[offset:])
  os.fsync(fd)
 finally:os.close(fd)
 sync(OUT)
def block(e,a):
 if e=="import" and a and str(a[0]).split(".")[0] in {"numpy","torch","scipy","hepta","ctypes","subprocess","runpy"}:raise PermissionError("no source/model rerun")
 if e in {"socket.connect","subprocess.Popen","os.system","os.fork","ctypes.dlopen"}:raise PermissionError("metadata only")
sys.addaudithook(block)
freeze=json.loads(read(ROOT/"SOURCE_PREPARATION_RESULT.json",56183,"db483fa5c2f194f24dd8dd8dcd436c01274e5d517fe8d94109029016684c7103"))
need(len(freeze["files"])==229,"source inventory")
for d in freeze["files"]:read(ROOT/"source"/d["path"],d["bytes"],d["sha256"])
read(OUT/"RECONSTRUCTION_OWNER.py",5398,"5dfc8c1fa09dcf5240fd65c0367428642117c1bdbf6c268cea60781087b5af0a")
expected=[("tables/totals.json",152,"98635d66c65e890fc3c8c33d77369182844dc408c27f0df4b46b74bdd7844649"),("tables/panel.csv",1874,"f28c173120623a9f1e2b16b6e003e507926e9a9d1877cda93893fe43f71a2b17")]
artifacts=[]
for name,n,h in expected:
 read(OUT/name,n,h);artifacts.append(dict(path=str(OUT/name),bytes=n,sha256=h))
 fd=os.open(OUT/name,os.O_RDONLY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
totals=json.loads(read(OUT/"tables/totals.json",152,expected[0][2]))
need(totals==dict(sessions=629,accepted=147,heldout=133,evaluated_changes=581,output_only_evaluations=571,output_only_accepted=146),"six totals")
rows=list(csv.DictReader(io.StringIO(read(OUT/"tables/panel.csv",1874,expected[1][2]).decode())))
groups={r["group"] for r in rows}
for g in groups:need([sum(int(r[k]) for r in rows if r["group"]==g) for k in ("sessions","accepted","heldout")]==[629,147,133],"each partition totals")
need((OUT/"original_stdout.txt").stat().st_size==0,"retain failed diagnostic artifact")
result=dict(schema="hepta.wsp.diagnosis-record-recovery.v1",status="existing_outputs_verified_and_fsynced_original_owner_remains_failed",original_job_id="1a2d0c0f455-5600-29d",original_authoritative_exit_code=1,
 original_failure="Owner fdopen(int fd) rejected by its own overly strict audit guard after runpy returned. Author tables were already written.",
 author_program_reexecutions=0,new_editor_sessions=0,model_calls=0,array_decodes=0,training_steps=0,
 source_files_verified=229,source_bytes=22537403,totals=totals,panel_rows=len(rows),panel_groups=len(groups),artifacts=artifacts,
 original_program_call_interval_available=False,original_owner_success_claimed=False,fresh_WSP_replication_claimed=False,
 original_failure_preserved=True,elapsed_before_receipt_fsync_s=time.monotonic()-START)
create("RECOVERY_SOURCE.py",sys.orig_argv[sys.orig_argv.index("-c")+1].encode())
b=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode();create("RESULT_RECOVERED.json",b);sync(OUT/"tables");sync(OUT)
need(time.monotonic()-START<10,"deadline")
print(json.dumps(dict(status=result["status"],receipt=dict(path=str(OUT/"RESULT_RECOVERED.json"),bytes=len(b),sha256=sha(b)),totals=totals,elapsed_including_fsync_s=time.monotonic()-START,author_program_reexecutions=0),sort_keys=True),flush=True)
