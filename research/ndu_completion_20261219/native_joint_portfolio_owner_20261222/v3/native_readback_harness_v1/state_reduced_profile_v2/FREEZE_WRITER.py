"""Freeze profile03 source and bytes only; never import/call the candidate."""
import ast,difflib,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);start=time.monotonic();cpu=time.process_time()
base=Path(p["base"]);old=base.parent/"revision_02"
assert base==Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v1/revision_03")
assert not base.exists()
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def identity(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def put(name,data):
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==data
 return dict(path=name,**identity(data),lines=data.count(b"\n"))
def compact(value):return (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()
files=dict(p["files"]);files["FREEZE_WRITER.py"]=p["writer"]
bindings=json.loads(files["SOURCE_BINDINGS.json"])
pins=bindings["files"]+[bindings[k] for k in ("controller_manifest","failed_result",
 "parent_profile_source","failed_profile_prepare","frozen_workspace_target_config",
 "actual_prepare_public_profile","failed_profile_controller_manifest")]
for pin in pins:
 data=Path(pin["path"]).read_bytes();assert identity(data)=={k:pin[k] for k in ("bytes","sha256")}
previous=(old/"source/profile_sources.py").read_text()
assert identity(previous.encode())==dict(bytes=9196,sha256="672ed72eb270e6770b665c904d04940687e9fda25bbf423038985f472a94c2a2")
files["PATCH_FROM_REVISION_02.diff"]="".join(difflib.unified_diff(previous.splitlines(True),
 files["source/profile_sources.py"].splitlines(True),fromfile="revision_02/source/profile_sources.py",
 tofile="revision_03/source/profile_sources.py"))
parsed=[]
for name,text in files.items():
 assert not Path(name).is_absolute() and ".." not in Path(name).parts
 if name.endswith(".py"):ast.parse(text,filename=name);parsed.append(name)
 if name.endswith(".json"):json.loads(text)
base.mkdir(mode=0o700)
records=[put(name,text.encode()) for name,text in files.items()]
review=dict(schema="hepta.native-state.profile03.static.v1",phase="SOURCE_ONLY",AST_parsed=parsed,
 candidate_imports=0,profile_capture_calls=0,Cargo_calls=0,Native_calls=0,
 old_sources_and_failed_root_unchanged=True,bindings_readback_equal=True,
 usage=dict(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
records.append(put("STATIC_REVIEW.json",compact(review)))
groups=[["source/profile_sources.py","PROFILE.json","SOURCE_BINDINGS.json","INTEGRATION_CONTRACT.json"],
 ["PROPOSAL_ZH.md","REVISION_03_ZH.md","FREEZE_WRITER.py","PATCH_FROM_REVISION_02.diff","STATIC_REVIEW.json","SOURCE_MANIFEST.json"]]
for group in groups:assert sum(next(x["lines"] for x in records if x["path"]==n) if n!="SOURCE_MANIFEST.json" else 1 for n in group)<500
manifest=put("SOURCE_MANIFEST.json",compact(dict(schema="hepta.native-state.reduced-profile.source-manifest.v3",
 phase="SOURCE_ONLY",files=records,publication_groups=groups,profile_integrated_into_runner=False)))
names=[r["path"] for r in records]+["SOURCE_MANIFEST.json"]
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for name in names:
  data=(base/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;info.mode=0o644
  tar.addfile(info,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 assert tar.getnames()==names
 for member in tar.getmembers():assert tar.extractfile(member).read()==(base/member.name).read_bytes()
assert time.monotonic()-start<25
print(json.dumps(dict(base=str(base),manifest=manifest,archive=identity(archive.read_bytes()),files=len(names),
 groups=groups,AST_only=True),sort_keys=True),flush=True)
