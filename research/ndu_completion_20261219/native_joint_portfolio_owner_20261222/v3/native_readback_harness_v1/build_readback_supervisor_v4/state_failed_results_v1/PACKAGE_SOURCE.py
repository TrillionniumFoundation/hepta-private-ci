"""Package actual failed state build originals; no replay."""
import fcntl,hashlib,io,json,os,resource,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);START=time.monotonic();CPU=time.process_time()
BASE=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v4")
ROOT=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6/execution_v1");OWN=ROOT/"build_readback_v4"
OUT=Path("/home/qian-qi/.cache/ndu-native-build-readback-execution-review-282018167c22-v4/state_failed_delivery_v1")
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



directory=OWN/"build_state_id"
data=read(directory/"RESULT.json");assert pin(data)==p["result_pin"]
report=json.loads(data)
assert report["succeeded"] is False and report["compile_receipt_pending_outer_h"] is None
assert report["controller_source_sha256"]=="afbbb1d7eb0ecc78f4879d45649d114a1dae7f0e2b32d1453346d4989bdabeca"
assert [c["name"] for c in report["actual_commands"]]==["git_head_before","git_status_before","cargo_build"]
cargo=report["actual_commands"][-1]
assert cargo["returncode"]==-15 and cargo["stop_reason"]=="SAMPLED_STORAGE_STOP" and cargo["complete_double_eof"]
expected={"RESULT.json":p["result_pin"]}
for command in report["actual_commands"]:
 for stream in command["streams"].values():
  assert Path(stream["path"]).parent==directory
  expected[Path(stream["path"]).name]={k:stream[k] for k in ("bytes","sha256")}
children=sorted(directory.iterdir());assert len(children)<=32
for path in children:copy(path,"state_failed/"+path.name,expected.get(path.name))
copy(BASE/"AUTHORIZATION_build_state_id.json","state_failed/AUTHORIZATION_build_state_id.json",dict(bytes=3039,sha256="57e4dc5d27b9d92509bad4ed9471394fd7bdb7e1bd2809d1e227f0d823c084a4"))
copy(BASE/"SOURCE_MANIFEST.json","state_failed/CONTROLLER_SOURCE_MANIFEST.json",dict(bytes=2465,sha256="afbbb1d7eb0ecc78f4879d45649d114a1dae7f0e2b32d1453346d4989bdabeca"))
copy(BASE/"FULL_SOURCE.tar.xz","state_failed/FROZEN_CONTROLLER_SOURCE.tar.xz",dict(bytes=21580,sha256="7f1ebdc0b24b55ee792fa851258cc40fe365c1e9f7f93ea61e57b4dd1ae528f6"))
for name in ("Cargo.toml","Cargo.lock","LOCK_ADMISSION.json"):
 identity=report["evidence"]["locks_before"]["state_id"][name]
 copy(Path(identity["path"]),"state_failed/admitted_lock/"+name,{k:identity[k] for k in ("bytes","sha256")})
