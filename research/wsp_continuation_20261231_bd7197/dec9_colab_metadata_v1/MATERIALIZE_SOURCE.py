import hashlib,json,os,resource,signal,stat,sys,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-diagnosis-repair-colab-metadata-bd719729-v1")
EXPECTED_PAYLOAD_SHA256="fb674ce3f787ef4d427b44ee1e1c79c5e49360d930e0661a2c635c747e254cdd"
def stop(s,f):raise TimeoutError("metadata materializer deadline")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576 or hashlib.sha256(raw).hexdigest()!=EXPECTED_PAYLOAD_SHA256:raise ValueError("payload identity")
p=json.loads(raw)
expected=["source/metadata_source.py","PROTOCOL_ZH.md","NORMAL_ROUTE_REQUESTS.json","INPUT_ORIGIN.json","SOURCE_FREEZE.json","SOURCE_SELF_REVIEW.json"]
if p["schema"]!="hepta.dec9.cloud-metadata-materialization.v1" or p["root"]!=str(ROOT):raise ValueError("task identity")
if [x["path"] for x in p["files"]]!=expected:raise ValueError("exact file set")
for x in p["files"]:
 b=x["content"].encode("utf-8")
 if len(b)!=x["bytes"] or hashlib.sha256(b).hexdigest()!=x["sha256"]:raise ValueError("source identity")
 if x["path"].endswith(".py"):compile(x["content"],x["path"],"exec")
ROOT.mkdir(mode=0o700,exist_ok=False)
(ROOT/"source").mkdir(mode=0o700)
def write_new(path,b):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 if path.read_bytes()!=b:raise ValueError("readback mismatch")
write_new(ROOT/"MATERIALIZATION_INTENT.json",(json.dumps({"schema":"hepta.dec9.cloud-metadata-materialization-intent.v1","payload_sha256":EXPECTED_PAYLOAD_SHA256,"files":[{k:x[k] for k in ("path","bytes","sha256")} for x in p["files"]],"model_execution_admitted":False},sort_keys=True,indent=2)+"\n").encode())
for x in p["files"]:write_new(ROOT/x["path"],x["content"].encode("utf-8"))
for d in (ROOT/"source",ROOT):
 fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
receipt={"schema":"hepta.dec9.cloud-metadata-materialization-receipt.v1","status":"completed_materialization","payload_sha256":EXPECTED_PAYLOAD_SHA256,"files":[{k:x[k] for k in ("path","bytes","sha256")} for x in p["files"]],"files_written_readback":6,"compile_only":1,"target_source_imports":0,"model_calls":0,"cloud_plan_calls":0,"cloud_execute_calls":0,"elapsed_before_receipt_fsync_s":time.monotonic()-START}
write_new(ROOT/"MATERIALIZATION_RECEIPT.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
if time.monotonic()-START>30:raise TimeoutError("materialization success deadline")
print(json.dumps(receipt,sort_keys=True),flush=True)
signal.setitimer(signal.ITIMER_REAL,0)
