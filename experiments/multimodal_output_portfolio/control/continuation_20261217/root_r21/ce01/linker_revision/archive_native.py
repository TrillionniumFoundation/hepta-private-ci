import os,sys,json,hashlib,stat,struct,zlib,zipfile,resource,time
from pathlib import Path
start=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(30,31))
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
os.umask(0o077)
raw=sys.stdin.buffer.read(65537)
if len(raw)>65536:raise ValueError("input bound")
cfg=json.loads(raw)
origin=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v2")
root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-failed-v3-archive-v1")
root.mkdir(mode=0o700,exist_ok=False)
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read_exact(path,expected):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or before.st_size!=expected["bytes"] or before.st_size>8388608:raise ValueError("read bound")
  parts=[];left=before.st_size+1
  while left:
   part=os.read(fd,min(left,65536))
   if not part:break
   parts.append(part);left-=len(part)
  after=os.fstat(fd);body=b"".join(parts)
  if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ValueError("changed file")
  if pin(body)!={k:expected[k] for k in ("bytes","sha256","git_blob")}:raise ValueError("file identity")
  return body
 finally:os.close(fd)
manifest_raw=read_exact(origin/"MANIFEST.json",cfg["manifest"])
manifest=json.loads(manifest_raw)
files=manifest["files"]+[dict(cfg["manifest"],path="MANIFEST.json")]
if len(files)!=129 or sum(x["bytes"] for x in files)!=21842877:raise ValueError("frozen manifest cardinality")
records=[];central=[];offset=0;seen=set()
out=root/"ORIGINALS.zip"
with out.open("xb") as stream:
 for entry in sorted(files,key=lambda x:x["path"]):
  p=entry["path"];parts=p.split("/")
  if p.startswith("/") or any(x in ("",".","..") for x in parts) or "\\" in p or p in seen:raise ValueError("path")
  seen.add(p);body=read_exact(origin/p,entry);name=p.encode("utf-8")
  compressor=zlib.compressobj(6,zlib.DEFLATED,-15,8,zlib.Z_FIXED)
  compressed=compressor.compress(body)+compressor.flush();crc=zlib.crc32(body)&0xffffffff
  header=struct.pack("<IHHHHHIIIHH",0x04034b50,20,0x800,8,0,33,crc,len(compressed),len(body),len(name),0)
  stream.write(header);stream.write(name);stream.write(compressed)
  central.append(struct.pack("<IHHHHHHIIIHHHHHII",0x02014b50,0x314,20,0x800,8,0,33,crc,len(compressed),len(body),len(name),0,0,0,0,0x81800000,offset)+name)
  records.append(dict(entry,compressed_bytes=len(compressed),crc32=format(crc,"08x"),offset=offset))
  offset+=len(header)+len(name)+len(compressed)
  if time.monotonic()-start>35:raise TimeoutError("archive wall")
 cd=b"".join(central);stream.write(cd);stream.write(struct.pack("<IHHHHIIH",0x06054b50,0,0,len(files),len(files),len(cd),offset,0));stream.flush();os.fsync(stream.fileno())
with zipfile.ZipFile(out,"r") as archive:
 if len(archive.infolist())!=129:raise ValueError("zip count")
 for entry in files:
  if pin(archive.read(entry["path"]))!={k:entry[k] for k in ("bytes","sha256","git_blob")}:raise ValueError("standard ZIP whole read")
archive_pin=pin(out.read_bytes())
receipt={"schema":"hepta.R21.CE01.second-failure-originals-archive.v1","source_job":"1a29c48897a-d253-80e2","source_manifest":cfg["manifest"],"archive":dict(archive_pin,path=str(out)),"records":records,"standard_zipfile_whole_read_verified":True,"original_count":128,"entry_count":129,"original_bytes":21811804,"new_model_calls":0,"new_test_calls":0,"new_compile_calls":0,"wall_seconds":time.monotonic()-start,"scope":"Evidence packaging only; original terminal scientific/product failure is preserved; no original file mutated."}
receipt_raw=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
with (root/"ARCHIVE_RECEIPT.json").open("xb") as stream:stream.write(receipt_raw);stream.flush();os.fsync(stream.fileno())
print(json.dumps({"root":str(root),"archive":archive_pin,"receipt":pin(receipt_raw),"entries":129,"wall_seconds":time.monotonic()-start},sort_keys=True))