private_records=[]
for item in p["private_files"]:
 path=Path(item["path"]);private_data=(json.dumps(item["value"],sort_keys=True,separators=(",",":"))+"\n").encode()
 with path.open("xb") as h:
  os.chmod(path,0o600);h.write(private_data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==private_data
 private_records.append(dict(path=str(path),**pin(private_data)))
summary=dict(p["summary"]);summary.update(actual_result=report,private_records=private_records,
 preserved_output_scope="All completed failed-stage files copied; failed target tree retained and not inventoried or deleted",
 latest_scan_scope="Last completed saved sample from original failure; not a new terminal directory count",
 Native_after_recorded=False,locks_after_recorded=False,binary_admitted=False,
 subsequent_seal_or_readback_launched=False,replays=0,
 package_execution=dict(Cargo=0,Native=0,tests=0,solver=0,model=0,resource_inventory=0))
phase={"build_state_id":report}
public.append(put("SUMMARY.json",summary));public.append(put("PUBLIC_H_TERMINALS.json",p["terminals"]));public.append(put("PACKAGE_SOURCE.py",p["writer"]))
for stage in phase:
 b=(OUT/"originals/state_failed/RESULT.json").read_bytes()
 public.append(put(stage+".RESULT.json",b))
for name,text in p["texts"].items():public.append(put(name,text))
public.append(put("ORIGINAL_MEMBERS.json",dict(member_count=len(members),members=members)))
archive=OUT/"STATE_FAILED_ORIGINALS.tar.xz"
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
 part=put("parts/STATE_FAILED_ORIGINALS.part"+str(index).zfill(4)+".bin",data[start:start+196608])
 part.update(offset=start,index=index);parts.append(part);public.append({k:v for k,v in part.items() if k not in ("offset","index")})
assert b"".join((OUT / x["path"]).read_bytes() for x in parts)==data
public.append(put("ARCHIVE_PARTS.json",dict(archive=archive_pin,part_size=196608,parts=parts,byte_concatenation_verified=True,
 archive_members_readback_equal=True,archive_preserved=True)))
usage=dict(wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,original_bytes_read=read_bytes,
 original_member_bytes=sum(x["bytes"] for x in members),archive_bytes=len(data),no_scientific_execution=True,
 measurement_scope="through archive/parts verification; final wrapper writes follow within outer H budget")
public.append(put("PACKAGE_USAGE.json",usage))
readme="""# Actual state-id harness build stopped at storage threshold
The unique authorized state build failed: actual H exit 1 with complete durable logs and both EOFs. Cargo received SIGTERM after the existing sampled 6 GiB stop threshold was crossed. The recorded failure cause is storage stopping; compilation success was not established.
All stage reservations, commands, raw stdout/stderr and original RESULT are preserved with actual AUTH, frozen controller source and pre-admitted external manifest/lock. The old target tree remains untouched; this package does not inventory, remove, resume or rebuild it.
The last completed saved sample is 6445828436 bytes / 68701 files / 13627 directories. It is not a post-exit current-tree measurement. The original RESULT did not reach Native-after or locks-after capture and produced no admitted binary or compile receipt.
State seal and six-case readback were not launched. Successful core readback belongs to the earlier profile and retains its original scope and evidence.
Public H fields are whitelist projections; full raw H messages and the prior core package receipts are preserved privately. Measured original usage remains in RESULT, distinct from this byte-copy package's small archival cost.
The complete Cargo stderr is inside the archive unchanged and is also split into bounded text pieces with an exact concatenation check.
No Cargo, Native, tests, model, LP, solver, cache walk or artifact deletion occurred during this packaging.
Reassemble archive parts in order and check the SHA; the original archive remains locally.
"""
public.append(put("README.md",readme))

stderr=(OUT/"originals/state_failed/cargo_build.stderr").read_bytes()
rows=stderr.splitlines(keepends=True);stderr_parts=[]
for number,start in enumerate(range(0,len(rows),200)):
 item=put("stderr/cargo_build.part"+str(number).zfill(4)+".txt",b"".join(rows[start:start+200]))
 public.append(item);stderr_parts.append(item)
assert b"".join((OUT/x["path"]).read_bytes() for x in stderr_parts)==stderr
public.append(put("STDERR_PARTS.json",dict(original=pin(stderr),parts=stderr_parts,byte_concatenation_verified=True)))
text_names=[x["path"] for x in public if not x["path"].endswith(".bin")]
line_by={x["path"]:x["lines"] for x in public};line_by.update({"PUBLICATION_GROUPS.json":1,"MANIFEST.json":1})
groups=[];group=[];count=0
for name in text_names+["PUBLICATION_GROUPS.json","MANIFEST.json"]:
 n=line_by[name]
 assert n<500
 if group and count+n>=490:groups.append(group);group=[];count=0
 group.append(name);count+=n
if group:groups.append(group)
groups.extend([[x["path"] for x in parts[i:i+8]] for i in range(0,len(parts),8)])
assert all(sum(line_by[name] for name in group)<500 for group in groups)
public.append(put("PUBLICATION_GROUPS.json",dict(groups=groups,lines=[sum(line_by[name] for name in g) for g in groups])))
manifest=put("MANIFEST.json",dict(schema="hepta.native-state-build-failure.public-evidence-package.v1",files=public,
 archive=archive_pin,original_member_count=len(members),all_original_bytes_readback_equal=True))
print(json.dumps(dict(root=str(OUT),manifest=manifest,archive=archive_pin,parts=len(parts),original_members=len(members),
 usage=usage,public_files=len(public)+1,Cargo_calls=0),sort_keys=True),flush=True)
