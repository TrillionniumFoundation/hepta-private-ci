"""Create-only source materialization and AST/compile only. Never import candidate modules."""
import ast,hashlib,json,os,stat,sys,traceback,zipfile
from pathlib import Path
def blob(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read(p,cap):
 p=Path(p)
 if not p.is_absolute() or any(v.is_symlink() for v in (p,*p.parents)):raise ValueError("Nonsymlink absolute file")
 with p.open("rb") as f:
  a=os.fstat(f.fileno());raw=f.read(cap+1);b=os.fstat(f.fileno())
  if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or len(raw)!=a.st_size or len(raw)>cap:raise ValueError("Bounded original")
  if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns):raise ValueError("Changed original")
 return raw
def write(p,raw):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  v=memoryview(raw)
  while v:
   n=os.write(fd,v)
   if not 0<n<=len(v):raise OSError("Nonprogressing metadata write")
   v=v[n:]
  os.fsync(fd)
 finally:os.close(fd)
 if read(p,len(raw))!=raw:raise OSError("Complete metadata readback")
 return blob(raw)
def main():
 if len(sys.argv)!=4:raise ValueError("packet, SHA, owned root")
 packet_path,pin,root_path=sys.argv[1:];raw=read(packet_path,262144)
 if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("Actual source packet")
 p=json.loads(raw);root=Path(root_path)
 if p["owned_root"]!=root_path or not root.is_absolute() or root.resolve()!=root:raise ValueError("Owned output root")
 if root.exists():raise FileExistsError("Original owned root exists; no overwrite or implicit retry")
 files=p["source_files"];mf_raw=files["SOURCE_MANIFEST.json"].encode();mf=json.loads(mf_raw)
 if hashlib.sha256(mf_raw).hexdigest()!=p["source_manifest_sha256"]:raise ValueError("Frozen manifest")
 if set(files)!=set(mf["members"])|{"SOURCE_MANIFEST.json"}:raise ValueError("Exact source closure")
 for name,rec in mf["members"].items():
  if "/" in name or "\\" in name or name.startswith(".") or blob(files[name].encode())!=rec:raise ValueError("Source member")
 root.mkdir(mode=0o700);failure=None
 try:
  (root/"frozen_source").mkdir(mode=0o700)
  write(root/"SOURCE_PACKET.original.json",raw)
  materialized={};ast_rows=[]
  for name,text in sorted(files.items()):
   dest=root/"frozen_source"/name;word=text.encode();materialized[name]=write(dest,word)
   if name.endswith(".py"):
    node=ast.parse(word,filename=str(dest));compile(node,str(dest),"exec",dont_inherit=True)
    ast_rows.append({"name":name,"bytes":len(word),"sha256":hashlib.sha256(word).hexdigest(),"AST_compile_only":True})
  for name,text in sorted(p["metadata_files"].items()):
   if "/" in name or "\\" in name or name.startswith("."):raise ValueError("Metadata name")
   write(root/name,text.encode())
  result={"schema":"natural400.range-static-materialization.v1","passed":True,
      "packet":blob(raw),"source_manifest_sha256":p["source_manifest_sha256"],
      "source_members":materialized,"AST_compile_only":ast_rows,"candidate_imports":0,
      "installations":0,"network_calls":0,"codec_calls":0,"model_calls":0}
  write(root/"STATIC_RESULT.json",canonical(result))
 except BaseException as exc:
  failure=exc
  try:write(root/"STATIC_FAILURE.json",canonical({"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}))
  except BaseException as other:exc.add_note("Additional static error retention: "+repr(other))
 members={}
 for f in sorted(root.rglob("*")):
  if f.is_symlink():raise ValueError("No static symlink")
  if f.is_file():members[f.relative_to(root).as_posix()]=blob(read(f,262144))
 write(root/"STATIC_FILE_MANIFEST.json",canonical({"members":members,"source_only":True}))
 members["STATIC_FILE_MANIFEST.json"]=blob(read(root/"STATIC_FILE_MANIFEST.json",262144))
 target=Path(str(root)+".static.original.zip")
 with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name in sorted(members):z.writestr(name,read(root/name,262144))
 with zipfile.ZipFile(target) as z:
  if set(z.namelist())!=set(members) or len(z.infolist())!=len(members):raise ValueError("Static ZIP members")
  for name,rec in members.items():
   if blob(z.read(name))!=rec:raise ValueError("Static full ZIP SHA/CRC/EOF")
 receipt={"path":str(target),**blob(read(target,1048576)),"members":len(members),"all_member_SHA_CRC_EOF":True}
 write(root/"STATIC_ARCHIVE_RECEIPT.json",canonical(receipt))
 if failure is not None:raise failure
 print(json.dumps({"source_manifest_sha256":p["source_manifest_sha256"],"source_files":len(files),
   "AST_files":len(ast_rows),"source_only":True,"candidate_imports":0,"installations":0,"archive":receipt},sort_keys=True))
if __name__=="__main__":main()
