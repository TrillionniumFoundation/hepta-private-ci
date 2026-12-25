"""Persist theory and fixed example plan; no candidate imports or algebra execution."""
import ast,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);started=time.monotonic();cpu=time.process_time()
base=Path("/home/qian-qi/.cache/ndu-strict-margin-subspace-theory-282018167c22-v1/source_v1")
assert __debug__ and not base.exists()
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def data(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
files=dict(p["files"]);files["FREEZE_WRITER.py"]=p["writer"]
binding=json.loads(files["SOURCE_BINDINGS.json"])
for item in [binding["critical_cone"],*binding["strict_math"],binding["reference_driver_source_freeze"],binding["runtime_source"]]:
 raw=Path(item["path"]).read_bytes();assert pin(raw)=={k:item[k] for k in ("bytes","sha256")}
assert files["RUNTIME_BINDINGS.json"].encode()==Path(binding["runtime_source"]["path"]).read_bytes()
parsed=[]
for name,text in files.items():
 assert not Path(name).is_absolute() and ".." not in Path(name).parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name);parsed.append(name)
  assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
 if name.endswith(".json"):json.loads(text)
base.mkdir(parents=True,mode=0o700)
def put(name,raw):
 path=base/name
 with path.open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
 assert path.read_bytes()==raw
 return dict(path=name,**pin(raw),lines=raw.count(b"\n"))
rows=[put(name,text.encode()) for name,text in files.items()]
review=dict(schema="hepta.subspace-extension.static-review.v1",phase="SOURCE_ONLY",AST_parsed=parsed,
 examples_executed=0,support_enumerations=0,new_gradients=0,new_Hessians=0,new_models=0,
 new_real_seed_LPs=0,new_endpoints=0,source_bindings_checked=True,
 usage_through_source_writes=dict(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
rows.append(put("STATIC_REVIEW.json",data(review)))
lines={row["path"]:row["lines"] for row in rows}
lines.update({"GROUPS.json":1,"SOURCE_MANIFEST.json":1})
groups=p["groups"];assert set(n for g in groups for n in g)==set(lines) and sum(map(len,groups))==len(lines)
counts=[sum(lines[n] for n in g) for g in groups];assert all(n<500 for n in counts)
rows.append(put("GROUPS.json",data(dict(groups=groups,lines=counts))))
manifest=put("SOURCE_MANIFEST.json",data(dict(schema="hepta.subspace-extension.source-manifest.v1",
 files={row["path"]:{k:row[k] for k in ("bytes","sha256")} for row in rows},
 file_lines={row["path"]:row["lines"] for row in rows},groups=groups,phase="SOURCE_ONLY",
 examples_executed=0,new_gradients=0,new_Hessians=0,new_models=0,new_real_seed_LPs=0)))
rows.append(manifest)
archive=base.parent/"SOURCE_FULL.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for row in rows:
  raw=(base/row["path"]).read_bytes();info=tarfile.TarInfo(row["path"])
  info.size=len(raw);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(raw))
with tarfile.open(archive,"r:xz") as tar:
 assert tar.getnames()==[row["path"] for row in rows]
 for item in tar.getmembers():assert tar.extractfile(item).read()==(base/item.name).read_bytes()
with archive.open("rb") as stream:os.fsync(stream.fileno())
for directory in (base,base.parent):
 fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
assert time.monotonic()-started<25
print(json.dumps(dict(base=str(base),manifest=manifest,files=len(rows),group_lines=counts,
 archive=dict(path=str(archive),**pin(archive.read_bytes())),source_only=True,
 examples_executed=0,new_gradients=0,new_Hessians=0,new_models=0,new_real_seed_LPs=0),sort_keys=True),flush=True)
