import base64,hashlib,json,os,stat,sys,time,zlib
from pathlib import Path
START=time.monotonic()
raw=sys.stdin.buffer.read(32769);assert len(sys.argv)==2 and 0<len(raw)<=32768 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
c=json.loads(raw);i=c["slot_index"];assert c["schema"]=="hepta.lossless-r3-phase-reception.v1" and type(i) is int and 0<=i<8
j=i%4;family_index=j//2 if i<4 else 1-j//2
phase="probe_train" if i<4 else "pool_train"
root=Path("/home/qian-qi/HeptaRuntimeTasks/"+("ndu-r3-probe-v1-" if i<4 else "ndu-r3-pool-v1-")+str(j).zfill(2));assert c["root"]==str(root) and root.resolve(strict=True)==root
allowed={"ROG_RESULT.json","ROG_MANIFEST.json","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R3_COHORT.json.gz","work/R3_AUDIT.json.gz","work/R3_RESULT.json","R3_PHASE_CHILD.stdout","R3_PHASE_CHILD.stderr","work/R3_CANDIDATE.f32"}
assert 2<=len(c["files"])<=10 and len({r["path"] for r in c["files"]})==len(c["files"]) and {r["path"] for r in c["files"]}<=allowed
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p,expected):
 assert p.parent.resolve(strict=True)==p.parent
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600 and s.st_size==expected["bytes"]<=4194304
  b=f.read(4194305);t=os.fstat(f.fileno());z=p.lstat()
  ident=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns,x.st_mode,x.st_uid,x.st_nlink)
  assert ident(s)==ident(t)==ident(z) and pin(b)=={k:expected[k] for k in ("bytes","sha256","git_blob")}
 return b
assert c["base"]["bytes"]==3308492
if i<4:assert c["base"]["sha256"]=="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0" and c["base"]["git_blob"]=="183716f6470a63c4e51ca553ea7c915951b894da"
base=read(root/"inputs"/"CURRENT.f32",c["base"])
originals={r["path"]:read(root/r["path"],r) for r in c["files"]}
m=json.loads(originals["ROG_MANIFEST.json"])
assert m["schema"]=="hepta-r3-rog-phase-output-manifest-v1" and m["phase"]==phase and m["owning_task"]==root.name and m["allocation_family"]==("adaptive_vertex","simultaneous_dyadic16")[family_index]
assert pin(originals["ROG_RESULT.json"])=={k:m["result"][k] for k in ("bytes","sha256","git_blob")}
assert set(originals)=={r["path"] for r in m["files"]}|{"ROG_RESULT.json","ROG_MANIFEST.json"}
for row in m["files"]:assert pin(originals[row["path"]])=={k:row[k] for k in ("bytes","sha256","git_blob")}
header={"schema":c["schema"],"slot_index":i,"phase":phase,"source_root":str(root),"base":pin(base),"files":[]}
parts=[]
for row in c["files"]:
 body=originals[row["path"]];transform="raw"
 if row["path"]=="work/R3_CANDIDATE.f32":
  assert len(body)==len(base) and len(body)%4==0
  delta=bytes(a^b for a,b in zip(body,base));body=b"".join(delta[j::4] for j in range(4));transform="xor-current-byte-planes"
 header["files"].append({"path":row["path"],**pin(originals[row["path"]]),"transform":transform})
 parts.append(body)
head=(json.dumps(header,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
frame=b"HEPTA-R3-PHASE-ORIGINALS-V1\n"+len(head).to_bytes(8,"little")+head+b"".join(parts)
assert len(frame)<=16777216
packed=zlib.compress(frame,9);assert zlib.decompress(packed)==frame
encoded=base64.b64encode(packed)
out=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r34-lossless-r3-slot"+str(i).zfill(2)+"-"+sys.argv[1][:16]);assert out.parent.resolve(strict=True)==out.parent and not out.exists()
os.umask(0o077);out.mkdir(mode=0o700)
def write(name,b):
 p=out/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {"path":str(p),**pin(b)}
chunks=[write("chunk-"+str(j//60000).zfill(4)+".b64",encoded[j:j+60000]) for j in range(0,len(encoded),60000)]
for row in c["files"]:assert read(root/row["path"],row)==originals[row["path"]]
assert read(root/"inputs"/"CURRENT.f32",c["base"])==base
r={"schema":c["schema"],"status":"LOSSLESS_TRANSPORT_READY","slot_index":i,"phase":phase,"source_root":str(root),"source_files":header["files"],"base":pin(base),"frame":pin(frame),"zlib":pin(packed),"base64":pin(encoded),"chunks":chunks,"all_original_sources_unchanged":True,"native_zlib_roundtrip_equal":True,"scientific_runs":0,"source_or_registration_changes":0,"git_ref_changes":0,"wall_seconds":time.monotonic()-START}
receipt=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode("ascii");meta=write("RECEIPT.json",receipt)
print(json.dumps({"status":r["status"],"slot_index":i,"root":str(out),"receipt":meta,"packed_bytes":len(packed),"chunks":len(chunks)},sort_keys=True),flush=True)
