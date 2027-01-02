"""Bounded byte-only compression of complete original scientific artifacts."""
import hashlib,io,json,os,resource,signal,stat,sys,time,zipfile
from pathlib import Path
BASE="/home/qian-qi/HeptaRuntimeTasks/wsp-schur-two-field-original-consumer-bd719729-v1"
SOURCE=BASE+".delivery_shards_v1_once"
DEST=BASE+"/complete_export_once"
started=time.monotonic()
def need(ok,msg):
 if not ok: raise ValueError(msg)
def stop(sig,frame): os._exit(124)
def due(): need(time.monotonic()-started<75,"WORK_BOUND")
def desc(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def enc(x): return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def identity(s): return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
def safe(p):
 p=Path(p);need(p.is_absolute(),"ABSOLUTE")
 for q in (p,*p.parents): need(not q.is_symlink(),"SYMLINK")
 return p
def read(path,expected,cap):
 due();p=safe(path);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,"REGULAR_BOUND")
  parts=[];count=0
  while True:
   due();b=os.read(fd,65536)
   if not b:break
   count+=len(b);need(count<=cap,"READ_CAP");parts.append(b)
  raw=b"".join(parts);after=os.fstat(fd);named=p.lstat()
  need(identity(before)==identity(after)==identity(named),"READ_STABLE")
  need(desc(raw)==expected,"READ_HASH")
  return raw,list(identity(before))
 finally:os.close(fd)
def create(path,raw):
 due();fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  view=memoryview(raw)
  while view:
   due();n=os.write(fd,view);need(n>0,"WRITE_PROGRESS");view=view[n:]
  os.fsync(fd)
 finally:os.close(fd)
 raw2,_=read(path,desc(raw),32<<20);need(raw2==raw,"BYTE_READBACK")
 return desc(raw)
signal.signal(signal.SIGALRM,stop);signal.setitimer(signal.ITIMER_REAL,80)
resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.umask(0o077)
request_raw=sys.stdin.buffer.read((1<<20)+1);need(len(request_raw)<=1<<20,"INPUT_CAP");request=json.loads(request_raw)
need(set(request)=={"schema","files","external"} and request["schema"]=="hepta.schur-two-field.complete-byte-export.v1","REQUEST")
names=["SchurTwoField_PART_%02d.private.zip"%i for i in range(7)]+["CUSTODY_SUMMARY.private.json","OUTPUT_MANIFEST.private.json","RESULT.private.json"]
need(set(request["files"])==set(names),"EXACT_FILES")
contents={};observed={}
for name in names:
 need("/" not in name,"FLAT")
 raw,obs=read(SOURCE+"/"+name,request["files"][name],4<<20);contents[name]=raw;observed[name]=obs
need(sum(map(len,contents.values()))<20<<20,"TOTAL_INPUT_CAP")
external=enc(request["external"]);need(len(external)<1<<20,"EXTERNAL_CAP");contents["ROOT_EXTERNAL_OBSERVATION.json"]=external
b=io.BytesIO()
with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name in sorted(contents):
  due();info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(info,contents[name],compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
archive=b.getvalue();need(len(archive)<=20<<20,"ARCHIVE_CAP")
with zipfile.ZipFile(io.BytesIO(archive)) as z:
 need(set(z.namelist())==set(contents) and len(z.namelist())==len(contents),"ZIP_NAMES")
 for name in contents:
  due();need(z.read(name)==contents[name],"ZIP_FULL_CRC_AND_BYTES")
for name in names:
 raw,obs=read(SOURCE+"/"+name,request["files"][name],4<<20);need(obs==observed[name] and raw==contents[name],"ORIGINALS_UNCHANGED")
safe(BASE);need(not os.path.lexists(DEST),"CREATE_ONLY")
os.mkdir(DEST,0o700);parent=os.open(BASE,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);os.fsync(parent);os.close(parent)
create(DEST+"/REQUEST.json",request_raw)
result=create(DEST+"/Schur_Two_Field_704_Complete_Originals_R42.private.zip",archive)
report={"schema":"hepta.schur-two-field.complete-byte-export-result.v1","archive":{"name":"Schur_Two_Field_704_Complete_Originals_R42.private.zip",**result},"original_files":len(names),"original_bytes":sum(len(contents[n]) for n in names),"original_descriptors":request["files"],"original_stat_before_after_equal":True,"all_archive_entries_full_CRC_and_byte_equal":True,"target_or_science_calls":0,"source_outputs_modified":False,"external_observation":desc(external),"elapsed_before_report":time.monotonic()-started}
create(DEST+"/RESULT.json",enc(report));fd=os.open(DEST,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);os.fsync(fd);os.close(fd);due()
print(enc(report).decode(),end="",flush=True)
signal.setitimer(signal.ITIMER_REAL,0)
