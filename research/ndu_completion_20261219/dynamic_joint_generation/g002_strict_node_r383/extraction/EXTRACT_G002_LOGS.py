"""One fixed saved-ZIP extraction. stdlib byte checks only; no science."""
import hashlib, json, os, resource, stat, sys, time, traceback, zipfile, zlib
from pathlib import Path, PurePosixPath
ZIP = Path("/home/qian-qi/ndu-r381-g001-v2-collected-review-282018-v1/ORIGINAL_PRIVATE.zip")
ZIP_PIN = (79697438, "9172d160d15923f352f13eac9b206eccd0c0cef11f76859b4b9ae3ce6a3fee8e")
META = Path("/home/qian-qi/ndu-r382-g002-h-node-metadata-282018-v1.json")
META_PIN = (418086, "d0e7fccde07db2cf059440f21fd4272ffe1850cd37454e826701bdeddbe86d25")
OUT = Path("/home/qian-qi/ndu-r382-g002-h-node-inputs-282018-v1")
PICK = {
 "science/EVENTS.000.jsonl": ("EVENTS.000.jsonl",875583,"4bfdc14bffa036e35fbdf0a1dac5d6f2f835fbdeea8739c4f12de20a17712632"),
 "science/RISK_CERTIFICATES.jsonl": ("RISK_CERTIFICATES.jsonl",868567,"e3aa1bd2a87d7509b3b34d8c8741a6919018828cecf6ddb354de5de92d972cbb"),
}
T0=time.monotonic()
R=dict(schema="hepta.g002.fixed-log-extraction.v1",status="STARTED",passed=False,
 owned=False,primary=None,cleanup=[],postcheck=[],outputs={},writes={},
 zip_hash_started=0,zip_hash_completed=0,zip_hash_bytes=0,
 member_started=0,member_completed=0,member_bytes_returned=0,
 models=0,pickle_deserializations=0,scientific_kernels=0,providers=0)
ROWS=[]
def guard():
 if time.monotonic()-T0>105: raise TimeoutError("105-second activity budget")
def pin(b): return len(b),hashlib.sha256(b).hexdigest()
def data(x):
 return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def error(e): return dict(type=type(e).__name__,message=str(e)[:2048])
def sr(s):
 return [s.st_dev,s.st_ino,s.st_size,s.st_nlink,stat.S_IMODE(s.st_mode),s.st_mtime_ns,s.st_ctime_ns]
def close(obj,scope,active=False):
 try:
  os.close(obj) if type(obj) is int else obj.close()
 except BaseException as e:
  R["cleanup"].append(dict(scope=scope,**error(e)))
  if not active: raise
def op(path,size,cap):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  s=os.fstat(fd)
  if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size!=size or size>cap:
   raise ValueError("fixed regular single-link file: "+str(path))
  return fd,sr(s)
 except BaseException:
  close(fd,"admission:"+str(path),True);raise
def small(path,size,cap):
 fd,before=op(path,size,cap);active=False
 try:
  chunks=[];left=size
  while left:
   b=os.read(fd,min(left,65536))
   if not b: raise OSError("short fixed read")
   chunks.append(b);left-=len(b)
  if os.read(fd,1) or sr(os.fstat(fd))!=before: raise OSError("input changed")
  return b"".join(chunks),before
 except BaseException: active=True;raise
 finally: close(fd,"small:"+str(path),active)
def hashzip(fd,late=False):
 R["zip_hash_started"]+=1;os.lseek(fd,0,os.SEEK_SET);h=hashlib.sha256();n=0
 while True:
  if not late: guard()
  b=os.read(fd,65536)
  if not b: break
  n+=len(b);R["zip_hash_bytes"]+=len(b);h.update(b)
  if n>ZIP_PIN[0]: raise ValueError("ZIP grew")
 result=(n,h.hexdigest())
 if result!=ZIP_PIN: raise ValueError("whole original ZIP SHA/size")
 R["zip_hash_completed"]+=1
 return result

def syncdir():
 fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);active=False
 try: os.fsync(fd)
 except BaseException: active=True;raise
 finally: close(fd,"directory",active)
def put(name,b):
 if Path(name).name!=name or name in R["writes"] or len(b)>4<<20:
  raise ValueError("create-only bounded output")
 if sum(v["bytes_written"] for v in R["writes"].values())+len(b)+(0 if name=="RESULT.json" else 131072)>4<<20:
  raise ValueError("4 MiB total output with final reserve")
 R["writes"][name]=dict(status="STARTED",bytes_written=0)
 fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);active=False
 try:
  at=0
  while at<len(b):
   n=os.write(fd,b[at:])
   if n<=0: raise OSError("short output write")
   at+=n;R["writes"][name]["bytes_written"]+=n
  os.fsync(fd)
 except BaseException: active=True;raise
 finally: close(fd,"output:"+name,active)
 syncdir();back,info=small(OUT/name,len(b),4<<20)
 if back!=b: raise OSError("whole output readback")
 R["writes"][name].update(status="COMPLETE")
 R["outputs"][name]=dict(bytes=len(b),sha256=pin(b)[1],stat=info)
