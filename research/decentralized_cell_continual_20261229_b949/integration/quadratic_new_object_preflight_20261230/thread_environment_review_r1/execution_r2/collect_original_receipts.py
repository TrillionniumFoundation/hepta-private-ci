import hashlib,json,os,stat,zipfile
from pathlib import Path
root=Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-cpu-env-20261230-r2")
out=Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-env-evidence-20261230-r2")
names=["PACKAGE_LOCK.json","requirements.lock","receipts/WHEELS_VERIFIED.json","receipts/01_pip_config.json","receipts/01_pip_config.stdout.txt","receipts/01_pip_config.stderr.txt","receipts/02_create_venv.json","receipts/02_create_venv.stdout.txt","receipts/02_create_venv.stderr.txt","receipts/03_install_locked.json","receipts/03_install_locked.stdout.txt","receipts/03_install_locked.stderr.txt","receipts/INSTALL_REPORT.json","receipts/04_pip_check.json","receipts/04_pip_check.stdout.txt","receipts/04_pip_check.stderr.txt","receipts/05_pip_inspect.json","receipts/05_pip_inspect.stdout.txt","receipts/05_pip_inspect.stderr.txt","receipts/ENVIRONMENT_FILES.json","receipts/PREPARATION_RESULT.json"]
if len(names)!=21 or len(set(names))!=21:raise ValueError("exact receipt roster required")
if root.resolve()!=root or out.parent.resolve()!=out.parent:raise ValueError("unredirected roots required")
pins={"receipts/PREPARATION_RESULT.json":"dced3b9e4e825211db0d006444bf2aad819faf9b7c6af17dbea00f325b9eafaf","receipts/ENVIRONMENT_FILES.json":"c1c71247ebfc5bd8741efc2d846af4be21bf61f3387d491d984628bd1c3b4fd1","receipts/05_pip_inspect.stdout.txt":"e4fcd077ad1c858cf0d184da40e6ce6415b421e9aa4ea0a69b251d26a9c9900f"}
ident=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
bodies=[];total=0
for name in names:
 p=root/name
 if p.resolve()!=p:raise ValueError("redirected receipt")
 fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=4*1024*1024:raise ValueError("receipt file bound")
  blocks=[];count=0
  while count<=before.st_size:
   block=os.read(fd,min(65536,before.st_size+1-count))
   if not block:break
   blocks.append(block);count+=len(block)
  raw=b"".join(blocks)
  if count!=before.st_size or ident(before)!=ident(os.fstat(fd)) or ident(before)!=ident(os.stat(p,follow_symlinks=False)):raise ValueError("receipt changed")
 finally:os.close(fd)
 digest=hashlib.sha256(raw).hexdigest()
 if name in pins and digest!=pins[name]:raise ValueError("receipt identity differs")
 total+=len(raw)
 if total>16*1024*1024:raise ValueError("receipt total exceeded")
 bodies.append((name,raw,{"path":name,"bytes":len(raw),"sha256":digest}))
index={"schema":"hepta.quadratic.environment-receipt-collection.v1","source_root":str(root),"original_count":len(bodies),"original_bytes":total,"files":[x[2] for x in bodies],"science_calls":0,"model_calls":0,"source_files_modified":False}
index_raw=(json.dumps(index,sort_keys=True,indent=2)+"\n").encode()
out.mkdir(mode=0o700)
archive=out/"ENVIRONMENT_PREPARATION_RECEIPTS.zip"
with archive.open("xb") as rawfile:
 with zipfile.ZipFile(rawfile,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,raw,_ in bodies:z.writestr(name,raw)
  z.writestr("COLLECTION_INDEX.json",index_raw)
 rawfile.flush();os.fsync(rawfile.fileno())
with (out/"COLLECTION_INDEX.json").open("xb") as f:f.write(index_raw);f.flush();os.fsync(f.fileno())
with zipfile.ZipFile(archive) as z:
 if z.testzip() is not None or len(z.infolist())!=22:raise ValueError("archive CRC/count mismatch")
 for name,raw,_ in bodies:
  if z.read(name)!=raw:raise ValueError("archive roundtrip mismatch")
data=archive.read_bytes()
if len(data)>16*1024*1024:raise ValueError("archive size exceeded")
result={"status":"EXACT_21_ORIGINALS_COLLECTED","archive":str(archive),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"members":22,"original_count":21,"original_bytes":total,"index_sha256":hashlib.sha256(index_raw).hexdigest(),"model_calls":0,"science_calls":0}
with (out/"COLLECTION_RESULT.json").open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True))
