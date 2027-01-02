import json,os,stat,hashlib,importlib.util,resource,signal
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));signal.alarm(10)
r=Path("/workspace/scratch/bd719729a748/shadow_artifacts/primary12_saved_kkt_local_v1")
raw=(r/"RUNTIME_OBSERVATION.json").read_bytes()
assert len(raw)==73524 and hashlib.sha256(raw).hexdigest()=="c86140e86e1079dc4e6b6677482f96f44df6274afbf79dd98707b02f368d5ef6"
old=json.loads(raw);rows={x["path"]:x for x in old["runtime_key_files"]};cache=[]
for d in old["runtime_key_files"]:
 p=Path(d["path"])
 if p.suffix==".py":
  q=Path(importlib.util.cache_from_source(str(p)))
  if q.exists():
   assert not q.is_symlink()
   fd=os.open(q,os.O_RDONLY|os.O_NOFOLLOW)
   try:
    a=os.fstat(fd);assert stat.S_ISREG(a.st_mode) and a.st_size<=4<<20
    b=b""
    while True:
     x=os.read(fd,1<<20)
     if not x:break
     b+=x
    z=os.fstat(fd);assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b)==a.st_size
   finally:os.close(fd)
   x={"path":str(q),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
   rows[str(q)]=x;cache.append(x)
out=dict(old);out["schema"]="hepta.primary12-hcsn.local-runtime-binding.v1"
out["original_observation"]={"path":"RUNTIME_OBSERVATION.json","bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
out["runtime_key_files"]=[rows[k] for k in sorted(rows)];out["runtime_key_file_count"]=len(rows);out["runtime_key_file_bytes"]=sum(x["bytes"] for x in rows.values())
out["existing_pycache_files_added"]=cache;out["cache_scope"]="Existing standard cache paths of the fixed source keys; no cache created, changed or imported by this supplement. Not atomic anti-tampering."
assert len(rows)<=512 and out["runtime_key_file_bytes"]<=64<<20
b=(json.dumps(out,ensure_ascii=False,indent=2)+"\n").encode();p=r/"RUNTIME_BINDING.json"
with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
assert p.read_bytes()==b
fd=os.open(r,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"runtime_files":len(rows),"runtime_bytes":out["runtime_key_file_bytes"],"cache_files":len(cache),"target_calls":0,"private_data_reads":0}))
