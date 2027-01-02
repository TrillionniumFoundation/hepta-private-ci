"""Create-only source-byte stage. No optimizer, SDK, fixture or target calls."""
import ast,hashlib,io,json,os,resource,signal,stat,sys,time,zipfile
START=time.monotonic()
ROOT="/home/qian-qi/HeptaRuntimeTasks/wsp-original379-qualification-bd719729-v1"
PARENT="/home/qian-qi/HeptaRuntimeTasks"
NAME="wsp-original379-qualification-bd719729-v1"
EVIDENCE=NAME+".source_stage_once"
KEY="wsp-bd719729-original379-fixed21-source-stage-v1"
ZIP=ROOT+".source.zip"
ZIP_BYTES=237573
ZIP_SHA="85d3670e20c6996a1ecc0e4369f8cc8ff17195a5cf0b019cc0b580ce31389f1e"
FREEZE_SHA="ecb75da9bcb91e372aefa3644b914a1b5a03c0a4361ab8db3c43afc181994ce7"
MANIFEST_SHA="2ca0c28fea941eb4bef2c9a1c091a0fa39846be994660f0a765fb9df1f2bc8c9"
PYTHON="/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
PYTHON_BYTES=8020928
PYTHON_SHA="e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"
FDS={};PFD=None;EFD=None;lines=0;log_bytes=0
counts={"write_attempts":0,"write_returned":0,"planned_write_bytes":0,"completed_write_bytes":0,"file_fsync_returned":0,"directory_fsync_returned":0,"AST_parses":0}
def need(v,code):
 if not v:raise ValueError(code)
def due():
 need(time.monotonic()-START<85,"SOURCE_STAGE_WORK_DEADLINE")
def stop(signum,frame):
 os._exit(124 if signum==signal.SIGALRM else 152 if signum==signal.SIGXCPU else 143)
for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM):signal.signal(sig,stop)
signal.setitimer(signal.ITIMER_REAL,85)
resource.setrlimit(resource.RLIMIT_CPU,(12,14))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.umask(0o077)
def identity(s):
 return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def allwrite(fd,data):
 v=memoryview(data)
 while v:
  due();n=os.write(fd,v);need(n>0,"ZERO_WRITE");v=v[n:]
def wire(x):
 return(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def emit(event,**kw):
 global lines,log_bytes
 b=wire({"event":event,"elapsed_prefix_seconds":time.monotonic()-START,**kw})
 need(len(b)<=2048 and lines<64 and log_bytes+len(b)<=65536,"LOG_CAP")
 lines+=1;log_bytes+=len(b);allwrite(1,b)
def read_exact(name,size,digest,dir_fd=None,collect=True,one_link=False):
 due();need(type(size) is int and 0<=size<=134217728,"READ_EXTENT")
 fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=dir_fd)
 try:
  a=os.fstat(fd);n=os.stat(name,dir_fd=dir_fd,follow_symlinks=False)
  need(stat.S_ISREG(a.st_mode) and stat.S_ISREG(n.st_mode) and identity(a)==identity(n) and a.st_size==size,"READ_IDENTITY")
  need(not one_link or a.st_nlink==1,"SOURCE_HARDLINK")
  h=hashlib.sha256();pieces=[];total=0
  while total<size:
   due();b=os.read(fd,min(65536,size-total));need(bool(b),"EARLY_EOF");h.update(b);total+=len(b)
   if collect:pieces.append(b)
  need(os.read(fd,1)==b"","TRAILING_BYTES")
  z=os.fstat(fd);nz=os.stat(name,dir_fd=dir_fd,follow_symlinks=False)
  need(identity(a)==identity(z)==identity(nz) and h.hexdigest()==digest,"STABLE_FULL_SHA")
  return b"".join(pieces) if collect else None
 finally:os.close(fd)
