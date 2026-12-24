"""Freeze proposed profile bytes and AST only; no profile capture or Cargo execution."""
import ast,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);start=time.monotonic();cpu=time.process_time()
base=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v1/revision_02")
base.mkdir(exist_ok=False,mode=0o700)
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def identity(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def put(path,data,private=False):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:
  if private:os.chmod(path,0o600)
  h.write(data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==data
 return dict(path=str(path),**identity(data))
def compact(value):return (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()
files=p["files"];files["FREEZE_WRITER.py"]=p["writer"]
pins=[];parsed=[]
for name,text in files.items():
 assert not Path(name).is_absolute() and ".." not in Path(name).parts
 data=text.encode()
 if name.endswith(".py"):ast.parse(text,filename=name);parsed.append(name)
 if name.endswith(".json"):json.loads(text)
 item=put(base/name,data)
 pins.append(dict(path=name,bytes=item["bytes"],sha256=item["sha256"],lines=data.count(b"\n")))
bindings=json.loads(files["SOURCE_BINDINGS.json"])
for pin in bindings["files"]+[bindings["controller_manifest"],bindings["failed_result"],bindings["parent_profile_source"]]:
 data=Path(pin["path"]).read_bytes();assert identity(data)=={k:pin[k] for k in ("bytes","sha256")}
private_item=put(Path(p["private_path"]),compact(p["private"]),True)
review=dict(schema="hepta.native-state.reduced-profile.static-review.v2",phase="SOURCE_ONLY",
 AST_parsed=parsed,module_imports=0,profile_capture_calls=0,Cargo_calls=0,Native_calls=0,
 source_bindings_readback_equal=True,execution_root_created=False,execution_integration_complete=False,
 old_failed_outputs_untouched=True,source_only_root=str(base),private_prior_source_H=private_item,
 usage=dict(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
review_data=compact(review);review_pin=put(base/"STATIC_REVIEW.json",review_data)
pins.append(dict(path="STATIC_REVIEW.json",bytes=review_pin["bytes"],sha256=review_pin["sha256"],lines=1))
group=[x["path"] for x in pins]+["SOURCE_MANIFEST.json"]
assert sum(x["lines"] for x in pins)+1<500
manifest=compact(dict(schema="hepta.native-state.reduced-profile.source-manifest.v2",phase="SOURCE_ONLY",
 files=pins,publication_groups=[group],profile_integrated_into_runner=False))
manifest_pin=put(base/"SOURCE_MANIFEST.json",manifest)
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for name in group:
  data=(base/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;info.mode=0o644
  tar.addfile(info,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert [x.name for x in members]==group
 for item in members:assert tar.extractfile(item).read()==(base/item.name).read_bytes()
assert time.monotonic()-start<25
print(json.dumps(dict(base=str(base),manifest=manifest_pin,archive=dict(path=str(archive),**identity(archive.read_bytes())),
 files=len(group),lines=sum(x["lines"] for x in pins)+1,AST_only=True,private_prior_source_H=private_item),sort_keys=True),flush=True)
