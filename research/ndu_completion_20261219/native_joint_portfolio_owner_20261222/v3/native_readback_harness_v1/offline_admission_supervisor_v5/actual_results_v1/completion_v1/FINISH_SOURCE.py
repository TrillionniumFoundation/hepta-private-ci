"""Finish only a saved byte-package tail; do not rerun copy, archive creation, or inventory."""
import hashlib,json,os,resource,stat,sys,time
from pathlib import Path
p=json.load(sys.stdin);START=time.monotonic();CPU=time.process_time()
ROOT=Path("/home/qian-qi/.cache/ndu-native-offline-admission-execution-review-282018167c22-v5")
OUT=ROOT/"completion_v1";OUT.mkdir(exist_ok=False,mode=0o700)
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216));public=[];read_bytes=0
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(path,cap):
 global read_bytes
 if time.monotonic()-START>=20:raise RuntimeError("BYTE_TAIL_TIME_CAP")
 info=path.lstat()
 if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>cap:raise ValueError("REGULAR_BOUNDED_FILE")
 b=path.read_bytes();after=path.lstat()
 if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("BYTE_SOURCE_CHANGED")
 read_bytes+=len(b);return b
def item(name,expected=None):
 b=read(ROOT/name,16777216)
 if expected is not None and pin(b)!=expected:raise ValueError("EXISTING_BYTES_PIN:"+name)
 return dict(path=name,**pin(b),lines=0 if name.endswith(".bin") else b.count(b"\n"))
def put(name,value):
 b=value if isinstance(value,bytes) else value.encode() if isinstance(value,str) else (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()
 path=OUT/name
 with path.open("xb") as h:h.write(b);h.flush();os.fsync(h.fileno())
 row=dict(path="completion_v1/"+name,**pin(b),lines=b.count(b"\n"));public.append(row);return row
archive=read(ROOT/"EXECUTION_ORIGINALS.tar.xz",16777216)
assert pin(archive)==dict(bytes=2407940,sha256="6bda9b787a23bac58e4ae45d9a96e4d04ba983666dd39171ace4126d5fc39573")
count=(len(archive)+196607)//196608
names=["EXECUTION_ORIGINALS.part"+str(i).zfill(4)+".bin" for i in range(count)]
assert sorted(x.name for x in (ROOT/"parts").iterdir())==names
parts=[];offset=0
for index,name in enumerate(names):
 b=read(ROOT/"parts"/name,196608)
 assert b==archive[offset:offset+196608]
 row=dict(path="parts/"+name,**pin(b),lines=0,index=index,offset=offset)
 parts.append(row);public.append({k:v for k,v in row.items() if k not in ("index","offset")});offset+=len(b)
assert offset==len(archive)
public.append(item("ORIGINAL_MEMBERS.json",dict(bytes=25311,sha256="48fe0c138575300a3c24dbb3ea417f2b41d6b8a3091bdfc6b45abce9acbeb06c")))
public.append(item("SUMMARY.json",dict(bytes=7575,sha256="4089666fe64782a2b464a682dda18682b6a26afcf6f630ef9dff0c9fa1c0a47f")))
source=read(ROOT/"PACKAGE_SOURCE.py",65536);assert source.decode()==p["failed_writer"]
public.append(dict(path="PACKAGE_SOURCE.py",**pin(source),lines=source.count(b"\n")))
for stage,expected in p["phase_pins"].items():public.append(item(stage+".RESULT.json",expected))
for name,text in p["texts"].items():
 b=read(ROOT/name,65536);assert b==text.encode();public.append(dict(path=name,**pin(b),lines=b.count(b"\n")))
put("FINISH_SOURCE.py",p["writer"]);put("ORIGINAL_PACKAGE_FAILURE.json",p["failure"])
put("ARCHIVE_PARTS.json",dict(archive=dict(path="EXECUTION_ORIGINALS.tar.xz",**pin(archive)),part_size=196608,
 parts=parts,all_existing_parts_equal_corresponding_archive_bytes=True,archive_recreated=False,
 original_member_readback="Original attempt reached subsequent line 97 only after all archive-member byte comparisons; its later TypeError is retained, not recast as original success."))
put("README.md","""# v5 public evidence completion
Artifact root is the parent directory of completion_v1.
The first byte-package job failed in its final part-comparison expression. Its exit, traceback and source remain intact.
This independent tail verified all 13 existing parts byte-for-byte against the fixed existing archive; no original files were recopied and no archive or inventory was regenerated.
The original scientific facts remain: prepare and core success, state FILE_COUNT_LIMIT failure, no Native or build. State native_after and state lock admission are absent.
Use ARCHIVE_PARTS.json in this directory; public MANIFEST file paths are relative to artifact_root.
Full raw H service replies remain private. The first failed package has no recorded internal CPU/RSS/wall result because it failed before writing that record; its declared H budget and actual terminal are retained.
""")
put("PACKAGE_USAGE.json",dict(wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,
 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,bytes_read=read_bytes,
 measurement_scope="through this snapshot; final manifest/private-checkpoint writes follow; outer H bounds whole tail",
 Cargo_calls=0,Native_calls=0,archive_creation_calls=0,inventory_calls=0,original_copy_calls=0,
 previous_failed_package_exact_internal_usage_available=False,previous_declared_H_seconds=60))
groups=[[x["path"] for x in public if not x["path"].endswith(".bin")]+["completion_v1/PUBLICATION_GROUPS.json","completion_v1/MANIFEST.json"]]
groups.extend([x["path"] for x in parts[i:i+8]] for i in range(0,len(parts),8))
line_map={x["path"]:x["lines"] for x in public};line_map.update({"completion_v1/PUBLICATION_GROUPS.json":1,"completion_v1/MANIFEST.json":1})
assert all(sum(line_map[n] for n in g)<500 for g in groups)
put("PUBLICATION_GROUPS.json",dict(groups=groups,lines=[sum(line_map[n] for n in g) for g in groups]))
private=Path("/home/qian-qi/.cache/ndu-native-interoperability-private-review-282018167c22-v1")
private.mkdir(exist_ok=True,mode=0o700);private_path=private/"CHECKPOINT_V6_BUILDER3_BYTEPACK_01.private.json"
private_bytes=(json.dumps(p["private"],sort_keys=True,separators=(",",":"))+"\n").encode()
with private_path.open("xb") as h:os.chmod(private_path,0o600);h.write(private_bytes);h.flush();os.fsync(h.fileno())
manifest=put("MANIFEST.json",dict(schema="hepta.native-v5.public-evidence-completion.v1",artifact_root=str(ROOT),
 files=public.copy(),original_package_success=False,completion_scope="Existing archive and parts only; retained original byte-package failure",
 archive=dict(path="EXECUTION_ORIGINALS.tar.xz",**pin(archive)),original_member_count=69,parts=count))
print(json.dumps(dict(manifest=manifest,artifact_root=str(ROOT),archive=pin(archive),parts=count,
 group_lines=[sum(line_map[n] for n in g) for g in groups],private_checkpoint=dict(path=str(private_path),**pin(private_bytes)),
 Cargo_calls=0,archive_creation_calls=0,inventory_calls=0),sort_keys=True),flush=True)