def parse(b):
 def unique(pairs):
  d={}
  for k,v in pairs:
   if k in d: raise ValueError("duplicate fixed JSON key")
   d[k]=v
  return d
 def invalid(v): raise ValueError("nonfinite JSON")
 return json.loads(b,object_pairs_hook=unique,parse_constant=invalid)
def metadata(b):
 if pin(b)!=META_PIN: raise ValueError("metadata SHA")
 d=parse(b)
 if d["original_zip"]!=dict(path=str(ZIP),bytes=ZIP_PIN[0],sha256=ZIP_PIN[1]):
  raise ValueError("metadata original archive")
 files={}
 for f in d["files"]:
  raw=f["text"].encode()
  if f["name"] in files or pin(raw)!=(f["bytes"],f["sha256"]):
   raise ValueError("metadata full member pin")
  files[f["name"]]=raw
 if len(files)!=8: raise ValueError("fixed eight members")
 index=files["ARCHIVE_INDEX.json"];j=parse(index)
 expected={v["name"]:(v["bytes"],v["sha256"]) for v in j["members"]}
 if len(expected)!=len(j["members"]) or len(expected)!=133: raise ValueError("fixed index count")
 if sum(v[0] for v in expected.values())!=79648444 or j["original_bytes_without_index"]!=79648444:
  raise ValueError("complete original uncompressed total")
 expected["ARCHIVE_INDEX.json"]=pin(index)
 for name,(_,size,sha) in PICK.items():
  if expected[name]!=(size,sha): raise ValueError("selected original input")
 return expected,index
def read_members(z,expected):
 infos=z.infolist()
 if len(infos)!=134 or len({i.filename for i in infos})!=134:
  raise ValueError("complete unique134 ZIP members")
 if {i.filename for i in infos}!=set(expected): raise ValueError("exact original ZIP member set")
 if sum(i.file_size for i in infos)!=79670468: raise ValueError("complete ZIP payload size")
 for i in infos:
  guard();path=PurePosixPath(i.filename);mode=i.external_attr>>16
  if (i.is_dir() or path.is_absolute() or ".." in path.parts or "." in path.parts
      or "\\" in i.filename or str(path)!=i.filename or i.flag_bits&1
      or stat.S_IFMT(mode) not in (0,stat.S_IFREG)
      or not 0<=i.file_size<=4<<20 or i.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)):
   raise ValueError("fixed bounded regular ZIP entry")
  if i.file_size!=expected[i.filename][0]: raise ValueError("original member size")
  row=dict(name=i.filename,status="STARTED",bytes_returned=0,crc_expected=i.CRC)
  ROWS.append(row);R["member_started"]+=1
  stream=z.open(i,"r");active=False;h=hashlib.sha256();crc=0;selected=[]
  try:
   while True:
    guard();b=stream.read(65536)
    if not b: break
    row["bytes_returned"]+=len(b);R["member_bytes_returned"]+=len(b)
    if row["bytes_returned"]>i.file_size: raise ValueError("member grew")
    h.update(b);crc=zlib.crc32(b,crc)
    if i.filename in PICK: selected.append(b)
  except BaseException: active=True;raise
  finally: close(stream,"ZIP member:"+i.filename,active)
  actual=(row["bytes_returned"],h.hexdigest())
  if actual!=expected[i.filename] or crc!=i.CRC: raise ValueError("complete member SHA/CRC")
  row.update(status="VERIFIED",sha256=actual[1],crc_actual=crc)
  R["member_completed"]+=1
  if i.filename in PICK:
   name,size,sha=PICK[i.filename];raw=b"".join(selected)
   if pin(raw)!=(size,sha): raise ValueError("selected full bytes")
   put(name,raw)

