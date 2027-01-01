import base64,hashlib,json,os,resource,signal,stat,sys,time
START=time.monotonic()
def alarm(*args): raise TimeoutError("DATA_READ_30_SECONDS")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
def version(s): return [str(s.st_dev),str(s.st_ino),str(s.st_size),str(s.st_mtime_ns),str(s.st_ctime_ns)]
p,mode=sys.argv[1:3]; cap=int(sys.argv[3]);fd=None;first=None
try:
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);before=os.fstat(fd)
 if not stat.S_ISREG(before.st_mode) or before.st_uid!=os.getuid() or not 0<=before.st_size<=cap: raise ValueError("OWNED_REGULAR_CAP")
 if mode=="info":
  digest=hashlib.sha256();count=0
  while True:
   b=os.read(fd,65536)
   if not b:break
   count+=len(b)
   if count>cap:raise ValueError("READ_CAP")
   digest.update(b)
  if count!=before.st_size:raise ValueError("SIZE_CHANGED")
  result={"path":p,"bytes":count,"sha256":digest.hexdigest(),"version":version(before)}
 elif mode=="chunk":
  expected=json.loads(sys.argv[4]);offset=int(sys.argv[5]);limit=int(sys.argv[6])
  if version(before)!=expected or not 0<=offset<=before.st_size or not 1<=limit<=65536:raise ValueError("VERSION_OR_RANGE")
  os.lseek(fd,offset,os.SEEK_SET);data=bytearray();wanted=min(limit,before.st_size-offset)
  while len(data)<wanted:
   b=os.read(fd,wanted-len(data))
   if not b:raise ValueError("SHORT_READ")
   data.extend(b)
  data=bytes(data);result={"offset":offset,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"data_base64":base64.b64encode(data).decode(),"version":expected,"total_bytes":before.st_size,"eof":offset+len(data)==before.st_size}
 else:raise ValueError("READ_MODE")
 if version(os.fstat(fd))!=version(before):raise ValueError("STAT_CHANGED")
except BaseException as e:first=(e,e.__traceback__)
finally:
 if fd is not None:
  try:os.close(fd)
  except BaseException as e:
   if first is None:first=(e,e.__traceback__)
if first:raise first[0].with_traceback(first[1])
print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
