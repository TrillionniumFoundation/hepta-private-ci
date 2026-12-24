"""Package completed core constructor readback originals; no replay."""
import fcntl,hashlib,io,json,os,resource,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);START=time.monotonic();CPU=time.process_time()
BASE=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v4")
ROOT=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6/execution_v1");OWN=ROOT/"build_readback_v4"
OUT=Path("/home/qian-qi/.cache/ndu-native-build-readback-execution-review-282018167c22-v4/core_delivery_v1")
OUT.mkdir(exist_ok=False,mode=0o700);(OUT/"originals").mkdir();(OUT/"parts").mkdir()
resource.setrlimit(resource.RLIMIT_FSIZE,(67108864,67108864))
members=[];public=[];read_bytes=0
def check():
 if time.monotonic()-START>=50:raise RuntimeError("BYTE_PACKAGE_TIME_LIMIT")
def pin(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def put(name,value):
 b=value if isinstance(value,bytes) else value.encode() if isinstance(value,str) else (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()
 path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(b);h.flush();os.fsync(h.fileno())
 return dict(path=name,**pin(b),lines=0 if name.endswith((".bin",".xz")) else b.count(b"\n"))
def read(path):
 global read_bytes
 check();before=path.lstat()
 if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>16777216:raise ValueError("FIXED_REGULAR_EVIDENCE_REQUIRED")
 with path.open("rb") as h:b=h.read(16777217)
 after=path.lstat()
 keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
 if any(getattr(before,k)!=getattr(after,k) for k in keys) or len(b)!=before.st_size:raise ValueError("EVIDENCE_CHANGED")
 read_bytes+=len(b)
 if read_bytes>67108864:raise ValueError("TOTAL_READ_CAP")
 return b
def copy(source,name,expected=None):
 b=read(source)
 if expected is not None and pin(b)!=expected:raise ValueError("ORIGINAL_PIN:"+name)
 entry=put("originals/"+name,b);entry.update(source_path=str(source),archive_name=name)
 members.append(entry)
 return b


# Named completed core paths only; do not scan the running state target.
phase={}
for name in ("build_core","readback_core"):
 directory=OWN/name
 data=read(directory/"RESULT.json");assert pin(data)==p["pins"][name]
 report=phase[name]=json.loads(data)
 assert report["succeeded"] is True and report["failure"] is None
 assert report["controller_source_sha256"]=="afbbb1d7eb0ecc78f4879d45649d114a1dae7f0e2b32d1453346d4989bdabeca"
 assert all(c["returncode"]==0 and c["succeeded"] and c["complete_double_eof"] and c["final_postcondition"]["passed"] and not c["timed_out"] for c in report["actual_commands"])
 for label in ("native","locks"):assert report["evidence"][label+"_before"]==report["evidence"][label+"_after"]
 assert report["original_rust_tests"]==0 and report["actual_backend_verified"] is False and report["native_numeric_error_verified"] is False
 expected={"RESULT.json":p["pins"][name]}
 for command in report["actual_commands"]:
  for stream in command["streams"].values():
   assert Path(stream["path"]).parent==directory
   expected[Path(stream["path"]).name]={k:stream[k] for k in ("bytes","sha256")}
 children=sorted(directory.iterdir());assert len(children)<=64
 for path in children:copy(path,"core/"+name+"/"+path.name,expected.get(path.name))
assert len(phase["readback_core"]["cases"])==6 and all(r["status"]=="readback_verified" for r in phase["readback_core"]["cases"])
assert phase["readback_core"]["evidence"]["binary_before"]==phase["readback_core"]["evidence"]["binary_after"]==phase["build_core"]["evidence"]["binary"]
for name in ("AUTHORIZATION_build_core.json","SEAL_AUTHORIZATION_core.json","AUTHORIZATION_readback_core.json"):
 copy(BASE/name,"core/"+name,p["control_pins"][name])
copy(OWN/"COMPILE_RECEIPT_core.json","core/COMPILE_RECEIPT_core.json",p["control_pins"]["COMPILE_RECEIPT_core.json"])
copy(BASE/"SOURCE_MANIFEST.json","core/CONTROLLER_SOURCE_MANIFEST.json",dict(bytes=2465,sha256="afbbb1d7eb0ecc78f4879d45649d114a1dae7f0e2b32d1453346d4989bdabeca"))
copy(BASE/"FULL_SOURCE.tar.xz","core/FROZEN_CONTROLLER_SOURCE.tar.xz",dict(bytes=21580,sha256="7f1ebdc0b24b55ee792fa851258cc40fe365c1e9f7f93ea61e57b4dd1ae528f6"))
prepared_data=copy(ROOT/"harness/prepared_v1/PREPARED.json","core/harness/PREPARED.json",dict(bytes=4088,sha256="e7eb6a9475552bc2a10e1f39531e2b926db9bd560c15858f573fc1ba734313c8"))
prepared=json.loads(prepared_data);pins={x["path"]:{k:x[k] for k in ("bytes","sha256")} for x in prepared["files"]}
for case in p["cases"]:
 for leaf in ("core.stdin","BINDING.json"):
  relative="cases/"+case+"/"+leaf
  copy(ROOT/"harness/prepared_v1"/relative,"core/harness/"+relative,pins[relative])
copy(ROOT/"harness/prepared_v1/core/src/main.rs","core/harness/core/src/main.rs",pins["core/src/main.rs"])
copy(ROOT/"harness/bridge_io.py","core/harness/bridge_io.py",dict(bytes=5980,sha256="100e3e9d00e15d26366d6eb302367b803cf51487a81eff8e533957b6db69ee35"))
for name in ("Cargo.toml","Cargo.lock","LOCK_ADMISSION.json"):
 identity=phase["readback_core"]["evidence"]["locks_after"]["core"][name]
 copy(Path(identity["path"]),"core/harness/core/"+name,{k:identity[k] for k in ("bytes","sha256")})
assert len(members)<=128
private=Path("/home/qian-qi/.cache/ndu-native-build-readback-private-review-282018167c22-v4/CORE_COMPLETE_H_EXECUTIONS_01.private.json")
private_data=(json.dumps(p["private"],sort_keys=True,separators=(",",":"))+"\n").encode()
with private.open("xb") as h:
 os.chmod(private,0o600);h.write(private_data);h.flush();os.fsync(h.fileno())
assert private.read_bytes()==private_data
summary=dict(p["summary"]);summary.update(original_members=len(members),phase_usage={k:v["usage"] for k,v in phase.items()},
 binary=phase["build_core"]["evidence"]["binary"],binary_payload_archived=False,
 seal_usage_scope="Actual seal H caps 30s/256MiB/CPU100; original seal records have no measured CPU/RSS/wall fields",
 private_H=dict(path=str(private),**pin(private_data)),package_execution=dict(Cargo=0,Native=0,tests=0,solver=0,model=0),
 actual_completed_core_cases=phase["readback_core"]["cases"],
 limitations=dict(actual_backend_verified=False,native_numeric_error_verified=False,full_graph_model_materialized=False,general_recursive_NDU_closed=False),
 simultaneous_activity_scope="Fixed completed core paths only; no state target scan and no atomic ROOT snapshot")
public.append(put("SUMMARY.json",summary));public.append(put("PUBLIC_H_TERMINALS.json",p["terminals"]));public.append(put("PACKAGE_SOURCE.py",p["writer"]))
for stage in phase:
 b=(OUT/"originals/core"/stage/"RESULT.json").read_bytes()
 public.append(put(stage+".RESULT.json",b))
for name,text in p["texts"].items():public.append(put(name,text))
public.append(put("ORIGINAL_MEMBERS.json",dict(member_count=len(members),members=members)))
archive=OUT/"CORE_ORIGINALS.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for item in members:
  check();b=(OUT/item["path"]).read_bytes()
  assert pin(b)=={k:item[k] for k in ("bytes","sha256")}
  info=tarfile.TarInfo(item["archive_name"]);info.size=len(b);info.mtime=0;info.mode=0o644
  tar.addfile(info,io.BytesIO(b))
with tarfile.open(archive,"r:xz") as tar:
 entries=tar.getmembers();assert len(entries)==len(members)
 for entry,item in zip(entries,members):
  check();assert entry.name==item["archive_name"]
  assert tar.extractfile(entry).read()==(OUT/item["path"]).read_bytes()
data=archive.read_bytes();archive_pin=dict(path=archive.name,**pin(data));parts=[]
for index,start in enumerate(range(0,len(data),196608)):
 part=put("parts/CORE_ORIGINALS.part"+str(index).zfill(4)+".bin",data[start:start+196608])
 part.update(offset=start,index=index);parts.append(part);public.append({k:v for k,v in part.items() if k not in ("offset","index")})
assert b"".join((OUT / x["path"]).read_bytes() for x in parts)==data
public.append(put("ARCHIVE_PARTS.json",dict(archive=archive_pin,part_size=196608,parts=parts,byte_concatenation_verified=True,
 archive_members_readback_equal=True,archive_preserved=True)))
usage=dict(wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,original_bytes_read=read_bytes,
 original_member_bytes=sum(x["bytes"] for x in members),archive_bytes=len(data),no_scientific_execution=True,
 measurement_scope="through archive/parts verification; final wrapper writes follow within outer H budget")
public.append(put("PACKAGE_USAGE.json",usage))
readme="""# Actual Native core constructor interoperability
The frozen external harness built and its six fixed cases completed with actual H0, complete durable logs and double EOF. Native source, external locks and binary remained equal at recorded boundaries.
This package preserves all core build/readback reservations/results/stdout/stderr, actual authorizations and sealed compile receipt, fixed inputs/bindings and verification code, relevant admitted lock and frozen controller source archive.
The 109 continuation words and target digest/constructor readback passed. The declared zero-reward probe is retained as such. Full joint graph execution, Native numerical error bounds, selector optimality, real backend and general recursive NDU remain unverified.
The executable remains at its original path with full bytes/SHA identity; its 42 MB payload is not duplicated in this public archive. Native source is pinned by its existing commit and original manifests.
Seal had a fixed outer cap but its original source did not record measured internal wall/CPU/RSS; these are unknown, not zero.
Only named completed core evidence is copied, with per-file before/after checks. No active state target is read. No Cargo, Native harness, model, LP or solver was rerun by packaging.
All raw H service fields are saved privately; public H receipts are whitelist projections. Prior failures and all original results remain unchanged.
Reassemble fixed 196608-byte parts in order and verify the archive SHA; the original archive is also retained locally.
"""
public.append(put("README.md",readme))
text_names=[x["path"] for x in public if not x["path"].endswith(".bin")]
groups=[text_names+["PUBLICATION_GROUPS.json","MANIFEST.json"]]+[[x["path"] for x in parts[i:i+8]] for i in range(0,len(parts),8)]
line_by={x["path"]:x["lines"] for x in public};line_by.update({"PUBLICATION_GROUPS.json":1,"MANIFEST.json":1})
assert all(sum(line_by[name] for name in group)<500 for group in groups)
public.append(put("PUBLICATION_GROUPS.json",dict(groups=groups,lines=[sum(line_by[name] for name in g) for g in groups])))
manifest=put("MANIFEST.json",dict(schema="hepta.native-core-readback.public-evidence-package.v1",files=public,
 archive=archive_pin,original_member_count=len(members),all_original_bytes_readback_equal=True))
print(json.dumps(dict(root=str(OUT),manifest=manifest,archive=archive_pin,parts=len(parts),original_members=len(members),
 usage=usage,public_files=len(public)+1,Cargo_calls=0),sort_keys=True),flush=True)
