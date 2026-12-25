"""Freeze controller sources; AST and byte identity only, never import or call candidates."""
import ast,difflib,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);start=time.monotonic();cpu=time.process_time()
base=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-controller-282018167c22-v2")
root=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v2/execution_v1")
assert not root.exists()
created_parent=not root.parent.exists()
if created_parent:root.parent.mkdir(mode=0o700)
assert root.parent.is_dir() and not root.parent.is_symlink()
base.mkdir(exist_ok=False,mode=0o700)
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def identity(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def compact(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def put(name,data):
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==data
 return dict(path=name,**identity(data),lines=data.count(b"\n"))
files=dict(p["files"]);files["FREEZE_WRITER.py"]=p["writer"]
old=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-controller-282018167c22-v1")
unchanged=("prerequisites","profile_gate","prepare","build","seal_receipt","readback","readback_process")
for name in unchanged:assert files["source/"+name+".py"].encode()==(old/"source"/(name+".py")).read_bytes()
files["MINIMAL_SOURCE_DIFF.patch"]="".join("".join(difflib.unified_diff(
 (old/name).read_text().splitlines(True),files[name].splitlines(True),fromfile="v1/"+name,tofile="v2/"+name))
 for name in ("source/control_common.py","source/profile_sources.py"))
pins=[];parsed=[]
for name,text in files.items():
 assert not Path(name).is_absolute() and ".." not in Path(name).parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name);parsed.append(name)
  assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
 if name.endswith(".json"):json.loads(text)
 pins.append(put(name,text.encode()))
bindings=json.loads(files["SOURCE_BINDINGS.json"])
for pin in bindings["manifests"]+[bindings["historical_failed_prepare"]]:
 data=Path(pin["path"]).read_bytes();assert identity(data)=={k:pin[k] for k in ("bytes","sha256")}
for pin in bindings["byte_identical_sources"]:
 data=Path(pin["parent_path"]).read_bytes()
 assert identity(data)=={k:pin[k] for k in ("bytes","sha256")}
 assert (base/pin["path"]).read_bytes()==data
facts=json.loads(files["PREREQUISITES.json"])
for receipt in facts["metadata_receipts"]+[facts["core_readback"],facts["failed_previous_build"],facts["failed_previous_profile_prepare"]]:
 pin=receipt["result"];data=Path(pin["path"]).read_bytes()
 assert identity(data)=={k:pin[k] for k in ("bytes","sha256")}
requests=json.loads(files["REQUESTS.json"])["requests"]
assert [x["phase"] for x in requests]==["prepare_owned","build_state_id","seal_state_id","readback_state_id"]
assert all(x["authorized"] is False for x in requests)
assert len({x["request"]["idempotency_key"] for x in requests})==4
private=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-private-review-282018167c22-v1/PROFILE03_SOURCE_H_01.private.json")
private_data=compact(p["prior_profile_H"]);private.parent.mkdir(parents=True,exist_ok=True)
with private.open("xb") as h:
 os.chmod(private,0o600);h.write(private_data);h.flush();os.fsync(h.fileno())
assert private.read_bytes()==private_data
private_pin=dict(path=str(private),**identity(private_data))
review=dict(schema="hepta.native-state-reduced-profile.controller-static-review.v2",
 AST_parsed=parsed,candidate_imports=0,capture_calls=0,preparation_calls=0,
 Cargo_metadata=0,Cargo_builds=0,Native_calls=0,old_Rust_tests=0,
 execution_root_created=False,empty_work_parent_created=created_parent,empty_work_parent=str(root.parent),
 previous_outputs_changed=False,unchanged_runtime_modules=list(unchanged),
 exact_profile_and_stream_helper_copies_verified=True,prerequisite_result_bytes_verified=True,
 prior_source_full_H_record=private_pin,
 usage=dict(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
pins.append(put("STATIC_REVIEW.json",compact(review)))
groups=p["groups"];line_by={x["path"]:x["lines"] for x in pins}
line_by.update({"PUBLICATION_GROUPS.json":1,"SOURCE_MANIFEST.json":1})
assert set(n for g in groups for n in g)==set(line_by)
assert sum(len(g) for g in groups)==len(line_by)
line_counts=[sum(line_by[n] for n in group) for group in groups]
assert all(n<500 for n in line_counts)
pins.append(put("PUBLICATION_GROUPS.json",compact(dict(groups=groups,lines=line_counts))))
manifest=put("SOURCE_MANIFEST.json",compact(dict(schema="hepta.native-state-reduced-profile.controller-manifest.v2",
 phase="SOURCE_ONLY",files=pins,publication_groups=groups,new_execution_authorized=False)))
archive=base/"FULL_SOURCE.tar.xz"
names=[x["path"] for x in pins]+["SOURCE_MANIFEST.json"]
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for name in names:
  data=(base/name).read_bytes();item=tarfile.TarInfo(name);item.size=len(data);item.mtime=0;item.mode=0o644
  tar.addfile(item,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert [m.name for m in members]==names
 for member in members:assert tar.extractfile(member).read()==(base/member.name).read_bytes()
assert not root.exists()
assert time.monotonic()-start<25
print(json.dumps(dict(base=str(base),manifest=manifest,archive=dict(path=str(archive),**identity(archive.read_bytes())),
 files=len(names),group_lines=line_counts,AST_only=True,execution_root_created=False,prior_source_H=private_pin),sort_keys=True),flush=True)
