"""Archive completed export plus isolated inputs as opaque, deduplicated bytes."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time,zipfile
R=Path("/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1")
wall=time.monotonic();os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(30,31))
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(128*1024**2,128*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
signal.alarm(40)
D=R/"delivery_complete_v1";D.mkdir(mode=0o700,exist_ok=False)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(p,expected=None):
 assert p.is_file() and not p.is_symlink() and p.stat().st_nlink==1
 b=p.read_bytes()
 assert len(b)<=4*1024**2
 if expected is not None:assert pin(b)==expected
 return b
def jbytes(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def save(n,x):
 b=jbytes(x);assert len(b)<=4*1024**2
 with (D/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
protocol_raw=read(R/"PROTOCOL_FROZEN.json",dict(bytes=5502,sha256="36a989d9af5061992af1d629bca501b3e5f31715afb36bdd0b8858bb4b64e5d1"))
protocol=json.loads(protocol_raw)
selected_raw=read(R/"allowed_inputs/SELECTED_INPUT_IDENTITIES.json",dict(bytes=486663,sha256="2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30"))
selected=json.loads(selected_raw)
outmanifest_raw=read(R/"export_once/OUTPUT_MANIFEST.json",dict(bytes=96498,sha256="7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26"))
outmanifest=json.loads(outmanifest_raw)
objects={};entries=[]
def add(name,ident=None):
 p=R/name;b=read(p,ident);v=pin(b)
 entries.append(dict(path=name,**v))
 objects.setdefault(v["sha256"],dict(path=p,bytes=v["bytes"]))
for n,v in protocol["sources"].items():add(n,v)
add("PROTOCOL_FROZEN.json",pin(protocol_raw))
add("SELECTED_INPUT_IDENTITIES.json",pin(selected_raw))
add("allowed_inputs/SELECTED_INPUT_IDENTITIES.json",pin(selected_raw))
add("OPAQUE_PREPARATION.json",dict(bytes=210472,sha256="0e2a229996e3c5808ec98086ae6b8c245dfee1a7198b21ea67ba21cd6f8164e9"))
refs=[r for c in selected["cases"] for r in c["roles"].values()]+list(selected["common"].values())+list(selected["source_refs"].values())
unique={r["sha256"]:{k:r[k] for k in ("bytes","sha256")} for r in refs}
assert len(unique)==1254 and sum(v["bytes"] for v in unique.values())==32809778
for sha,v in sorted(unique.items()):add("allowed_inputs/objects/"+sha,v)
for v in outmanifest:add("export_once/"+v["name"],{k:v[k] for k in ("bytes","sha256")})
add("export_once/OUTPUT_MANIFEST.json",pin(outmanifest_raw))
add("saved_output_review_v1/RESULT.json",dict(bytes=46049,sha256="52eca4ac277743b1e02ba81140380af1911706df2279304380d776766095a040"))
add("saved_output_review_v1/START.json")
assert len({e["path"] for e in entries})==len(entries)
assert sum(e["bytes"] for e in entries)<128*1024**2
manifest=dict(schema="hepta.opaque.reproduction-bundle.v1",scope="isolated development177 own inputs and completed export only",
 source_commit="701bbc3596a9d1679d8ae8f79bc8e8a3b9c08a7f",files=entries,
 restore="each files[].path takes bytes from objects/<sha256>; preserve existing once locks when reviewing original event",
 no_original_whole_source_archive_included=True,independent_payloads_included=False,
 Actor=0,DP=0,LP=0,head_forward=0,new_candidates=0)
mb=jbytes(manifest);assert len(mb)<=4*1024**2
name="Hepta_Reward147_Development177_Own_Inputs_Completed_Export_20261221_0b80.private.zip"
zp=D/name
with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 z.writestr("BUNDLE_MANIFEST.json",mb)
 for sha,v in sorted(objects.items()):
  b=read(v["path"],dict(bytes=v["bytes"],sha256=sha));z.writestr("objects/"+sha,b)
  assert time.process_time()<27 and time.monotonic()-wall<35
with zp.open("rb") as f:os.fsync(f.fileno())
with zipfile.ZipFile(zp) as z:
 assert z.testzip() is None and len(z.infolist())==len(objects)+1
 assert z.read("BUNDLE_MANIFEST.json")==mb
 for sha,v in objects.items():assert pin(z.read("objects/"+sha))==dict(bytes=v["bytes"],sha256=sha)
archive=pin(zp.read_bytes());assert archive["bytes"]<=128*1024**2
receipt=dict(complete=True,path=str(zp),archive=archive,manifest=pin(mb),logical_files=len(entries),unique_objects=len(objects),
 logical_bytes=sum(e["bytes"] for e in entries),unique_bytes=sum(x["bytes"] for x in objects.values()),
 full_zip_crc_and_member_SHA_verified=True,scientific_reexecution=False,library_status="quota_full; not uploaded",
 CPU_before_receipt=time.process_time(),wall_before_receipt=time.monotonic()-wall)
save("ARCHIVE_RECEIPT.json",receipt)
print(json.dumps(receipt,sort_keys=True),flush=True);signal.alarm(0)
