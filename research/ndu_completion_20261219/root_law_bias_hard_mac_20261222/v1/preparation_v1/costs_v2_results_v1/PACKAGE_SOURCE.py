"""Package completed S1 evidence; no scientific imports or calculations."""
import hashlib,io,json,os,resource,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin)
BASE=Path("/home/qian-qi/.cache/ndu-hard-mac-preparation-282018167c22-v2")
SOURCE=BASE/"results_v1/costs-v1";OUT=BASE/"costs_delivery_v1";PRIVATE=BASE/"costs_delivery_private_v1"
START=time.monotonic();CPU=time.process_time();PART=196608;READ_CAP=20<<20;WRITE_CAP=64<<20
M=dict(bytes=2802,sha256="8b8f63893f260bc33e30415a8110eb92b769f2ba3984af84fabf7fc2ee49b030")
P=dict(bytes=90793,sha256="dfa5119dc7c1430c3167f31d55a5aaab7a0b7f7c06964e2ffd40c62c86909f72")
read_bytes=written_bytes=0;records=[];states={}
def check():
 if time.monotonic()-START>80:raise RuntimeError("DELIVERY_TIME_CAP")
def ident(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def encode(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read(path,pin):
 global read_bytes
 check();a=path.lstat()
 if not stat.S_ISREG(a.st_mode) or a.st_size>(4<<20):raise ValueError("BOUNDED_REGULAR_ORIGINAL")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 with os.fdopen(fd,"rb") as h:data=h.read((4<<20)+1)
 z=path.lstat();fields=("st_dev","st_ino","st_mode","st_size","st_mtime_ns","st_ctime_ns")
 if any(getattr(a,k)!=getattr(z,k) for k in fields) or ident(data)!=pin:raise ValueError("ORIGINAL_IDENTITY:"+str(path))
 read_bytes+=len(data)
 if read_bytes>READ_CAP:raise ValueError("READ_CAP")
 states[str(path)]={k:getattr(z,k) for k in fields}
 return data
def no_private(v):
 if isinstance(v,dict):
  bad={"launch_nonce","nonce","session_id","session_token","access_token","api_key","account_id","ssh_target"}
  if any(k.lower() in bad for k in v):raise ValueError("PRIVATE_SERVICE_FIELD")
  for x in v.values():no_private(x)
 elif isinstance(v,list):
  for x in v:no_private(x)
def put(name,data):
 global written_bytes
 check()
 if isinstance(data,str):data=data.encode()
 if not isinstance(data,bytes):data=encode(data)
 rel=Path(name)
 if rel.is_absolute() or ".." in rel.parts:raise ValueError("RELATIVE_OUTPUT")
 written_bytes+=len(data)
 if written_bytes>WRITE_CAP:raise ValueError("WRITE_CAP")
 path=OUT/rel;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 if path.read_bytes()!=data:raise ValueError("BYTE_READBACK")
 row=dict(path=name,**ident(data),lines=data.count(b"\n") if name.endswith((".py",".md",".json",".stdout",".stderr")) else 0)
 records.append(row);return row
if SOURCE.resolve()!=SOURCE:raise ValueError("CANONICAL_ROOT")
raw=read(SOURCE/"MANIFEST.json",M);manifest=json.loads(raw)
if len(manifest["files"])!=23 or manifest["files"]["PARENT_RESULT.json"]!=P:raise ValueError("FIXED_ORIGINALS")
original={"MANIFEST.json":raw};pins={"MANIFEST.json":M}
for name,pin in sorted(manifest["files"].items()):
 rel=Path(name)
 if rel.is_absolute() or ".." in rel.parts:raise ValueError("RELATIVE_ORIGINAL")
 original[name]=read(SOURCE/rel,pin);pins[name]=pin
 if name.endswith(".json"):no_private(json.loads(original[name]))
 if name.endswith(".jsonl"):
  for line in original[name].splitlines():no_private(json.loads(line))
if sum(v["bytes"] for v in manifest["files"].values())!=manifest["actual_bytes"]:raise ValueError("ORIGINAL_TOTAL")
parent=json.loads(original["PARENT_RESULT.json"]);worker=json.loads(original["worker/RESULT.json"]);driver=json.loads(original["worker/DRIVER_RESULT.json"])
if not(parent["passed"] is True and parent["child_exit_code"]==0 and parent["first_error"] is None):raise ValueError("ORIGINAL_PARENT_FAILED")
OUT.mkdir(exist_ok=False,mode=0o700);PRIVATE.mkdir(exist_ok=True,mode=0o700)
put("PACKAGE_SOURCE.py",p["writer"]);put("ORIGINAL_MANIFEST.json",raw);put("PARENT_RESULT.json",original["PARENT_RESULT.json"])
costs={}
for seed in (7103,8207,9301):
 name="COST_"+str(seed)+".json";data=original["worker/"+name];put(name,data);c=json.loads(data)
 costs[str(seed)]={k:c[k] for k in ("schema","seed","rows","complete","cost_reference","gradient_work","actual_qplus_gradient_claimed",
  "new_LP_calls","new_endpoint_calls","new_reverse_API_calls","upstream_reverse_API_calls","original_gradient_source")}
 costs[str(seed)].update(whole_model_identity=c["model_roles"]["STEP600_whole_file_identity"],
  full_original_file=dict(path=name,**pins["worker/"+name]),cost_vector_entries=len(c["cost_gradient"]))
inputs=put("INPUT_IDENTITIES.json",dict(schema="hepta.hard-mac.S1-input-extraction.v1",source=P,
 before=parent["before"]["inputs"],after=parent["after"]["inputs"],original_worker_observed_input_pins=worker["observed_input_pins"],
 scope="Copied saved JSON only; no listed original input file reopened."))
runtime=put("SOURCE_RUNTIME_IDENTITIES.json",dict(schema="hepta.hard-mac.S1-source-runtime-extraction.v1",source=P,
 before={k:parent["before"][k] for k in ("source","runtime")},after={k:parent["after"][k] for k in ("source","runtime")},
 scope="Copied saved observations; no new source/runtime recheck."))
put("S1_H_TERMINAL.json",p["terminal"]);put("S1_H.stdout",p["stdout"]);put("S1_H.stderr",p["stderr"])
summary=dict(schema="hepta.hard-mac.S1-cost-evidence-summary.v1",kind="READ_ONLY_EXTRACTION_OF_COMPLETED_RESULTS",
 original_manifest=M,original_PARENT_RESULT=P,
 original_parent={k:parent[k] for k in ("schema","phase","passed","child_exit_code","timed_out","first_error","adopted",
  "source_and_runtime_unchanged","parent_CPU_through_checks_ns","wall_through_checks_ns","kernel_parent_rusage","cost_scope")},
 original_parent_verification=parent["verification"],
 original_worker={k:worker[k] for k in ("schema","passed","failure","completed_seeds","work","wall_before_result_ns","cpu_before_result_ns",
  "new_model_calls","new_reverse_API_calls","new_LP_calls","new_endpoint_calls","all_15360_anchor_errors_retained","actual_qplus_gradient_claimed",
  "upstream_reverse_API_calls","holdout_read","production_adopted")},
 original_child_driver={k:driver[k] for k in ("schema","phase","passed","first_error","worker_called","source_and_runtime_unchanged",
  "wall_through_final_checks_ns","cpu_through_final_checks_ns","cost_scope")},
 per_seed=costs,original_input_observations=dict(before_count=len(parent["before"]["inputs"]),after_count=len(parent["after"]["inputs"]),
  worker_observed_count=len(worker["observed_input_pins"]),full_input_fields=inputs,full_source_runtime_fields=runtime),
 delivery_science_calls=dict(cost_recomputations=0,model_calls=0,LP_calls=0,NPZ_opens=0,scientific_module_imports=0),
 original_usage_scope_warning="Worker/child-driver/parent measurements overlap; do not add blindly. Parent saved-vector recomputations are original work, not repeated here.")
summary_data=encode(summary)
if len(summary_data)>65536:raise ValueError("SUMMARY_CAP")
put("SUMMARY.json",summary_data)
members=[dict(path=n,**pins[n],source_mode=states[str(SOURCE/n)]["st_mode"]) for n in sorted(original)]
put("ORIGINAL_MEMBERS.json",dict(schema="hepta.hard-mac.S1-original-inventory.v1",count=len(members),source_root=str(SOURCE),
 total_bytes=sum(r["bytes"] for r in members),members=members,includes_listed_23_and_manifest=True,archive_contents="original bytes only"))
archive=OUT/"COSTS_ORIGINALS.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for row in members:
  check();data=original[row["path"]];info=tarfile.TarInfo(row["path"]);info.size=len(data);info.mode=0o644;info.mtime=0;tar.addfile(info,io.BytesIO(data))
with archive.open("rb") as h:os.fsync(h.fileno())
data=archive.read_bytes();written_bytes+=len(data)
if written_bytes>WRITE_CAP:raise ValueError("ARCHIVE_CAP")
with tarfile.open(archive,"r:xz") as tar:
 found=tar.getmembers()
 if len(found)!=len(members):raise ValueError("MEMBER_COUNT")
 for item,row in zip(found,members):
  check()
  if item.name!=row["path"] or not item.isfile() or tar.extractfile(item).read()!=original[row["path"]]:raise ValueError("MEMBER_BYTES")
records.append(dict(path=archive.name,**ident(data),lines=0));parts=[]
for offset in range(0,len(data),PART):
 row=put("parts/COSTS_ORIGINALS.part"+str(len(parts)).zfill(4)+".bin",data[offset:offset+PART])
 parts.append(dict(**row,offset=offset))
if b"".join((OUT/r["path"]).read_bytes() for r in parts)!=data:raise ValueError("PART_BYTES")
put("ARCHIVE_PARTS.json",dict(schema="hepta.binary-archive-parts.v1",archive=dict(path=archive.name,**ident(data)),part_bytes=PART,
 parts=parts,all_nonfinal_parts_exact_size=True,concat_byte_equal=True,archive_original_retained=True))
for path,old in states.items():
 now=os.lstat(path)
 if any(getattr(now,k)!=v for k,v in old.items()):raise ValueError("ORIGINAL_CHANGED_AT_END")
put("BYTE_READBACK.json",dict(original_files_pinned=len(original),original_bytes_read=read_bytes,all_archive_members_byte_equal=True,
 all_parts_concat_byte_equal=True,all_original_stat_identities_unchanged=True,original_results_overwritten=False,
 scientific_modules_imported=False,cost_recomputations=0,model_calls=0,LP_calls=0,NPZ_opens=0))
put("README_ZH.md",p["readme"])
put("PACKAGING_USAGE.json",dict(scope="Byte packaging only; later outer H closure excluded",wall_seconds=time.monotonic()-START,
 parent_cpu_seconds=time.process_time()-CPU,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,original_bytes_read=read_bytes,
 bytes_written_before_usage=written_bytes,H_seconds=90,program_seconds=80,memory_bytes=536870912,CPU_percent=100,
 output_cap_bytes=WRITE_CAP,cost_recomputations=0,model_calls=0,LP_calls=0,NPZ_opens=0))
names=[r["path"] for r in records if r["path"]!=archive.name and not r["path"].startswith("parts/")]
groups=[names+["PUBLICATION_GROUPS.json","MANIFEST.json"]]+[[r["path"] for r in parts[i:i+8]] for i in range(0,len(parts),8)]
lines=sum(r["lines"] for r in records if r["path"] in names)+2
if lines>=500:raise ValueError("TEXT_COMMIT_LINE_CAP")
put("PUBLICATION_GROUPS.json",dict(groups=groups,group_changed_lines=[lines]+[0]*(len(groups)-1),
 standalone_large_archive_not_for_direct_Git=archive.name,part_size_bytes=PART))
put("MANIFEST.json",dict(schema="hepta.hard-mac.S1-evidence-delivery-manifest.v1",scope="Original archive/copies/bounded extraction; no new science",
 original_manifest=M,original_member_count=24,files=records.copy(),archive_original_retained=True,publication_groups=groups,outer_delivery_H_terminal_required=True))
private_path=PRIVATE/"S1_H_OBSERVATIONS_01.private.json"
with private_path.open("xb") as h:os.chmod(private_path,0o600);h.write(encode(p["private_source_H"]));h.flush();os.fsync(h.fileno())
def file_id(path):return dict(path=str(path),**ident(path.read_bytes()))
result=dict(delivery_root=str(OUT),manifest=file_id(OUT/"MANIFEST.json"),summary=file_id(OUT/"SUMMARY.json"),
 original_members=file_id(OUT/"ORIGINAL_MEMBERS.json"),archive=file_id(archive),parts_manifest=file_id(OUT/"ARCHIVE_PARTS.json"),
 part_count=len(parts),part_size_bytes=PART,original_member_count=24,public_files=len(records),
 private_source_H_observations=file_id(private_path),all_archive_members_byte_equal=True,all_parts_concat_byte_equal=True,
 cost_recomputations=0,model_calls=0,LP_calls=0,NPZ_opens=0,publication_group_lines=[lines]+[0]*(len(groups)-1))
with (OUT/"DELIVERY.json").open("x") as h:json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True))