def create_file(parent,name,data):
 due();need(type(data) is bytes and len(data)<=2097152 and "/" not in name,"WRITE_BOUND")
 counts["write_attempts"]+=1;counts["planned_write_bytes"]+=len(data)
 fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
 try:
  s=os.fstat(fd);need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"NEW_REGULAR_FILE")
  allwrite(fd,data);os.fsync(fd);counts["file_fsync_returned"]+=1
 finally:os.close(fd)
 read_exact(name,len(data),hashlib.sha256(data).hexdigest(),parent,collect=False,one_link=True)
 counts["write_returned"]+=1;counts["completed_write_bytes"]+=len(data)
 return{"name":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def close_all():
 for fd in list(FDS.values())[::-1]:
  try:os.close(fd)
  except OSError:pass
 FDS.clear()
 for fd in (EFD,PFD):
  if fd is not None:
   try:os.close(fd)
   except OSError:pass
def main():
 global PFD,EFD
 need(sys.executable==PYTHON and os.path.realpath(PYTHON)==PYTHON,"PINNED_PYTHON")
 read_exact(PYTHON,PYTHON_BYTES,PYTHON_SHA,collect=False)
 need(os.path.realpath(PARENT)==PARENT and os.path.realpath(ZIP)==ZIP,"CANONICAL_INPUT_PARENT")
 cg=[x[3:] for x in open("/proc/self/cgroup",encoding="utf-8").read().splitlines() if x.startswith("0::")]
 need(len(cg)==1,"ONE_CGROUP")
 cp="/sys/fs/cgroup/"+cg[0].lstrip("/")
 with open(cp+"/cpu.max",encoding="ascii") as f:cpu=f.read().split()
 with open(cp+"/memory.max",encoding="ascii") as f:mem=f.read().strip()
 need(len(cpu)==2 and cpu[0]!="max" and 0<int(cpu[0])<=int(cpu[1]),"ONE_CPU")
 need(mem!="max" and 0<int(mem)<=268435456 and os.getpriority(os.PRIO_PROCESS,0)>=15,"MEMORY_NICE")
 raw=read_exact(ZIP,ZIP_BYTES,ZIP_SHA)
 emit("zip_read",bytes=len(raw),sha256=ZIP_SHA)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  infos=z.infolist();names=[i.filename for i in infos]
  need(len(infos)==50 and len(set(names))==50,"EXACT_50_UNIQUE_MEMBERS")
  total=0;content={}
  for i in infos:
   n=i.filename
   need(n and not n.startswith("/") and "\\" not in n and all(p not in ("",".","..") for p in n.split("/")) and len(n)<=240,"SAFE_RELATIVE_MEMBER")
   need(i.create_system==3 and i.external_attr>>16==(stat.S_IFREG|0o600) and not(i.flag_bits&1) and i.compress_type==zipfile.ZIP_DEFLATED,"REGULAR0600_ZIP")
   need(0<=i.file_size<=1048576,"MEMBER_CAP");total+=i.file_size
   need(total<=1183590,"UNCOMPRESSED_CAP")
   content[n]=z.read(i);need(len(content[n])==i.file_size,"ZIP_EXTENT")
  need(total==1183590 and z.testzip() is None,"ALL_CRC")
 manifest_raw=content["MANIFEST.json"]
 need(hashlib.sha256(manifest_raw).hexdigest()==MANIFEST_SHA,"PINNED_MANIFEST")
 manifest=json.loads(manifest_raw);rows=manifest["content_files"]
 need(manifest["content_count"]==49 and manifest["total_files_with_manifest"]==50 and len(rows)==49,"MANIFEST_COUNTS")
 expected={r["path"]:r for r in rows}
 need(len(expected)==49 and set(content)==set(expected)|{"MANIFEST.json"},"MEMBER_CLOSURE")
 for n,r in expected.items():
  b=content[n];need(type(r["bytes"]) is int and len(b)==r["bytes"] and hashlib.sha256(b).hexdigest()==r["sha256"],"MEMBER_BYTES_SHA")
 freeze_raw=content["SOURCE_FREEZE.json"]
 need(hashlib.sha256(freeze_raw).hexdigest()==FREEZE_SHA,"PINNED_FREEZE")
 freeze=json.loads(freeze_raw)
 need(freeze["schema"]=="hepta.original379-fixed21.source-freeze.v1" and freeze["revision"]==1 and freeze["source_package_id"]==NAME and freeze["scientific_execution_admitted"] is False and freeze["generation_execution_admitted"] is False and freeze["file_count"]==48 and len(freeze["files"])==48,"SOURCE_ONLY_FREEZE")
 need({r["path"] for r in freeze["files"]}==set(content)-{"MANIFEST.json","SOURCE_FREEZE.json"},"FREEZE_CLOSURE")
 for r in freeze["files"]:
  need(r=={k:expected[r["path"]][k] for k in r},"FREEZE_MANIFEST_AGREE")
 python_sources=sorted(n for n in content if n.startswith("source/") and n.endswith(".py"))
 need(len(python_sources)==11,"EXACT_ELEVEN_SOURCE_AST_FILES")
 for n in python_sources:
  ast.parse(content[n].decode("utf-8"),filename=n);counts["AST_parses"]+=1
 emit("prewrite_verified",members=50,bytes=total,AST=counts["AST_parses"],target_calls=0)
 PFD=os.open(PARENT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 for n in (NAME,EVIDENCE):
  try:os.stat(n,dir_fd=PFD,follow_symlinks=False)
  except FileNotFoundError:pass
  else:raise ValueError("CREATE_ONLY_NAMESPACE_ALREADY_EXISTS")
 os.mkdir(EVIDENCE,0o700,dir_fd=PFD)
 EFD=os.open(EVIDENCE,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=PFD)
 create_file(EFD,"INTENT.json",wire({"schema":"hepta.original379-fixed21.source-stage-intent.v1","key":KEY,"source_root":ROOT,"zip":{"path":ZIP,"bytes":ZIP_BYTES,"sha256":ZIP_SHA},"freeze_sha256":FREEZE_SHA,"files":50,"target_calls":0,"generation_calls":0,"automatic_retry":False,"provider_seconds":90,"CPU":[12,14],"AS_bytes":268435456}))
 os.fsync(EFD);counts["directory_fsync_returned"]+=1;os.fsync(PFD);counts["directory_fsync_returned"]+=1
 os.mkdir(NAME,0o700,dir_fd=PFD)
 FDS[""]=os.open(NAME,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=PFD)
 dirs=set()
 for n in names:
  bits=n.split("/")
  for i in range(1,len(bits)):dirs.add("/".join(bits[:i]))
 for d in sorted(dirs,key=lambda x:(x.count("/"),x)):
  p,_,leaf=d.rpartition("/");os.mkdir(leaf,0o700,dir_fd=FDS[p])
  FDS[d]=os.open(leaf,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=FDS[p])
 for n in sorted(content):
  p,_,leaf=n.rpartition("/");create_file(FDS[p],leaf,content[n])
 emit("all_files_written",members=50,counts=dict(counts),directory_durability_pending=True)
 for d in sorted(FDS,key=lambda x:(x.count("/"),x),reverse=True):
  due();os.fsync(FDS[d]);counts["directory_fsync_returned"]+=1
 os.fsync(PFD);counts["directory_fsync_returned"]+=1
 expected_paths=set(content)|dirs
 for d,fd in FDS.items():
  prefix=d+"/" if d else ""
  children={n[len(prefix):].split("/")[0] for n in expected_paths if n.startswith(prefix) and n!=d}
  need(set(os.listdir(fd))==children,"EXACT_DIRECTORY_INVENTORY")
  p,_,leaf=d.rpartition("/")
  named=os.stat(leaf,dir_fd=FDS[p],follow_symlinks=False) if d else os.stat(NAME,dir_fd=PFD,follow_symlinks=False)
  need(stat.S_ISDIR(named.st_mode) and identity(named)==identity(os.fstat(fd)),"DIRECTORY_FD_NAME")
 for n,b in content.items():
  p,_,leaf=n.rpartition("/");read_exact(leaf,len(b),hashlib.sha256(b).hexdigest(),FDS[p],collect=False,one_link=True)
 read_exact(PYTHON,PYTHON_BYTES,PYTHON_SHA,collect=False)
 read_exact(ZIP,ZIP_BYTES,ZIP_SHA,collect=False)
 due()
 result={"schema":"hepta.original379-fixed21.source-stage-result.v1","key":KEY,"status":"source_bytes_materialized","source_root":ROOT,"source_freeze_sha256":FREEZE_SHA,"files":50,"source_bytes":1183590,"AST_parses":11,"full_CRC_SHA_readback":True,"source_directory_fsync_completed":True,"runtime_zip_posthash_unchanged":True,"counts_prefix_before_result":dict(counts),"elapsed_prefix_before_result_fsync":time.monotonic()-START,"actual_cgroup":{"path":cp,"cpu_max":cpu,"memory_max":mem},"generation_calls":0,"Core_verifier_calls":0,"compiler_calls":0,"SDK_calls":0,"VM_calls":0,"native_calls":0,"scientific_execution_admitted":False,"external_exit0_complete_durable_terminal_required":True}
 receipt=create_file(EFD,"RESULT.json",wire(result))
 os.fsync(EFD);counts["directory_fsync_returned"]+=1
 os.fsync(PFD);counts["directory_fsync_returned"]+=1
 due();emit("completed_source_stage",receipt=receipt,counts=dict(counts),generation_calls=0,target_calls=0)
if __name__=="__main__":
 try:main()
 except BaseException as exc:
  error={"schema":"hepta.original379-fixed21.source-stage-failure.v1","key":KEY,"type":type(exc).__name__,"message":str(exc)[:256],"counts_prefix":dict(counts),"generation_calls":0,"target_calls":0,"partial_source_preserved":True,"automatic_retry":False}
  try:
   if EFD is not None and time.monotonic()-START<85:
    create_file(EFD,"FAILURE.json",wire(error));os.fsync(EFD)
   os.write(2,wire(error)[:2048])
  finally:close_all()
  raise SystemExit(1)
 else:close_all()
