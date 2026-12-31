"""Create-only AST/byte installer. No project import, model, scheduler, or network."""
import ast,base64,hashlib,io,json,os,resource,signal,stat,sys,time,traceback,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural-image-two-action-colab-29c21622-v1")
MF="559a5e20b44ba0603fb3780d69084c76773116159f815970ced20ee0d46f0ab4"
ZIP={"bytes":403501,"sha256":"af9b9dd402b264607edf24f5396ab80078ed9eb0f57ffe8f354e81883e02218e"}
START=time.monotonic_ns();END=(False,START+75*10**9)
def hard(*a):os._exit(124)
def close():
 global END
 ss={signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ};old=signal.pthread_sigmask(signal.SIG_BLOCK,ss)
 try:
  END=(True,min(END[1],START+75*10**9,time.monotonic_ns()+15*10**9))
  for s in ss:signal.signal(s,hard)
  rem=END[1]-time.monotonic_ns()
  if rem<=0:hard()
  signal.setitimer(signal.ITIMER_REAL,rem/10**9)
 finally:signal.pthread_sigmask(signal.SIG_SETMASK,old)
def alarm(*a):close();raise TimeoutError("Installation deadline")
def need(ok,why):
 if not ok:raise ValueError(why)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def parse(raw):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,"Duplicate key");d[k]=v
  return d
 def reject(s):raise ValueError("Noninteger JSON")
 return json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
def enc(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def sync(p):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
def main():
 for s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ):signal.signal(s,alarm)
 rem=START+60*10**9-time.monotonic_ns()
 if rem<=0:alarm()
 signal.setitimer(signal.ITIMER_REAL,rem/10**9)
 resource.setrlimit(resource.RLIMIT_CPU,(30,45));resource.setrlimit(resource.RLIMIT_AS,(256<<20,)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
 cpus=os.sched_getaffinity(0);need(bool(cpus),"Affinity");os.sched_setaffinity(0,{min(cpus)})
 if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
 made=False;reserved=(0,frozenset());written={}
 def put(p,b):
  nonlocal reserved
  need(type(b) is bytes and p not in reserved[1] and len(b)<=2<<20 and reserved[0]+len(b)<=4<<20 and len(reserved[1])<72,"Nonrefunded install cap")
  reserved=(reserved[0]+len(b),reserved[1]|{p});fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  try:
   v=memoryview(b)
   while v:
    n=os.write(fd,v);need(n>0,"Full write");v=v[n:]
   os.fsync(fd)
  finally:os.close(fd)
  sync(p.parent);need(p.read_bytes()==b,"Complete readback");written[str(p.relative_to(ROOT))]=pin(b)
 try:
  raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,"Packet cap")
  packet=parse(raw);need(set(packet)=={"schema","source_manifest_sha256","source_archive","data_base64"} and packet["schema"]=="ndu.natural-image-two-action.colab.v1.install","Packet schema")
  need(packet["source_manifest_sha256"]==MF and packet["source_archive"]==ZIP,"Exact frozen pins")
  raw=base64.b64decode(packet["data_base64"],validate=True);need(pin(raw)==ZIP and len(raw)<=512<<10,"Whole source ZIP")
  members={}
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   need(len(z.namelist())==len(set(z.namelist()))<64,"Source count")
   m=z.read("SOURCE_MANIFEST.json");need(hashlib.sha256(m).hexdigest()==MF,"MF identity")
   rows=parse(m)["files"];expected={r["path"]:r for r in rows}
   need(len(expected)==len(rows) and set(z.namelist())==set(expected)|{"SOURCE_MANIFEST.json"},"Exact source names")
   total=0
   for n in z.namelist():
    p=PurePosixPath(n);i=z.getinfo(n)
    need(not p.is_absolute() and ".." not in p.parts and len(p.parts)<=12 and len(n.encode())<=256 and i.compress_type==zipfile.ZIP_STORED and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16),"Safe stored source")
    b=z.read(n);total+=len(b);need(total<=2<<20,"Expanded cap")
    if n!="SOURCE_MANIFEST.json":need(pin(b)=={k:expected[n][k] for k in ("bytes","sha256")},"Every source SHA/CRC")
    if n.endswith(".py"):ast.parse(b,filename=n)
    members[n]=b
  need(all(not p.is_symlink() for p in (ROOT.parent,*ROOT.parent.parents)),"No parent symlink")
  os.mkdir(ROOT,0o700);made=True;sync(ROOT.parent)
  source=ROOT/"source_package";os.mkdir(source,0o700);sync(ROOT)
  os.mkdir(ROOT/"upload_staging",0o700);sync(ROOT)
  for n,b in sorted(members.items()):
   p=source/n;parents=[];q=p.parent
   while q!=source:parents.append(q);q=q.parent
   for q in reversed(parents):
    if not q.exists():os.mkdir(q,0o700);sync(q.parent)
    need(q.is_dir() and not q.is_symlink(),"Source directories")
   put(p,b)
  put(ROOT/"SOURCE_ORIGINALS.zip",raw)
  need({str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()}==set(members),"Installed exact closure")
  for n,b in members.items():
   p=source/n;s=p.lstat()
   need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and not s.st_mode&0o077 and p.read_bytes()==b,"Installed whole bytes")
  result=dict(schema="ndu.natural-image-two-action.colab.v1.install-result",passed=True,source_manifest_sha256=MF,
       source_archive=ZIP,files=written,project_functions_executed=0,model_calls=0,cloud_operations=0,reservation_refunds=0)
  put(ROOT/"INSTALL_RESULT.json",enc(result));sys.stdout.write(enc(result).decode());return 0
 except BaseException as exc:
  close();failure=dict(passed=False,type=type(exc).__name__,message=str(exc)[:4096],traceback=traceback.format_exc()[-32768:],
       written=written,reserved_bytes=reserved[0],future_retry_authorized=False)
  if made:
   try:put(ROOT/"INSTALL_FAILED_PREFIX.json",enc(failure))
   except BaseException:pass
  sys.stderr.write(traceback.format_exc());return 1
 finally:close()
if __name__=="__main__":raise SystemExit(main())

