"""Seal existing COOL-MC evidence; no model import, solver, or new scientific call."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zipfile

START=time.monotonic()
def budget():
    if time.monotonic()-START>90:
        raise TimeoutError("evidence packaging deadline")
def sha(b):
    return hashlib.sha256(b).hexdigest()
def capture(path,maximum=134217728):
    budget()
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>maximum:
            raise ValueError("regular single-link bounded evidence required")
        with os.fdopen(os.dup(fd),"rb") as f:
            raw=f.read(maximum+1)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) or len(raw)!=before.st_size:
            raise ValueError("evidence changed during capture")
        return raw
    finally:
        os.close(fd)
def write(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if capture(path)!=raw:
        raise ValueError("published evidence differs")
def raw_json(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
root=Path(CONFIG["study_root"])
out=root/"evidence_v1"
out.mkdir(mode=0o700)
freeze_raw=capture(root/"SOURCE_FREEZE.json")
if sha(freeze_raw)!=CONFIG["freeze_sha256"]:
    raise ValueError("frozen source mismatch")
freeze=json.loads(freeze_raw)
items={}
def add(name,path,expected=None):
    if name.startswith("/") or ".." in Path(name).parts or name in items:
        raise ValueError("archive member")
    raw=capture(path)
    if expected and (sha(raw)!=expected["sha256"] or ("bytes" in expected and len(raw)!=expected["bytes"])):
        raise ValueError("pinned evidence mismatch "+name)
    items[name]={"path":str(path),"raw":raw,"bytes":len(raw),"sha256":sha(raw)}
    if len(items)>256 or sum(x["bytes"] for x in items.values())>268435456:
        raise ValueError("archive capture quota")
add("SOURCE_FREEZE.json",root/"SOURCE_FREEZE.json",{"sha256":CONFIG["freeze_sha256"]})
for name,digest in freeze["files"].items():
    add("source/"+name,root/name,{"sha256":digest})
add("source/pack_evidence.py",root/"pack_evidence.py",CONFIG["pack_source"])
add("native/NATIVE_CONTINUATION_CLOSURE.private.json",root/"NATIVE_CONTINUATION_CLOSURE.private.json",CONFIG["native_closure"])
add("native/ORIGINAL_CONTINUATION_START_RESPONSE.json",root/"ORIGINAL_CONTINUATION_START_RESPONSE.json",CONFIG["original_start"])
for name,pin in CONFIG["current_native_files"].items():
    add("native/"+name,Path(CONFIG["current_job_root"])/name,pin)
for index,(path,pin) in enumerate(sorted(freeze["inherited_inputs"].items())):
    add("original_timed_out/%02d_%s"%(index,Path(path).name),Path(path),pin)
add("original_12_word/EXACT_REPLAY.zip",Path(CONFIG["original_packet"]["path"]),CONFIG["original_packet"])
for path in sorted((root/"execution_v1").iterdir(),key=lambda p:p.name):
    if not path.is_file() or path.is_symlink():
        raise ValueError("unexpected output member")
    add("execution/"+path.name,path)
result=json.loads(items["execution/RESULT.json"]["raw"])
if result["status"]!="COMPLETE" or result["selected_mask"]!=31 or result["passing_masks"]!=[31,63] or result["minimum_changed_words_in_registered_family"]!=5:
    raise ValueError("fixed result claims")
all64=json.loads(items["execution/ALL_64_RESULTS.json"]["raw"])
if [x["mask"] for x in all64]!=list(range(64)):
    raise ValueError("all registered subsets")
if [x["mask"] for x in all64 if x["all_four_properties_and_pointwise_retention"]]!=[31,63]:
    raise ValueError("all-family selection")
if items["execution/baseline.f32"]["raw"]!=items["execution/inverse.f32"]["raw"]:
    raise ValueError("full inverse bytes")
counts=result["new_segment_counters"]
if counts["native_attempts"]!=65984 or counts["native_completed"]!=65984 or counts["subset_value_solves"]!=256 or counts["subset_certificates_checked"]!=256:
    raise ValueError("complete declared work")
manifest={"schema":"hepta.coolmc.continuation-evidence-manifest.v1","members":[{"name":name,"bytes":x["bytes"],"sha256":x["sha256"]} for name,x in sorted(items.items())],"original_v2_remains_timed_out":True,"new_model_forwards":0,"new_gradient_steps":0,"native_chain_scope":"Original start and full original request/start/launch/exit bytes; separate original timeout metadata retained."}
manifest_raw=raw_json(manifest)
archive=out/"Hepta_COOLMC_64_Subset_5_Word_Repair_20261202.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
    for name,item in sorted(items.items()):
        budget();z.writestr(name,item["raw"])
    z.writestr("MANIFEST.json",manifest_raw)
os.chmod(archive,0o600)
with archive.open("rb") as f:
    os.fsync(f.fileno())
with zipfile.ZipFile(archive,"r") as z:
    if sorted(z.namelist())!=sorted([*items,"MANIFEST.json"]):
        raise ValueError("zip member coverage")
    for name,item in items.items():
        budget()
        if z.read(name)!=item["raw"]:
            raise ValueError("full zip readback")
    if z.read("MANIFEST.json")!=manifest_raw:
        raise ValueError("manifest readback")
for item in items.values():
    if capture(item["path"])!=item["raw"]:
        raise ValueError("evidence changed after packaging")
write(out/"MANIFEST.json",manifest_raw)
archive_raw=capture(archive)
receipt={"status":"COMPLETE","archive":str(archive),"bytes":len(archive_raw),"sha256":sha(archive_raw),"members":len(items)+1,"raw_member_bytes":sum(x["bytes"] for x in items.values())+len(manifest_raw),"full_member_readback":True,"all_original_sources_unchanged":True,"wall_seconds":time.monotonic()-START,"new_model_forwards":0,"new_value_solves":0,"new_gradient_steps":0,"original_v2_failure_preserved":True}
write(out/"PACK_RECEIPT.json",raw_json(receipt))
print(json.dumps(receipt,sort_keys=True),flush=True)
