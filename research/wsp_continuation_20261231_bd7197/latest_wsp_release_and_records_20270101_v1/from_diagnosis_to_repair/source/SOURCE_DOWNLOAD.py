"""Fetch one exact public release; verify Git identities; no study/model execution."""
import time
START=time.monotonic()
import ast,hashlib,io,json,os,pathlib,resource,signal,stat,sys,tarfile,urllib.request
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/wsp-diagnosis-repair-bd719729-v1")
COMMIT="76a4b00513e4d1abb55794efd6617ce3dbd22168"
URL="https://codeload.github.com/FabSchmeiss/FromDiagnosisToRepair/tar.gz/"+COMMIT
def need(v,m):
 if not v:raise RuntimeError(m)
def alarm(*a):raise TimeoutError("60-second complete source preparation deadline")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,60)
resource.setrlimit(resource.RLIMIT_CPU,(12,13));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432));os.umask(0o077)
def bounded():need(time.monotonic()-START<60,"absolute source deadline")
def sha(b):return hashlib.sha256(b).hexdigest()
def gitblob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def create(p,b):
 bounded();p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 sync(p.parent)
payload=json.loads(sys.stdin.buffer.read(131073))
need(payload["repository"]=="FabSchmeiss/FromDiagnosisToRepair" and payload["commit"]==COMMIT,"fixed public source")
files=payload["files"];expected={r["path"]:r for r in files}
need(len(files)==len(expected)==229 and sum(r["bytes"] for r in files)==22537403,"complete expected source inventory")
for p,d in expected.items():
 q=pathlib.PurePosixPath(p)
 need(not q.is_absolute() and ".." not in q.parts and str(q)==p and d["mode"] in ("100644","100755"),"regular relative repository entries")
need(not ROOT.exists() and ROOT.parent.is_dir(),"fresh task directory")
ROOT.mkdir(mode=0o700);sync(ROOT.parent)
executed=sys.orig_argv[sys.orig_argv.index("-c")+1]
create(ROOT/"STAGING_SOURCE.py",executed.encode())
create(ROOT/"EXPECTED_GIT_SOURCE.json",(json.dumps(payload,sort_keys=True,indent=2)+"\n").encode())
t=time.monotonic()
req=urllib.request.Request(URL,headers={"User-Agent":"HeptaRuntime-Research-Replication/1"})
chunks=[];n=0
with urllib.request.urlopen(req,timeout=20) as response:
 need(response.status==200 and response.geturl()==URL,"exact HTTPS archive endpoint")
 while True:
  b=response.read(1048576)
  if not b:break
  n+=len(b);need(n<=33554432,"compressed source size cap");chunks.append(b);bounded()
archive=b"".join(chunks);download_elapsed=time.monotonic()-t
create(ROOT/"original_source.tar.gz",archive)
seen=set();observed=[];membercount=0;total=0
with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as tf:
 for member in tf:
  membercount+=1;need(membercount<=1024,"archive header cap");bounded()
  parts=pathlib.PurePosixPath(member.name).parts
  need(parts and parts[0]=="FromDiagnosisToRepair-"+COMMIT,"exact archive prefix")
  if member.isdir():continue
  need(member.isfile() and len(parts)>1 and ".." not in parts,"no links/special members")
  name="/".join(parts[1:]);need(name in expected and name not in seen,"exact unique member")
  d=expected[name];need(member.size==d["bytes"] and member.size<=4194304,"member size")
  b=tf.extractfile(member).read(d["bytes"]+1);need(len(b)==d["bytes"] and gitblob(b)==d["git_blob_sha1"],"original Git blob identity")
  total+=len(b);need(total<=22537403,"uncompressed total")
  create(ROOT/"source"/name,b);seen.add(name)
  observed.append(dict(path=name,bytes=len(b),git_blob_sha1=gitblob(b),sha256=sha(b)))
need(seen==set(expected) and total==22537403,"full tree completeness")
script=(ROOT/"source/scripts/reproduce.py").read_bytes()
need(sha(script)=="1a8864abd8ca9db8d75a5be2bddddf190bea871f08c24b4e6443f1e37246ea46","previously read author entry point")
ast.parse(script,filename="scripts/reproduce.py")
receipt=dict(schema="hepta.wsp.diagnosis-repair.source-preparation.v1",status="prepared_no_model_or_study_execution",
 repository=payload["repository"],commit=COMMIT,files=sorted(observed,key=lambda r:r["path"]),
 source_files=len(observed),source_bytes=total,archive_bytes=len(archive),archive_sha256=sha(archive),
 network_elapsed_s=download_elapsed,elapsed_before_result_fsync_s=time.monotonic()-START,
 python=sys.version,python_executable=sys.executable,model_calls=0,array_decodes=0,training_steps=0,editor_sessions_run=0,
 original_entrypoint_ast_parses=1,automatic_retry=False)
raw=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode();create(ROOT/"SOURCE_PREPARATION_RESULT.json",raw);sync(ROOT)
bounded()
print(json.dumps(dict(status=receipt["status"],source_files=len(observed),source_bytes=total,receipt=dict(path=str(ROOT/"SOURCE_PREPARATION_RESULT.json"),bytes=len(raw),sha256=sha(raw)),archive_bytes=len(archive),archive_sha256=sha(archive),network_elapsed_s=download_elapsed,elapsed_including_fsync_s=time.monotonic()-START,model_calls=0,array_decodes=0),sort_keys=True),flush=True)
