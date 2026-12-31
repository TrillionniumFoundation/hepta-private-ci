import hashlib,io,json,os,resource,signal,stat,sys,time,traceback,urllib.parse,urllib.request,zipfile
from pathlib import Path
AUDIT=Path("/home/qian-qi/ndu-r380-sdk-native-restoration-282018-v1/AUDIT_WHEELS.json")
AUDIT_PIN={"bytes":27846,"sha256":"e1b5ccad7d79c1e7eac5242ee1b4d7f8f797511e157f33d8a1e708f2eba09856"}
SITE=Path("/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/lib/python3.14/site-packages")
ROOT=Path("/home/qian-qi/ndu-r380-sdk-native-restoration-282018-v1/RESTORE_NATIVE")
start=time.monotonic()
result={"schema":"hepta.r380.sdk-native-original-restoration.v1","passed":False,"owned_root":False,"first_error":None,"source_sha256":None,"audit_pin":AUDIT_PIN,"staged":[],"published":[],"created_directories":[],"model_calls":0,"provider_calls":0,"upgrades":0,"metadata_changes":0}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p,n):
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_size>n:raise ValueError("bounded regular input")
  with os.fdopen(os.dup(fd),"rb") as f:b=f.read(n+1)
  z=os.fstat(fd)
  if len(b)>n or any(getattr(a,k)!=getattr(z,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):raise ValueError("input changed")
  return b
 finally:os.close(fd)
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 if read(p,len(b))!=b:raise ValueError("write readback")
def record(event,**kw):
 with (ROOT/"JOURNAL.jsonl").open("ab") as f:f.write((json.dumps({"event":event,**kw},sort_keys=True)+"\n").encode());f.flush();os.fsync(f.fileno())
def metadata(C):
 for d in C["missing_distributions"]:
  for m in d["metadata"].values():
   if pin(read(m["path"],2097152))!={k:m[k] for k in ("bytes","sha256")}:raise ValueError("original metadata changed")
 for m in C["present_native"]:
  if pin(read(m["target"],m["bytes"]))!={k:m[k] for k in ("bytes","sha256")}:raise ValueError("present original native changed")
def parents(p):
 rel=p.relative_to(SITE);cur=SITE
 if not stat.S_ISDIR(cur.lstat().st_mode):raise ValueError("site directory")
 for part in rel.parts:
  cur=cur/part
  try:s=cur.lstat()
  except FileNotFoundError:
   cur.mkdir(mode=0o755);result["created_directories"].append(str(cur));s=cur.lstat()
  if not stat.S_ISDIR(s.st_mode):raise ValueError("non-directory/symlink native parent")
try:
 os.umask(0o077)
 for k,v in [(resource.RLIMIT_CPU,(120,150)),(resource.RLIMIT_AS,(1073741824,1073741824)),(resource.RLIMIT_FSIZE,(268435456,268435456)),(resource.RLIMIT_NOFILE,(128,128)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
 signal.alarm(600)
 if len(sys.argv)!=2 or pin(read(__file__,65536))["sha256"]!=sys.argv[1]:raise ValueError("reviewed source pin")
 result["source_sha256"]=sys.argv[1]
 raw=read(AUDIT,65536)
 if pin(raw)!=AUDIT_PIN:raise ValueError("audit pin")
 C=json.loads(raw)
 if C["site"]!=str(SITE) or C["missing_native_files"]!=48 or C["missing_native_bytes"]!=171503715 or C["wheel_bytes"]!=60347802:raise ValueError("reviewed scope")
 ROOT.mkdir(mode=0o700,exist_ok=False);result["owned_root"]=True
 (ROOT/"wheels").mkdir(mode=0o700);(ROOT/"staged").mkdir(mode=0o700)
 free=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
 if free<1073741824:raise ValueError("1GiB free floor")
 result["free_bytes_before"]=free
 if ROOT.stat().st_dev!=SITE.stat().st_dev:raise ValueError("same-device native publication")
 metadata(C);seen=set();plans=[]
 for d in C["missing_distributions"]:
  for f in d["native_files"]:
   rel=Path(f["relative_path"]);p=Path(f["target"])
   if rel.is_absolute() or ".." in rel.parts or p!=SITE/rel or p in seen or not 0<f["bytes"]<=134217728:raise ValueError("native source contract")
   seen.add(p)
   if p.exists() or p.is_symlink():raise FileExistsError("original target no longer absent")
  w=d["wheel"];u=urllib.parse.urlparse(w["url"])
  if u.scheme!="https" or u.hostname!="files.pythonhosted.org" or Path(w["filename"]).name!=w["filename"] or not 0<w["bytes"]<=134217728:raise ValueError("wheel contract")
  with urllib.request.urlopen(w["url"],timeout=45) as response:
   v=urllib.parse.urlparse(response.geturl())
   if v.scheme!="https" or v.hostname!="files.pythonhosted.org":raise ValueError("wheel origin")
   archive=response.read(w["bytes"]+1)
  if pin(archive)!={k:w[k] for k in ("bytes","sha256")}:raise ValueError("whole-wheel hash")
  put(ROOT/"wheels"/w["filename"],archive)
  with zipfile.ZipFile(io.BytesIO(archive)) as z:
   entries=z.infolist()
   if len(entries)>32768:raise ValueError("wheel entry cap")
   for f in d["native_files"]:
    matches=[x for x in entries if x.filename==f["relative_path"]]
    if len(matches)!=1 or matches[0].file_size!=f["bytes"]:raise ValueError("unique original member")
    info=matches[0];mode=(info.external_attr>>16)&0xffff
    if stat.S_IFMT(mode) not in (0,stat.S_IFREG) or mode&0o7000:raise ValueError("native member kind")
    permissions=mode&0o777
    if permissions not in (0o644,0o755):raise ValueError("native ordinary mode")
    with z.open(info) as stream:native=stream.read(f["bytes"]+1)
    if pin(native)!={k:f[k] for k in ("bytes","sha256")}:raise ValueError("installed RECORD hash")
    stage=ROOT/"staged"/("%03d.native"%len(plans));put(stage,native);os.chmod(stage,permissions)
    plans.append((stage,Path(f["target"]),f,permissions));result["staged"].append({"target":f["target"],"bytes":f["bytes"],"sha256":f["sha256"],"mode":permissions})
    record("staged",target=f["target"],sha256=f["sha256"])
  del archive
 if len(plans)!=48:raise ValueError("complete staging count")
 metadata(C)
 for stage,target,f,permissions in plans:
  parents(target.parent)
  if target.exists() or target.is_symlink():raise FileExistsError("target appeared before publication")
  os.link(stage,target,follow_symlinks=False)
  result["published"].append({"target":str(target),"bytes":f["bytes"],"sha256":f["sha256"],"mode":permissions})
  stage.unlink()
  fd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
  if target.stat().st_nlink!=1 or pin(read(target,f["bytes"]))!={k:f[k] for k in ("bytes","sha256")}:raise ValueError("native publication readback")
  record("published",target=str(target),sha256=f["sha256"])
 metadata(C)
 for _,target,f,_ in plans:
  if pin(read(target,f["bytes"]))!={k:f[k] for k in ("bytes","sha256")}:raise ValueError("final native readback")
 result.update(passed=True,native_files_restored=48,native_bytes_restored=171503715,all_original_metadata_and_present_native_unchanged=True)
except BaseException as e:
 result["first_error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
 signal.alarm(0);result["elapsed_seconds"]=time.monotonic()-start;result_pin=None
 if result["owned_root"]:
  try:
   b=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode();put(ROOT/"RESULT.json",b);result_pin=pin(b)
  except BaseException as e:result.update(passed=False,result_write_error={"type":type(e).__name__,"message":str(e)})
 print(json.dumps({"passed":result["passed"],"source_sha256":result["source_sha256"],"result_path":str(ROOT/"RESULT.json"),"result_pin":result_pin,"staged":len(result["staged"]),"published":len(result["published"]),"first_error":result["first_error"],"elapsed_seconds":result["elapsed_seconds"]},sort_keys=True),flush=True)
sys.exit(0 if result["passed"] and result_pin is not None else 1)
