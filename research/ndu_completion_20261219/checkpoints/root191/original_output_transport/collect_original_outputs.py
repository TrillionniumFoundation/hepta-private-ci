"""Bounded create-only transport of already terminated immutable result files."""
import gzip, hashlib, json, os, stat, sys, time
from pathlib import Path
START=time.monotonic()
READ_CAP=64<<20
RAW_CAP=32<<20
GZIP_CAP=4<<20
IO={"opens":0,"closes":0,"read_requested":0,"read_returned":0,"writes":0,"fsyncs":0}
ROOTS={
 "rog":Path("/dev/shm/ndu-fit64-risk-four-corner-282018167c22-v1/run_v1"),
 "desktop":Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2/build_run_v2")}
def need(x,msg):
 if not x: raise ValueError(msg)
def tick():
 need(time.monotonic()-START<90,"transport deadline")
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def stamp(s):
 return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path,wanted):
 tick()
 need(path.resolve(strict=True)==path,"canonical existing file")
 before=path.lstat()
 need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==wanted["bytes"],"ordinary exact-size original")
 fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 IO["opens"]+=1
 try:
  need(stamp(os.fstat(fd))==stamp(before),"descriptor original")
  chunks=[];count=0
  while True:
   tick();ask=min(65536,wanted["bytes"]-count+1)
   need(ask>0 and IO["read_requested"]+ask<=READ_CAP,"bounded original read")
   IO["read_requested"]+=ask
   part=os.read(fd,ask);IO["read_returned"]+=len(part)
   if not part: break
   chunks.append(part);count+=len(part)
  body=b"".join(chunks)
  need(pin(body)==wanted,"whole file pin")
  need(stamp(os.fstat(fd))==stamp(before) and stamp(path.lstat())==stamp(before),"stable original identity")
 finally:
  os.close(fd);IO["closes"]+=1
 return body,stamp(before)
def main():
 raw=sys.stdin.buffer.read(65537)
 need(len(raw)<=65536 and sys.argv[1]=="--config-sha" and pin(raw)["sha256"]==sys.argv[2],"full original config")
 cfg=json.loads(raw)
 need(set(cfg)=={"host","files","source_publication"} and cfg["host"] in ROOTS,"fixed transport scope")
 base=ROOTS[cfg["host"]];out=base.parent/"outputs_transport_v1"
 need(base.resolve(strict=True)==base and not os.path.lexists(out),"create-only transport directory")
 need(type(cfg["files"]) is dict and 1<=len(cfg["files"])<=64,"finite file set")
 need(sum(p["bytes"] for p in cfg["files"].values())<=16<<20,"original byte cap")
 files={};before={}
 for name,p in sorted(cfg["files"].items()):
  rel=Path(name)
  need(not rel.is_absolute() and ".." not in rel.parts and str(rel)==name,"original relative path")
  body,meta=read(base/rel,p)
  files[name]={"bytes":p["bytes"],"sha256":p["sha256"],"utf8":body.decode("utf-8")}
  before[name]=meta
 payload=json.dumps({"schema":"hepta.original-results-utf8-transport.v1","source_root":str(base),"files":files},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")+b"\n"
 need(len(payload)<=RAW_CAP,"transport raw cap")
 compressed=gzip.compress(payload,compresslevel=6,mtime=0)
 need(len(compressed)<=GZIP_CAP,"transport gzip cap")
 os.mkdir(out,0o700)
 file=out/"ORIGINAL_OUTPUTS.json.gz"
 fd=os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600);IO["opens"]+=1
 try:
  off=0
  while off<len(compressed):
   tick();n=os.write(fd,compressed[off:]);need(n>0,"full transport write");off+=n;IO["writes"]+=1
  os.fsync(fd);IO["fsyncs"]+=1
 finally:
  os.close(fd);IO["closes"]+=1
 for d in (out,out.parent):
  fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC);IO["opens"]+=1
  try: os.fsync(fd);IO["fsyncs"]+=1
  finally: os.close(fd);IO["closes"]+=1
 actual,metadata=read(file,pin(compressed))
 need(actual==compressed,"whole compressed readback")
 after={}
 for name,p in sorted(cfg["files"].items()):
  _,after[name]=read(base/name,p)
 need(before==after and IO["opens"]==IO["closes"],"originals and descriptors preserved")
 return {"schema":"hepta.original-results-transport-receipt.v1","passed":True,"host":cfg["host"],"source_root":str(base),"source_publication":cfg["source_publication"],"source_files":cfg["files"],"source_before":before,"source_after":after,"archive":{"path":str(file),"pin":pin(compressed),"metadata":metadata},"uncompressed":pin(payload),"originals_written":0,"science_calls":0,"IO":IO,"elapsed_seconds":time.monotonic()-START}
try:
 result=main()
 print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
except BaseException as exc:
 print(json.dumps({"schema":"hepta.original-results-transport-receipt.v1","passed":False,"first_error":{"type":type(exc).__name__,"message":str(exc)},"IO":IO,"elapsed_seconds":time.monotonic()-START},sort_keys=True,separators=(",",":")),flush=True)
 sys.exit(1)
