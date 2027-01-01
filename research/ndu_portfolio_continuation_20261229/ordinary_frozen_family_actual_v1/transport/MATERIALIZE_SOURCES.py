import os,json,hashlib,resource
from pathlib import Path,PurePosixPath
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CPU,(15,15));resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152));os.umask(0o077)
base=Path("/tmp/ndu-ordinary-family6-preparation-ca8ebade3ce1-v1")
def ident(data):
 return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
def put(path,data):
 path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);first=None
 try:
  v=memoryview(data)
  while v:
   n=os.write(fd,v)
   if n<=0: raise OSError("SHORT_WRITE")
   v=v[n:]
  os.fsync(fd)
 except BaseException as e: first=(e,e.__traceback__)
 finally:
  try: os.close(fd)
  except BaseException as e:
   if first is None: first=(e,e.__traceback__)
 if first: raise first[0].with_traceback(first[1])
 if path.read_bytes()!=data: raise ValueError("EXACT_READBACK")
m=json.loads((base/"TRANSFER_MANIFEST_V1.json").read_bytes())
parts=[]
for r in m["chunks"]:
 p=base/"transfer_parts"/r["name"]
 if p.is_symlink() or not p.is_file() or p.stat().st_size!=r["bytes"]: raise ValueError("PART_TYPE")
 d=p.read_bytes()
 if ident(d)["sha256"]!=r["sha256"]: raise ValueError("PART_HASH")
 parts.append(d)
data=b"".join(parts)
if any(ident(data)[k]!=m[k] for k in ("bytes","sha256","git_blob")): raise ValueError("PACKET_IDENTITY")
p=json.loads(data.decode("utf-8"));count=0
for task in p["input"]["tasks"]:
 for r in task["files"]:
  d=r["text"].encode("utf-8");v=ident(d)
  if any(v[k]!=r[k] for k in ("bytes","sha256","git_blob")): raise ValueError("ORIGINAL_IDENTITY")
  count+=1
put(base/"COMPLETE_PREPARATION_PACKET_V1.json",data)
inp=(json.dumps(p["input"],ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8")
if ident(inp)!={"bytes":379580,"sha256":"d798e45debffc79dd46d7b4f222d86e8fd3b97ecc919909c8d4632316d4ec4c5","git_blob":"cd83a8a6fe5bf6eb09afac7ea9bebc3c9ddf14d5"}: raise ValueError("INPUT_EXACT")
put(base/"PREPARATION_INPUT_V1.json",inp);out=[]
for r in [p[k] for k in ("additions_patch","metadata_builder","protocol","builder_patch","launcher_patch","binding_delta")]+p["history"]:
 d=r["text"].encode("utf-8");rel=PurePosixPath(r["path"])
 if rel.is_absolute() or ".." in rel.parts: raise ValueError("SOURCE_PATH")
 if any(ident(d)[k]!=r[k] for k in ("bytes","sha256","git_blob")): raise ValueError("PREPARATION_SOURCE_IDENTITY")
 put(base/r["path"],d);out.append({"path":r["path"],**ident(d)})
report={"schema":"hepta.ordinary-source-materialization.v1","packet":ident(data),"input":ident(inp),"preparation_sources":out,"original_text_rows_verified":count,"scientific_imports":0,"test_invocations":0,"metadata_builds":0}
raw=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
put(base/"MATERIALIZATION_RECEIPT_V1.json",raw)
print(raw.decode(),end="",flush=True)