def execute():
 fd=None;stream=None;z=None;source=None;meta=None;zipstat=None
 try:
  resource.setrlimit(resource.RLIMIT_CPU,(110,115))
  resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
  resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
  own=Path(__file__).resolve();size=own.lstat().st_size
  source,source_stat=small(own,size,65536)
  meta,meta_stat=small(META,META_PIN[0],1<<20)
  expected,index=metadata(meta)
  R.update(source_before=dict(path=str(own),pin=pin(source),stat=source_stat),
           metadata_before=dict(path=str(META),pin=pin(meta),stat=meta_stat))
  disk=os.statvfs(OUT.parent)
  if disk.f_bavail*disk.f_frsize<8<<20: raise OSError("8 MiB free-space precondition")
  OUT.mkdir(mode=0o700,exist_ok=False);R["owned"]=True
  put("EXTRACT_G002_LOGS.py",source)
  put("METADATA.original.json",meta)
  put("ARCHIVE_INDEX.original.json",index)
  fd,zipstat=op(ZIP,ZIP_PIN[0],96<<20)
  R["archive_before"]=dict(path=str(ZIP),pin=hashzip(fd),stat=zipstat)
  duplicate=os.dup(fd)
  try: stream=os.fdopen(duplicate,"rb",buffering=65536)
  except BaseException:
   close(duplicate,"fdopen archive duplicate",True);raise
  z=zipfile.ZipFile(stream,"r")
  read_members(z,expected)
  if R["member_completed"]!=134 or R["member_started"]!=134:
   raise ArithmeticError("complete member prefix")
  if R["member_bytes_returned"]!=79670468: raise ArithmeticError("full uncompressed bytes")
  if any(PICK[n][0] not in R["outputs"] for n in PICK): raise ArithmeticError("both full logs retained")
  R["status"]="EXTRACTED"
 except BaseException as e:
  R["status"]="FAILED";R["primary"]=dict(**error(e),traceback=traceback.format_exc()[-8192:])
 finally:
  if z is not None: close(z,"ZipFile",True)
  if stream is not None: close(stream,"archive stream",True)
  if fd is not None:
   try:
    R["archive_after"]=dict(path=str(ZIP),pin=hashzip(fd,True),stat=sr(os.fstat(fd)))
    pathstat=ZIP.lstat()
    if not stat.S_ISREG(pathstat.st_mode) or sr(pathstat)!=zipstat or sr(os.fstat(fd))!=zipstat:
     raise OSError("original ZIP descriptor/path changed")
   except BaseException as e: R["postcheck"].append(dict(scope="ZIP",**error(e)))
   finally: close(fd,"archive original descriptor",True)
  for name,path,raw,record in (
    ("source",Path(__file__).resolve(),source,R.get("source_before")),
    ("metadata",META,meta,R.get("metadata_before"))):
   if raw is not None:
    try:
     back,info=small(path,len(raw),1<<20)
     if back!=raw or info!=record["stat"]: raise OSError("complete input changed")
     R[name+"_after"]=dict(path=str(path),pin=pin(back),stat=info)
    except BaseException as e: R["postcheck"].append(dict(scope=name,**error(e)))
  if R["owned"]:
   try:
    raw=b"".join(data(row) for row in ROWS)
    if len(raw)>262144: raise ValueError("full member-ledger cap")
    put("ZIP_MEMBERS.jsonl",raw)
    for name,info in tuple(R["outputs"].items()):
     back,again=small(OUT/name,info["bytes"],4<<20)
     if pin(back)!=(info["bytes"],info["sha256"]) or again!=info["stat"]:
      raise OSError("final full retained output changed: "+name)
   except BaseException as e: R["postcheck"].append(dict(scope="retention",**error(e)))
 R["passed"]=(R["status"]=="EXTRACTED" and not R["primary"]
              and not R["cleanup"] and not R["postcheck"]
              and R["zip_hash_completed"]==2)
 R["status"]="COMPLETE_EXACT_EXTRACTION" if R["passed"] else "FAILED"
 R["elapsed_seconds"]=time.monotonic()-T0
 R["cpu_seconds"]=time.process_time()
 R["pt_members_started"]=sum(row["name"].endswith(".pt") for row in ROWS)
 R["pt_members_raw_hash_completed"]=sum(row["name"].endswith(".pt") and row["status"]=="VERIFIED" for row in ROWS)
 R["unstarted_or_failed_internal_work_not_inferred_zero"]=True
 final=None;final_error=None
 try:
  raw=data(R)
  if len(raw)>131072: raise ValueError("final receipt reserve")
  if not R["owned"]: raise OSError("no owned destination; stdout fallback only")
  put("RESULT.json",raw)
  final=R["outputs"]["RESULT.json"]
 except BaseException as e:
  final_error=error(e);R["passed"]=False
 summary=dict(schema=R["schema"],status=R["status"],passed=R["passed"],
   destination=str(OUT),owned=R["owned"],result=final,primary=R["primary"],
   cleanup=R["cleanup"],postcheck=R["postcheck"],final_error=final_error,
   members_started=R["member_started"],members_completed=R["member_completed"],
   zip_hash_started=R["zip_hash_started"],zip_hash_completed=R["zip_hash_completed"],
   outputs=R["outputs"],writes=R["writes"],scientific_kernels=0,model_calls=0)
 if not summary["passed"]: summary["status"]="FAILED"
 try:
  raw=data(summary)
  if len(raw)>65536: raise ValueError("stdout receipt cap")
  n=sys.stdout.buffer.write(raw)
  if n!=len(raw): raise OSError("short stdout receipt")
  sys.stdout.buffer.flush()
 except BaseException as e:
  try:
   sys.stderr.write(json.dumps(dict(status="FAILED_STDOUT",primary=R["primary"],
      final_error=final_error,stdout_error=error(e),members_completed=R["member_completed"]))+"\n")
   sys.stderr.flush()
  except BaseException: pass
  return 1
 return 0 if R["passed"] else 1

if __name__=="__main__":
 raise SystemExit(execute())
