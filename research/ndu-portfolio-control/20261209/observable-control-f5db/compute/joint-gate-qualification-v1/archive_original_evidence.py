"""Archive complete immutable original output and independent readback evidence."""
from pathlib import Path
import hashlib,json,os,tarfile
ROOT=Path("/home/qq/HeptaRuntimeTasks/ndu-joint-gate-qualification-f5db-ai395-v1")
OUT=ROOT/"output"
JOBS=Path("/home/qq/.local/state/hepta-runtime-mac-worker/jobs")
def require(ok,message):
    if not ok:raise ValueError(message)
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def read(path):return json.loads(path.read_bytes())
def write(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
def build(name,members):
    expected={}
    for label,path in members.items():
        require(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,"nonregular member")
        expected[label]={"bytes":path.stat().st_size,"sha256":sha(path)}
    archive=ROOT/name
    with archive.open("xb") as file:
        with tarfile.open(fileobj=file,mode="w:xz",preset=6) as tar:
            for label,path in sorted(members.items()):
                info=tarfile.TarInfo(label);info.size=expected[label]["bytes"];info.mode=0o600;info.mtime=0;info.uid=info.gid=0
                with path.open("rb") as f:tar.addfile(info,f)
        file.flush();os.fsync(file.fileno())
    observed={}
    with tarfile.open(archive,"r:xz") as tar:
        for item in tar:
            require(item.isfile() and item.name in expected and item.name not in observed,"unexpected archive member")
            h=hashlib.sha256()
            with tar.extractfile(item) as f:
                for b in iter(lambda:f.read(1<<20),b""):h.update(b)
            observed[item.name]={"bytes":item.size,"sha256":h.hexdigest()}
    require(observed==expected,"complete original archive readback differs")
    return {"file":name,"bytes":archive.stat().st_size,"sha256":sha(archive),"member_count":len(expected),"uncompressed_member_bytes":sum(x["bytes"] for x in expected.values()),"members":expected,"all_member_bytes_read_back":True}
require(sha(OUT/"ALL_FILES.json")=="58cec022061e9c96ed1d47d70bac33eaf4654bce54d80de50a7543425038047f","original all-file identity")
manifest=read(OUT/"ALL_FILES.json")
for name,row in manifest["files"].items():
    p=OUT/name;require(p.stat().st_size==row["bytes"] and sha(p)==row["sha256"],"original member identity")
require(read(ROOT/"INDEPENDENT_READBACK_V2.json")["passed"] is True,"independent scientific evidence readback")
require(read(ROOT/"PT_STORAGE_AUDIT_SUMMARY.json")["passed_no_hidden_storage"] is True,"storage boundary")
members={"output/"+p.relative_to(OUT).as_posix():p for p in OUT.rglob("*") if p.is_file()}
for name in ("ONE_SHOT_CLAIM.json","ROOT_START_REVIEW.json","LAUNCH_RECEIPT.json"):members[name]=ROOT/name
for name in ("request.json","stdout.log","stderr.log","started.json","exit.json","exit.witness.json"):
    members["native/"+name]=JOBS/"1a25ba30f27-e37d-23c73"/name
raw=build("RAW_OUTPUT.tar.xz",members)
audit_members={}
for name in ("readback_original_artifacts.py","readback_original_artifacts_v2.py","inspect_pt_schema.py","audit_packet_storage.py","INDEPENDENT_READBACK_V2.json","PT_SCHEMA_INSPECTION.json","PT_STORAGE_AUDIT.json","PT_STORAGE_AUDIT_SUMMARY.json"):
    audit_members[name]=ROOT/name
for label,job in (("initial-reader-failure","1a25ba81066-e37d-23cca"),("schema-inspection","1a25baa1faa-e37d-23cf4"),("reader-v2","1a25bab1271-e37d-23d05"),("storage-audit","1a25bae32e2-e37d-23d32")):
    for name in ("request.json","stdout.log","stderr.log","exit.json"):
        audit_members[label+"/"+name]=JOBS/job/name
audit=build("READBACK_AUDIT.tar.xz",audit_members)
report={"schema":"hepta.complete-noncapital-qualification-archive.v1","raw":raw,"audit":audit,"original_result_sha256":sha(OUT/"RESULTS.json"),"original_all_files_sha256":sha(OUT/"ALL_FILES.json"),"private_model_or_optimizer_checkpoints_included":False,"numeric_packets_included_in_full":194,"scientific_output_members_omitted":0,"source_archive_sha256":sha(ROOT/"FROZEN_SOURCE.tar.xz"),"new_neural_forwards":0,"new_OS_draws":0,"alpha_reserved":False,"primary_gate_inputs":0,"optimizer_updates":0}
write(ROOT/"ARCHIVE_MANIFEST.json",report)
print(json.dumps({**{k:v for k,v in report.items() if k not in ("raw","audit")},"raw":{k:v for k,v in raw.items() if k!="members"},"audit":{k:v for k,v in audit.items() if k!="members"}},sort_keys=True))
