import base64, hashlib, json, os, resource, stat, sys, time, zlib
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r28-j1-existing-inputs-v1")
ROWS=[
 {"name":"THETA0.f32","path":"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-train-slot-v1-14/inputs/THETA0.f32","bytes":3308492,"sha256":"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8","git_blob":"3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4"},
 {"name":"CURRENT.f32","path":"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-train-slot-v1-14/inputs/CURRENT.f32","bytes":3308492,"sha256":"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2","git_blob":"6e23126d078e4eadb22154bd8598bcd25d83f877"},
 {"name":"J1_BASELINE.json.gz","path":"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-train-slot-v1-14/inputs/J1_BASELINE.json.gz","bytes":21861,"sha256":"8ea527223054f45f4a84cd5a4400a2900d0782fd89bc812d26558479d821f3ed","git_blob":"26ac4dad3c31a5800ac2729d33006f8036ced692"}]
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def stamp(s):
 return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid,s.st_nlink)
def read(row):
 p=Path(row["path"])
 assert p.parent.resolve(strict=True)==p.parent
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno())
  assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.geteuid() and stat.S_IMODE(a.st_mode)==0o600 and a.st_size==row["bytes"]
  b=f.read(row["bytes"]+1)
  assert stamp(a)==stamp(os.fstat(f.fileno()))==stamp(p.lstat())
 assert pin(b)=={k:row[k] for k in ("bytes","sha256","git_blob")}
 return b
assert sys.platform=="linux" and os.getuid()==os.geteuid()!=0 and ROOT.parent.resolve(strict=True)==ROOT.parent and not ROOT.exists()
resource.setrlimit(resource.RLIMIT_CPU,(30,35))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
assert 0 in os.sched_getaffinity(0)
os.sched_setaffinity(0,{0})
originals=[read(r) for r in ROWS]
delta=bytes(a^b for a,b in zip(originals[0],originals[1]))
parts=[originals[0],b"".join(delta[j::4] for j in range(4)),originals[2]]
head={"schema":"hepta.j1.existing-inputs.transport.v1","files":[{**r,"transform":("xor-origin-byte-planes" if i==1 else "raw")} for i,r in enumerate(ROWS)]}
hb=(json.dumps(head,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
frame=b"HEPTA-J1-INPUTS-V1\n"+len(hb).to_bytes(8,"little")+hb+b"".join(parts)
assert len(frame)<8388608
packed=zlib.compress(frame,9)
assert zlib.decompress(packed)==frame
encoded=base64.b64encode(packed)
os.umask(0o077);ROOT.mkdir(mode=0o700)
def write(name,b):
 p=ROOT/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:
  f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {"path":str(p),**pin(b)}
chunks=[write("chunk-"+str(j//60000).zfill(4)+".b64",encoded[j:j+60000]) for j in range(0,len(encoded),60000)]
assert all(read(row)==body for row,body in zip(ROWS,originals))
receipt={"schema":head["schema"],"status":"EXISTING_INPUTS_PACKED","files":head["files"],"frame":pin(frame),"zlib":pin(packed),"base64":pin(encoded),"chunks":chunks,"all_originals_unchanged":True,"scientific_executions":0,"model_imports":0,"source_changes":0,"wall_seconds":time.monotonic()-START}
rp=write("RECEIPT.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode("ascii"))
print(json.dumps({"status":receipt["status"],"receipt":rp,"chunks":len(chunks),"packed_bytes":len(packed),"scientific_executions":0},sort_keys=True),flush=True)
