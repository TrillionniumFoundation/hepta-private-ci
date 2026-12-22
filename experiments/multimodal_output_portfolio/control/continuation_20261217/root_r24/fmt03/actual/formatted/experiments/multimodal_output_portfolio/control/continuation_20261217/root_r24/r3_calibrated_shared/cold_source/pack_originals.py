import base64,hashlib,json,os,stat,sys,time,zlib
from pathlib import Path
START=time.monotonic()
raw=sys.stdin.buffer.read(32769)
assert len(sys.argv)==2 and 0<len(raw)<=32768 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
c=json.loads(raw);i=c["cold_index"]
assert c["schema"]=="hepta.lossless-r3-cold-reception.v1" and type(i) is int and 0<=i<8
j=i%4;phase="probe_train" if i<4 else "pool_train"
family=("adaptive_vertex","simultaneous_dyadic16")[j//2 if i<4 else 1-j//2]
r={"root":"/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-"+str(i).zfill(2),"owning_task":"ndu-r3-cold-slot"+str(i).zfill(2)+"-v1","warm_phase":phase,"probe_id":j,"allocation_family":family,"cold_native_request":c["cold_native_request"],"envelope":c["envelope"],"run_nonce":c["run_nonce"]}
root=Path(r["root"])
for name in ("cold_native_request","envelope"):
 p=c[name];assert set(p)=={"bytes","sha256","git_blob"} and type(p["bytes"]) is int and 0<p["bytes"]<=1048576 and type(p["sha256"]) is str and len(p["sha256"])==64 and type(p["git_blob"]) is str and len(p["git_blob"])==40 and all(ch in "0123456789abcdef" for ch in p["sha256"]+p["git_blob"])
assert type(c["run_nonce"]) is str and len(c["run_nonce"])==32 and all(ch in "0123456789abcdef" for ch in c["run_nonce"])
assert c["root"]==str(root) and root.resolve(strict=True)==root
allowed={"ROG_RESULT.json","ROG_MANIFEST.json","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R3_COLD_MEDIA_0.bin","work/R3_COLD_MEDIA_1.bin","work/R3_COLD_RESULT.json","R3_COLD_CHILD.stdout","R3_COLD_CHILD.stderr"}
assert set(c)=={"schema","cold_index","root","cold_native_request","envelope","run_nonce","files"}
assert [x["path"] for x in c["files"]]==["ROG_RESULT.json","ROG_MANIFEST.json"]
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p,expected):
 assert p.parent.resolve(strict=True)==p.parent
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_size==expected["bytes"]<=4194304
  b=f.read(4194305);t=os.fstat(f.fileno());z=p.lstat()
  identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_mode,x.st_uid,x.st_nlink)
  assert identity(s)==identity(t)==identity(z) and pin(b)=={k:expected[k] for k in ("bytes","sha256","git_blob")}
 return b
originals={r["path"]:read(root/r["path"],r) for r in c["files"]}
manifest=json.loads(originals["ROG_MANIFEST.json"]);outer=json.loads(originals["ROG_RESULT.json"])
assert manifest["schema"]=="hepta-r3-cold-rog-output-manifest-v1" and outer["schema"]=="hepta-r3-cold-rog-run-v1"
assert manifest["result"]==c["files"][0] and all(manifest[k]==outer[k]==r[k] for k in ("warm_phase","probe_id","allocation_family"))
assert manifest["owning_task"]==r["owning_task"] and manifest["run_nonce"]==r["run_nonce"] and outer["envelope"]==r["envelope"]
files=c["files"]+manifest["files"]
assert len(files)==9 and len({x["path"] for x in files})==9 and {x["path"] for x in files}==allowed
assert all(type(x["bytes"]) is int and 0<=x["bytes"]<=4194304 for x in files)
for x in manifest["files"]:originals[x["path"]]=read(root/x["path"],x)
for x in files:assert pin(originals[x["path"]])=={k:x[k] for k in ("bytes","sha256","git_blob")}
header={"schema":c["schema"],"cold_index":i,"warm_phase":phase,"probe_id":j,"allocation_family":family,"source_root":str(root),"cold_native_request":r["cold_native_request"],"files":[{"path":x["path"],**pin(originals[x["path"]])} for x in files]}
head=(json.dumps(header,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
frame=b"HEPTA-R3-COLD-ORIGINALS-V1\n"+len(head).to_bytes(8,"little")+head+b"".join(originals[r["path"]] for r in files)
assert len(frame)<=16777216
packed=zlib.compress(frame,9);assert zlib.decompress(packed)==frame
encoded=base64.b64encode(packed)
out=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-lossless-slot"+str(i).zfill(2)+"-"+sys.argv[1][:16])
assert out.parent.resolve(strict=True)==out.parent and not out.exists()
os.umask(0o077);out.mkdir(mode=0o700)
def write(name,b):
 p=out/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {"path":str(p),**pin(b)}
chunks=[write("chunk-"+str(j//60000).zfill(4)+".b64",encoded[j:j+60000]) for j in range(0,len(encoded),60000)]
for r in files:assert read(root/r["path"],r)==originals[r["path"]]
r={"schema":c["schema"],"status":"LOSSLESS_TRANSPORT_READY","cold_index":i,"source_files":header["files"],"frame":pin(frame),"zlib":pin(packed),"base64":pin(encoded),"chunks":chunks,"all_original_sources_unchanged":True,"native_zlib_roundtrip_equal":True,"scientific_runs":0,"source_or_registration_changes":0,"git_ref_changes":0,"wall_seconds":time.monotonic()-START}
receipt=write("RECEIPT.json",(json.dumps(r,sort_keys=True,indent=2)+"\n").encode("ascii"))
print(json.dumps({"status":r["status"],"cold_index":i,"root":str(out),"receipt":receipt,"packed_bytes":len(packed),"chunks":len(chunks)},sort_keys=True),flush=True)
