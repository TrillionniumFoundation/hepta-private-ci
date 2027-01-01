import os,sys,stat,hashlib,base64,json,resource,signal
def stop(*args): raise TimeoutError("DATA_READ_10_SECONDS")
signal.signal(signal.SIGALRM,stop);signal.setitimer(signal.ITIMER_REAL,10)
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
p,offset,cap,take=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])
if not 0<=offset<=cap<=4<<20 or not 0<=take<=65536:raise ValueError("BOUNDED_READ_ARGUMENTS")
fd,first,data=None,None,bytearray()
try:
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd)
 if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or not 0<=s.st_size<=cap:raise ValueError("OWNED_REGULAR_CAP")
 while len(data)<=cap:
  b=os.read(fd,min(65536,cap+1-len(data)))
  if not b:break
  data.extend(b)
 if len(data)!=s.st_size or len(data)>cap or offset>len(data):raise ValueError("FILE_CHANGED_OR_OFFSET")
except BaseException as e:first=(e,e.__traceback__)
finally:
 if fd is not None:
  try:os.close(fd)
  except BaseException as e:
   if first is None:first=(e,e.__traceback__)
if first is not None:raise first[0].with_traceback(first[1])
b=bytes(data);part=b[offset:offset+take]
print(json.dumps({"path":p,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),"offset":offset,"chunk_bytes":len(part),"chunk_sha256":hashlib.sha256(part).hexdigest(),"next_offset":offset+len(part),"data_base64":base64.b64encode(part).decode("ascii")},sort_keys=True,separators=(",",":")))
