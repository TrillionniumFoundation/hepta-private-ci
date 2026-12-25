import hashlib,json,os,stat,sys,time,zipfile
from pathlib import Path,PurePosixPath
start=time.monotonic();deadline=start+60
x=json.load(sys.stdin);root=Path(x["root"]);out=Path(x["out"])
def need(v,msg):
 if not v: raise RuntimeError(msg)
def guard():
 need(time.monotonic()<deadline,"archive deadline")
def ident(s):
 return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p,pin):
 guard();need(p.resolve(strict=True)==p,"canonical input");before=p.lstat()
 need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==pin["bytes"] and before.st_size<=4194304,"regular bounded input")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,"rb") as f:
  need(ident(os.fstat(f.fileno()))==ident(before),"input open identity");raw=f.read(pin["bytes"]+1)
  need(ident(os.fstat(f.fileno()))==ident(before),"input fd unchanged")
 need(ident(p.lstat())==ident(before) and len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"input complete identity")
 guard();return raw
def save(p,obj):
 raw=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==raw,"output readback");guard()
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
need(root.resolve(strict=True)==root and out.parent.resolve(strict=True)==out.parent,"fixed roots")
manifest_raw=read(root/"OUTPUT_MANIFEST.json",x["manifest"]);mf=json.loads(manifest_raw)
need(mf["excludes_this_manifest"] is True and len(mf["files"])==498,"original full manifest")
pins=dict(mf["files"]);pins["OUTPUT_MANIFEST.json"]=x["manifest"]
need(sum(v["bytes"] for v in pins.values())==2826663,"original full bytes")
observed=set()
for directory,dirs,names in os.walk(root,followlinks=False):
 guard();need(not any((Path(directory)/n).is_symlink() for n in dirs),"no linked directory")
 observed.update((Path(directory)/n).relative_to(root).as_posix() for n in names)
need(observed==set(pins),"exact original inventory")
raws={}
for name,pin in sorted(pins.items()):
 p=PurePosixPath(name);need(not p.is_absolute() and str(p)==name and all(v not in ("",".","..") for v in p.parts),"relative member")
 raws[name]=read(root/name,pin)
out.mkdir(mode=0o700,exist_ok=False)
archive=out/"HIA_REAL_WORD_COMPLETE.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
 for name,raw in raws.items():
  guard();info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
os.chmod(archive,0o600)
with archive.open("rb") as f: os.fsync(f.fileno())
need(archive.stat().st_size<=4194304,"archive output bound")
with zipfile.ZipFile(archive,"r") as z:
 need(z.namelist()==list(raws) and len(z.infolist())==499,"archive full inventory")
 for name,raw in raws.items(): guard();need(z.read(name)==raw,"archive member full bytes")
for name,pin in sorted(pins.items()): need(read(root/name,pin)==raws[name],"original final bytes")
b=archive.read_bytes();ap={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
index=save(out/"CONTENTS.json",{"schema":"ndu.hia.actual-word.full-archive-index.v1","root":str(root),"files":pins,"member_count":499,"original_bytes":2826663})
result={"schema":"ndu.hia.actual-word.full-archive.v1","passed":True,"original_manifest":x["manifest"],"original_result":pins["RESULT.json"],"archive":ap,"contents":index,"member_count":499,"original_bytes":2826663,"all_originals_before_after_equal":True,"all_archived_bytes_equal":True,"new_model_HIA_Native_solver_calls":0,"elapsed_before_result_seconds":time.monotonic()-start}
rp=save(out/"RESULT.json",result);guard()
print(json.dumps({"passed":True,"out":str(out),"archive":ap,"result":rp,"member_count":499,"original_bytes":2826663}),flush=True)
guard()
