"""Freeze three-seed strict03 direction source; only AST/JSON/byte checks."""
import ast,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);start=time.monotonic();cpu=time.process_time()
base=Path("/home/qian-qi/.cache/ndu-hard-mac-strict-margin-runner-282018167c22-v1/direction_source_v1")
result_parent=base.parent/"results_v1";output=result_parent/"directions-v1"
assert not base.exists() and not output.exists()
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def pin(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def compact(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
files=dict(p["files"]);files["FREEZE_WRITER.py"]=p["writer"]
gate_sha=pin(files["execution/preparation_gate.py"].encode())["sha256"]
for name in ("execution/preparation_once.py","execution/preparation_child.py"):
 assert files[name].count("FROZEN_GATE_SHA256_TO_FILL")==1
 files[name]=files[name].replace("FROZEN_GATE_SHA256_TO_FILL",gate_sha)
bindings=json.loads(files["SOURCE_BINDINGS.json"])
core=bindings["strict_core"]
assert pin(Path(core["path"]).read_bytes())=={k:core[k] for k in ("bytes","sha256")}
for item in bindings["exact_copies"]:
 raw=Path(item["path"]).read_bytes()
 assert pin(raw)=={k:item[k] for k in ("bytes","sha256")} and files[item["relative"]].encode()==raw
assert pin(Path(bindings["qualification_source_freeze"]["path"]).read_bytes())=={k:bindings["qualification_source_freeze"][k] for k in ("bytes","sha256")}
for path,expected in p["phases"]["directions"]["fixed_inputs"].items():assert pin(Path(path).read_bytes())==expected
parsed=[]
for name,text in files.items():
 assert not Path(name).is_absolute() and ".." not in Path(name).parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name);parsed.append(name)
  assert not any(isinstance(x,ast.ImportFrom) and x.module=="__future__" for x in ast.walk(tree))
 if name.endswith(".json"):json.loads(text)
base.mkdir(parents=True,mode=0o700);result_parent.mkdir(exist_ok=True,mode=0o700)
assert not result_parent.is_symlink() and not output.exists()
def put(name,data):
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==data
 return dict(path=name,**pin(data),lines=data.count(b"\n"))
rows=[put(name,text.encode()) for name,text in files.items()]
review=dict(schema="hepta.strict-margin.direction-static-review.v1",AST_parsed=parsed,
 candidate_imports=0,qualification_runs=0,LP_solves=0,model_calls=0,real_reference_files_identity_only=True,
 exact_math_owner_runtime_copies_verified=True,actual_qualification_receipt_consumed=False,execution_root_created=False,
 source_only=True,gate_sha256=gate_sha,
 usage=dict(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
rows.append(put("STATIC_REVIEW.json",compact(review)))
groups=p["groups"];lines={r["path"]:r["lines"] for r in rows}
lines.update({"GROUPS.json":1,"SOURCE_MANIFEST.json":1,"SOURCE_FREEZE.json":1})
assert set(n for group in groups for n in group)==set(lines) and sum(map(len,groups))==len(lines)
counts=[sum(lines[n] for n in group) for group in groups];assert all(n<500 for n in counts)
rows.append(put("GROUPS.json",compact(dict(groups=groups,lines=counts))))
manifest=put("SOURCE_MANIFEST.json",compact(dict(schema="hepta.strict-margin.direction-source-manifest.v1",
 files=rows,groups=groups,phase="SOURCE_ONLY",qualification_runs=0,LP_solves=0,model_calls=0)))
rows.append(manifest)
inventory={row["path"]:{k:row[k] for k in ("bytes","sha256")} for row in rows}
freeze=put("SOURCE_FREEZE.json",compact(dict(schema="hepta.strict-margin.direction-freeze.v1",
 root=str(base),files=inventory,phases=p["phases"],new_qualifications=0,new_LPs=0,new_models=0,
 math_source_published_ref=core["published_ref"])))
names=[r["path"] for r in rows]+["SOURCE_FREEZE.json"]
archive=base.parent/"DIRECTION_SOURCE_FULL.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for name in names:
  raw=(base/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(raw);info.mtime=0;info.mode=0o644
  tar.addfile(info,io.BytesIO(raw))
with tarfile.open(archive,"r:xz") as tar:
 assert tar.getnames()==names
 for member in tar.getmembers():assert tar.extractfile(member).read()==(base/member.name).read_bytes()
assert not output.exists() and time.monotonic()-start<25
print(json.dumps(dict(base=str(base),source_manifest=manifest,source_freeze=freeze,
 archive=dict(path=str(archive),**pin(archive.read_bytes())),files=len(names),group_lines=counts,
 AST_only=True,qualification_runs=0,LP_solves=0,model_calls=0),sort_keys=True),flush=True)
