import time,resource,signal
ENTRY=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(12)
import os,json,hashlib,zipfile,io,base64
from pathlib import Path
root=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-interval-bd719729-20261231-r1/analysis_source_v2")
parent=root.parent
destination=parent/"RAY_INTERVAL_V2_COMPLETE_EVIDENCE.zip"
manifest_path=parent/"RAY_INTERVAL_V2_COMPLETE_MANIFEST.json"
assert not destination.exists() and not manifest_path.exists()
freeze_raw=(root/"SOURCE_FREEZE.json").read_bytes()
assert hashlib.sha256(freeze_raw).hexdigest()=="933ee87af090f5cf8e324e9fb24bd6824e5bd73cfbeccf2f758f26cedb5af844"
freeze=json.loads(freeze_raw)
for item in freeze["files"]:
    d=item["descriptor"];p=Path(d["path"])
    assert p.is_file() and not p.is_symlink() and str(p.resolve())==d["path"]
    b=p.read_bytes()
    assert len(b)==d["bytes"] and hashlib.sha256(b).hexdigest()==d["sha256"]
files={}
for p in sorted(root.rglob("*")):
    assert not p.is_symlink()
    if p.is_file():
        rel="analysis_source_v2/"+p.relative_to(root).as_posix()
        b=p.read_bytes()
        assert len(b)<=4<<20
        files[rel]=b
binding=json.loads((root/"INPUT_BINDINGS.json").read_bytes())
assert len(binding["data"])==9
for name,d in binding["data"].items():
    p=Path(d["path"]);assert p.is_file() and not p.is_symlink()
    b=p.read_bytes()
    assert len(b)==d["bytes"] and hashlib.sha256(b).hexdigest()==d["sha256"]
    files["original_inputs/"+name]=b
assert len(files)<=96 and sum(map(len,files.values()))<=16<<20
manifest={"schema":"hepta.posterior-ray-complete-archive.v2","source_freeze_sha256":hashlib.sha256(freeze_raw).hexdigest(),"original_scientific_job":{"host":"rog","job_id":"1a2cfada3ab-17916-365","status_authority":"separate original h_process_status tool receipt, not inferred by this archive writer"},"file_count_excluding_manifest":len(files),"raw_bytes_excluding_manifest":sum(map(len,files.values())),"files":[{"path":name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}for name,b in files.items()],"runtime_binaries_not_copied":"Three host runtime files are identified and rehashed against freeze; archive does not redistribute them.","numerical_array_decodes":0,"analysis_or_helper_calls":0,"scientific_replays":0}
mr=(json.dumps(manifest,indent=2)+"\n").encode()
files["COMPLETE_MANIFEST.json"]=mr
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,b in files.items():
        zi=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
        zi.external_attr=0o600<<16
        z.writestr(zi,b)
blob=buf.getvalue()
assert len(blob)<=2<<20
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    assert z.testzip() is None and set(z.namelist())==set(files)
    assert all(z.read(name)==b for name,b in files.items())
for path,b in ((destination,blob),(manifest_path,mr)):
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
receipt={"schema":"hepta.posterior-ray-archive-receipt.v2","archive":{"path":str(destination),"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest()},"manifest":{"path":str(manifest_path),"bytes":len(mr),"sha256":hashlib.sha256(mr).hexdigest()},"members":len(files),"all_archived_raw_bytes_crc_readback":True,"array_decodes":0,"analysis_calls":0,"elapsed_seconds":time.monotonic()-ENTRY}
print(json.dumps(receipt),flush=True)
print(base64.b64encode(blob).decode("ascii"),flush=True)
