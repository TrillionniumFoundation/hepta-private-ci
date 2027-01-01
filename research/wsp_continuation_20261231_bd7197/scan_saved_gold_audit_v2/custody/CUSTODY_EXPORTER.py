"""Preserve SCAN gold audit original source and complete output bytes; no target import."""
import sys,time,signal,resource
START=time.monotonic()
def deadline(*_): raise TimeoutError("SCAN gold custody deadline")
signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline)
signal.setitimer(signal.ITIMER_REAL,35)
resource.setrlimit(resource.RLIMIT_CPU,(25,26))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import os,json,stat,hashlib,zipfile
from pathlib import Path
BASE=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-gold-audit-bd719729-v1")
ROOTS=[("history_v1",BASE),("source_and_actual_v2",BASE.with_name("wsp-weightcode-scan-gold-audit-bd719729-v2"))]
OUT=BASE.with_name("wsp-scan-gold-custody-bd719729-v2")
def need(v,m):
 if not v: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def guard(event,args):
 if event=="import" and args and str(args[0]).split(".")[0] in {"numpy","torch","scipy","hepta"}:raise PermissionError("custody only")
 if event in {"subprocess.Popen","os.system","os.fork","socket.connect","ctypes.dlopen"}:raise PermissionError("custody only")
sys.addaudithook(guard);os.umask(0o077)
raw=sys.stdin.buffer.read(65537);need(len(raw)<=65536,"bounded request")
request=json.loads(raw);need(request["schema"]=="hepta.scan.gold-custody-request.v1","request schema")
need(request["provider_terminal"]["state"]=="succeeded" and request["provider_terminal"]["exit_code"]==0,"successful original audit identity")
need(request["provider_terminal"]["output_complete"] and request["provider_terminal"]["output_durable"] and request["provider_terminal"]["terminal_publication_confirmed"],"actual original terminal")
for _,p in ROOTS:need(p.resolve()==p and p.is_dir(),"fixed no-link source roots")
need(not OUT.exists(),"single new custody namespace")
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 sync(p.parent)
def inventory():
 rows=[]
 for label,root in ROOTS:
  for base,dirs,names in os.walk(root,followlinks=False):
   dirs.sort();names.sort()
   for name in dirs:
    p=Path(base)/name;s=p.lstat();need(stat.S_ISDIR(s.st_mode) and not p.is_symlink(),"regular dirs")
   for name in names:
    p=Path(base)/name;s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"regular leaf")
    need(s.st_size<=16777216,"16MiB per file")
    rows.append({"path":str(p),"member":label+"/"+p.relative_to(root).as_posix(),"bytes":s.st_size})
    need(len(rows)<=8192 and sum(x["bytes"] for x in rows)<=134217728,"bounded file inventory")
 for d in request["extra_files"]:
  q=Path(d["path"]);need(q.resolve()==q and q.is_relative_to(Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-exposure-adam-bd719729-v1")),"fixed original prediction/result root")
  rows.append({"path":str(q),"member":d["member"],"bytes":d["bytes"]})
 return rows
def read(row):
 p=Path(row["path"]);need(p.resolve()==p,"no links")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==row["bytes"],"file type and size")
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(16777217)
  z=os.fstat(fd)
 finally:os.close(fd)
 key=lambda q:(q.st_dev,q.st_ino,q.st_size,q.st_mtime_ns,q.st_ctime_ns)
 need(key(a)==key(z) and len(b)==row["bytes"],"stable file read")
 return b
rows=inventory();need(len(rows)==49,"exact source, actual and original prediction/result count")
OUT.mkdir(mode=0o700);put(OUT/"EXPORTER.py",sys.orig_argv[sys.orig_argv.index("-c")+1].encode())
put(OUT/"REQUEST.private.json",raw)
zpath=OUT/"SCAN_GOLD_INDEPENDENT_SCORING_v2.zip"
fd=os.open(zpath,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
manifest=[]
try:
 with os.fdopen(fd,"wb",closefd=False) as f:
  with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   def add(name,b):
    i=zipfile.ZipInfo(name,date_time=(2027,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o600<<16;z.writestr(i,b)
   for row in rows:
    b=read(row);row["sha256"]=sha(b)
    add(row["member"],b);manifest.append({"path":row["member"],"bytes":len(b),"sha256":sha(b)})
   for d in request["bound_original_files"]:
    found=[r for r in rows if r["path"]==d["path"]]
    need(len(found)==1 and all(found[0][k]==d[k] for k in ("bytes","sha256")),"known original binding")
   add("custody/PROVIDER_OBSERVATIONS.public.json",wire(request))
   add("custody/MEMBER_MANIFEST.json",wire({"schema":"hepta.scan.gold-custody-members.v1","source_rows":manifest,"source_files":len(rows),"source_bytes":sum(x["bytes"] for x in rows),"non_atomic_independent_file_snapshot":True}))
  f.flush();os.fsync(f.fileno())
finally:os.close(fd)
sync(OUT)
fresh=inventory();need([{k:r[k] for k in ("path","member","bytes")} for r in rows]==fresh,"unchanged file names sizes")
for row in rows:need(sha(read(row))==row["sha256"],"original complete postcheck")
with zipfile.ZipFile(zpath) as z:
 need(len(z.infolist())==len(rows)+2 and z.testzip() is None,"archive CRC/count")
 for r in rows:need(sha(z.read(r["member"]))==r["sha256"],"all members exact")
b=zpath.read_bytes()
result={"schema":"hepta.scan.gold-custody-export-result.v1","status":"completed","archive":{"path":str(zpath),"bytes":len(b),"sha256":sha(b)},"source_files":len(rows),"source_bytes":sum(r["bytes"] for r in rows),"archive_members":len(rows)+2,"original_input_writes":0,"original_files_postchecked":len(rows),"SDK_constructed":0,"model_calls":0,"compile_VM_native_entries":0,"SQL_opened":False,"original_v1_rejection_not_retried":True,"historical_v1_failure_remains_failure":True,"non_atomic_independent_file_snapshot":True,"elapsed_before_receipt_fsync_seconds":time.monotonic()-START}
put(OUT/"EXPORT_RESULT.json",wire(result));need(time.monotonic()-START<35,"complete deadline")
print(json.dumps(result,sort_keys=True),flush=True)
