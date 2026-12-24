"""Package existing v5 execution and bounded readonly diagnostics; no replay."""
import fcntl,hashlib,io,json,os,resource,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);START=time.monotonic();CPU=time.process_time()
BASE=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v5");ROOT=BASE/"execution_v1"
OUT=Path("/home/qian-qi/.cache/ndu-native-offline-admission-execution-review-282018167c22-v5")
DIAG=Path("/home/qian-qi/.cache/ndu-native-offline-admission-resource-diagnostic-282018167c22-v5")
META=Path("/home/qian-qi/.cache/ndu-native-fixed-archive-metadata-282018167c22-v1")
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
fd=os.open(ROOT/"OWNER.lock",os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
try:
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 phase={}
 for stage in ("prepare_owned","core_metadata","state_id_metadata"):
  directory=ROOT/"stages"/stage
  for source in sorted(directory.iterdir()):
   expected=p["pins"][stage] if source.name=="RESULT.json" else None
   b=copy(source,"v5/stages/"+stage+"/"+source.name,expected)
   if source.name=="RESULT.json":phase[stage]=json.loads(b)
  copy(BASE/("AUTHORIZATION_"+stage+".json"),"v5/AUTHORIZATION_"+stage+".json")
 for name in ("CACHE_COPY.json","CACHE_PROGRESS.jsonl","CACHE_SELECTION.json"):
  copy(ROOT/name,"v5/"+name)
 copy(BASE/"SOURCE_MANIFEST.json","v5/SOURCE_MANIFEST.json",dict(bytes=2929,sha256="96344eb4867fc502ddb55cd3815f4e091b0c7444e5fda93f58a147b1f90b5c94"))
 for name in ("Cargo.toml","Cargo.lock","LOCK_ADMISSION.json"):
  copy(ROOT/"harness/prepared_v1/core"/name,"v5/core_lock_admitted/"+name)
 copy(ROOT/"harness/prepared_v1/state_id/Cargo.lock","v5/state_lock_snapshot_NOT_ADMITTED/Cargo.lock")
 for directory,label in ((DIAG,"resource_diagnostic"),(META,"archive_metadata")):
  manifest=json.loads(read(directory/"MANIFEST.json"))
  for item in manifest["files"]:
   copy(directory/item["path"],label+"/"+item["path"],{k:item[k] for k in ("bytes","sha256")})
  copy(directory/"MANIFEST.json",label+"/MANIFEST.json")
  if len(members)>100:raise ValueError("MEMBER_COUNT_CAP")
 # Every source is copied before releasing the cooperative v5 owner lock.
finally:os.close(fd)
assert phase["prepare_owned"]["succeeded"] is True and phase["core_metadata"]["succeeded"] is True
assert phase["state_id_metadata"]["succeeded"] is False
command=phase["state_id_metadata"]["actual_commands"][-1]
assert command["name"]=="cargo_metadata" and command["stop_reason"]=="FILE_COUNT_LIMIT" and command["returncode"]==-15
assert "native_after" not in phase["state_id_metadata"]["evidence"]
summary=dict(p["summary"])
summary.update(state_failure_first=phase["state_id_metadata"]["failure"],
 phase_usage={k:v["usage"] for k,v in phase.items()},
 actual_state_Cargo_returncode=-15,last_completed_state_scan_is_not_final_count=True,
 state_native_after_verified=False,state_LOCK_ADMISSION_obtained=False,
 state_lock_snapshot_is_not_admitted=True,original_results_unchanged=True,
 package_calls=dict(Cargo=0,build=0,Native=0,tests=0,model=0,LP=0,archive_inventory_reexecuted=0),
 prior_resource_diagnostic_is_separate_observation=True,prior_archive_metadata_is_separate_observation=True)
public.append(put("SUMMARY.json",summary));public.append(put("PACKAGE_SOURCE.py",p["writer"]))
for stage in phase:
 b=(OUT/"originals/v5/stages"/stage/"RESULT.json").read_bytes()
 public.append(put(stage+".RESULT.json",b))
for name,text in p["texts"].items():public.append(put(name,text))
public.append(put("ORIGINAL_MEMBERS.json",dict(member_count=len(members),members=members)))
archive=OUT/"EXECUTION_ORIGINALS.tar.xz"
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
 part=put("parts/EXECUTION_ORIGINALS.part"+str(index).zfill(4)+".bin",data[start:start+196608])
 part.update(offset=start,index=index);parts.append(part);public.append({k:v for k,v in part.items() if k not in ("offset","index")})
assert b"".join((OUT[x["path"]]).read_bytes() for x in parts)==data
public.append(put("ARCHIVE_PARTS.json",dict(archive=archive_pin,part_size=196608,parts=parts,byte_concatenation_verified=True,
 archive_members_readback_equal=True,archive_preserved=True)))
usage=dict(wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,original_bytes_read=read_bytes,
 original_member_bytes=sum(x["bytes"] for x in members),archive_bytes=len(data),no_scientific_execution=True)
public.append(put("PACKAGE_USAGE.json",usage))
readme="""# v5 actual execution evidence
prepare and core metadata succeeded; state metadata failed FILE_COUNT_LIMIT. The entire failed attempt is preserved.
Archive retains exact saved stage files, cache-copy ledger, admitted core lock, explicitly unadmitted state lock snapshot, and both separately completed readonly resource observations.
State has no native_after or state lock admission. The last completed 47163-file sample is not the final stopped-tree count.
No execution or archive inventory was rerun by this byte package. Raw H service replies remain in the private review path; public terminal fields are projections.
Reassemble fixed 196608-byte binary parts in index order and verify the archive SHA before reading. Original archive is also retained locally.
"""
public.append(put("README.md",readme))
text_names=[x["path"] for x in public if not x["path"].endswith(".bin")]
groups=[text_names]+[[x["path"] for x in parts[i:i+8]] for i in range(0,len(parts),8)]
line_by={x["path"]:x["lines"] for x in public}
assert all(sum(line_by[name] for name in group)<500 for group in groups)
public.append(put("PUBLICATION_GROUPS.json",dict(groups=groups,lines=[sum(line_by[name] for name in g) for g in groups])))
manifest=put("MANIFEST.json",dict(schema="hepta.native-offline-admission.public-evidence-package.v5",files=public,
 archive=archive_pin,original_member_count=len(members),all_original_bytes_readback_equal=True))
print(json.dumps(dict(root=str(OUT),manifest=manifest,archive=archive_pin,parts=len(parts),original_members=len(members),
 usage=usage,public_files=len(public)+1,Cargo_calls=0),sort_keys=True),flush=True)
