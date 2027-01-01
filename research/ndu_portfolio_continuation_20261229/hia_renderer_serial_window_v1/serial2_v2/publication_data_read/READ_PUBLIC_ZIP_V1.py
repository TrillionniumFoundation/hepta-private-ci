import os,stat,hashlib,base64,json,zipfile,io,signal,resource
def alarm(*args):raise TimeoutError("PUBLIC_ZIP_DATA_ONLY_30S")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
p="/tmp/ndu-hia-serial2-retention-ca8ebade3ce1-v1/HIA_SERIAL2_PUBLIC_ORIGINALS.zip"
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd);raw=bytearray()
try:
 if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_size!=1914478:raise ValueError("DOMAIN")
 while len(raw)<=s.st_size:
  b=os.read(fd,min(65536,s.st_size+1-len(raw)))
  if not b:break
  raw.extend(b)
 a=os.fstat(fd)
 if len(raw)!=s.st_size or (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns):raise ValueError("STABILITY")
finally:os.close(fd)
raw=bytes(raw)
if hashlib.sha256(raw).hexdigest()!="6110aa19993dc68a02741b3262ef97590361d1cc3c19c4bc307ffb480bd21f58":raise ValueError("SHA")
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 if len(z.infolist())!=145 or sum(i.file_size for i in z.infolist())!=6392776:raise ValueError("COUNTS")
 manifest=z.read("RETENTION_MANIFEST.json").decode("utf-8")
chunks=[{"index":i//655360,"offset":i,"bytes":len(raw[i:i+655360]),"sha256":hashlib.sha256(raw[i:i+655360]).hexdigest(),"data_base64":base64.b64encode(raw[i:i+655360]).decode("ascii")} for i in range(0,len(raw),655360)]
print(json.dumps({"path":p,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"chunks":chunks,"original_retention_manifest":manifest},separators=(",",":")),flush=True)
