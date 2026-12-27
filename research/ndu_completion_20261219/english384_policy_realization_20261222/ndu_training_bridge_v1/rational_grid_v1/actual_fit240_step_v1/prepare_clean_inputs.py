import hashlib,json,os,resource,stat,sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
os.umask(0o077)
raw=sys.stdin.buffer.read(65537)
def need(ok,code):
 if not ok: raise ValueError(code)
def pin(x): return {"bytes":len(x),"sha256":hashlib.sha256(x).hexdigest()}
def meta(s): return [str(s.st_dev),str(s.st_ino),str(s.st_mode),str(s.st_size),str(s.st_mtime_ns),str(s.st_ctime_ns)]
need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()=="a3bfd6a85b85ef716cd522a761dbb9a07bf58450664467c3b1ccf6de1e8b7da1","fixed_copy_manifest")
b=json.loads(raw);need(b["schema"]=="hepta.FIT240.clean-input-copy.v1" and len(b["files"])==16,"fixed_16_members")
src=Path(b["source"]);dst=Path(b["destination"])
need(src.resolve(strict=True)==src and dst.parent.resolve(strict=True)==dst.parent and not dst.exists() and not dst.is_symlink(),"canonical_fresh_copy_namespace")
def read(path,expected):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==expected["bytes"] and before.st_size<=4194304,"regular_bounded_single_link")
  parts=[];size=0
  while True:
   part=os.read(fd,65536);size+=len(part);need(size<=4194304,"read_cap")
   if not part: break
   parts.append(part)
  after=os.fstat(fd);named=os.stat(path,follow_symlinks=False)
  need(meta(before)==meta(after)==meta(named),"stable_named_source")
  data=b"".join(parts);need(pin(data)==expected,"full_fixed_member_pin")
  return data,meta(after)
 finally: os.close(fd)
data={};observed={}
for name,expected in sorted(b["files"].items()):
 need(Path(name).name==name and name not in ("",".",".."),"flat_unique_member")
 data[name],observed[name]=read(src/name,expected)
freeze=json.loads(data["SOURCE_FREEZE.json"])
need(set(freeze["files"])==set(b["files"])-{"SOURCE_FREEZE.json","CAPTURE.json","WEIGHTS.json"} and all(b["files"][n]==p for n,p in freeze["files"].items()),"same_13_source_freeze")
dst.mkdir(mode=0o700);inputs=dst/"inputs";inputs.mkdir(mode=0o700)
returned={}
for name,body in sorted(data.items()):
 path=inputs/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  pos=0
  while pos<len(body):
   count=os.write(fd,body[pos:pos+65536]);need(count>0,"positive_write");pos+=count
  os.fsync(fd)
 finally: os.close(fd)
 full,newmeta=read(path,b["files"][name]);need(full==body,"entire_copy_readback")
 returned[name]={"pin":pin(full),"metadata":newmeta}
 original,oldmeta=read(src/name,b["files"][name]);need(original==body and oldmeta==observed[name],"original_unchanged")
need(set(x.name for x in inputs.iterdir())==set(b["files"]),"exact_16_clean_input_namespace")
for p in (inputs,dst,dst.parent):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try: os.fsync(fd)
 finally: os.close(fd)
print(json.dumps({"schema":"hepta.FIT240.clean-input-copy-result.v1","complete":True,"source":str(src),"destination":str(inputs),"files":returned,"original_metadata":observed,"source_or_science_changes":0,"gradient_evaluations":0,"candidate_updates":0,"old_receipts_deleted":0},sort_keys=True,separators=(",",":")),flush=True)
