"""Read terminal originals only. No imports from or execution of scientific source."""
import hashlib,json,os,stat,sys,zipfile
from pathlib import Path
p=json.load(sys.stdin)
root=Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-independent-rog-20261230-r3")
if root.resolve()!=root or len(p["names"])!=36 or len(set(p["names"]))!=36:raise ValueError("exact terminal roster")
rows=[];bodies=[];total=0
identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
for name in p["names"]:
 rel=Path(name)
 if rel.is_absolute() or ".." in rel.parts:raise ValueError("relative literal file")
 path=root/rel
 try:path.lstat()
 except FileNotFoundError:
  rows.append({"file":name,"present":False});continue
 if path.resolve()!=path:raise ValueError("redirected terminal original")
 fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>4<<20:raise ValueError("file bound")
  with os.fdopen(os.dup(fd),"rb") as f:raw=f.read(before.st_size+1)
  if len(raw)!=before.st_size or identity(before)!=identity(os.fstat(fd)) or identity(before)!=identity(path.lstat()):raise ValueError("terminal file changed")
 finally:os.close(fd)
 total+=len(raw)
 if total>48<<20:raise ValueError("terminal total bound")
 rows.append({"file":name,"present":True,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
 bodies.append((name,raw))
out=root/"outcome-originals-r1";out.mkdir(mode=0o700)
manifest={"schema":"hepta.quadratic.rog-terminal-originals.v1","execution_object":p["execution_object"],"source_commit":p["source_commit"],"runtime_job_id":p["job_id"],"original_files":rows,"original_bytes":total,"collection_performs_scientific_work":False}
archive=out/"SCIENTIFIC_ATTEMPT_ORIGINALS.zip"
with archive.open("xb") as f:
 with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,raw in bodies:z.writestr(name,raw)
  z.writestr("ORIGINAL_FILES_MANIFEST.json",(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode())
 f.flush();os.fsync(f.fileno())
with zipfile.ZipFile(archive) as z:
 if z.testzip() is not None or len(z.infolist())!=len(bodies)+1:raise ValueError("archive CRC/count")
raw=archive.read_bytes();result={"archive":str(archive),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"members":len(bodies)+1,"original_present":len(bodies),"literal_files":len(rows),"original_bytes":total}
with (out/"ARCHIVE_RECEIPT.json").open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps(result,sort_keys=True))
