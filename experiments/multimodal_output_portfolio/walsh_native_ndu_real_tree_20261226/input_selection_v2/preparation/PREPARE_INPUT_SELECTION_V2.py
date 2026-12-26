"""Create-only v2 source assembly; SHA/AST/compile only, no candidate imports."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import zipfile

PAYLOAD=Path("/home/qian-qi/work/ndu-walsh-native-ndu-real-tree-29c21622-20261226-v1/preparation/INPUT_SELECTION_REVISION_V2.json")
EXPECTED_PAYLOAD_SHA="6abe39adad862a4cb0f5bb8c7ff438ea232a5cf60e2685df6ac63568c3a89118"
started=time.monotonic()

def sha(raw):return hashlib.sha256(raw).hexdigest()
def dump(value):return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
def read(path,expected=None,cap=2<<20):
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>cap:
        raise ValueError("Bounded regular single-link source: "+str(path))
    with path.open("rb") as f:
        opened=os.fstat(f.fileno());raw=f.read(cap+1);after=os.fstat(f.fileno())
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns,opened.st_ctime_ns):
        raise ValueError("Open source identity")
    if (opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns,opened.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        raise ValueError("Source changed")
    if len(raw)!=before.st_size or len(raw)>cap:
        raise ValueError("Bounded complete source read")
    if expected and {"bytes":len(raw),"sha256":sha(raw)}!=expected:
        raise ValueError("Frozen source SHA: "+str(path))
    return raw
def rel(name):
    p=Path(name)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("Relative manifest member")
    return p
def write(path,raw):
    if path.exists():raise FileExistsError(str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n is None or n<=0:raise OSError("No write progress")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(path,cap=max(2<<20,len(raw)))!=raw:
        raise OSError("Complete create-only readback")
    return {"bytes":len(raw),"sha256":sha(raw)}
def save(path,value):return write(path,dump(value))
def load_manifest(root,name,expected_hash):
    raw=read(root/name)
    if sha(raw)!=expected_hash:raise ValueError("Manifest exact hash")
    value=json.loads(raw)
    members=value["files"]
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual!=set(members)|{name}:
        raise ValueError("Frozen complete membership: "+str(root))
    files={}
    for key,record in members.items():
        files[key]=read(root/rel(key),record).decode("utf-8")
    files[name]=raw.decode("utf-8")
    return files,value
root=prep=None
status=1
error=None
try:
    raw=read(PAYLOAD)
    if sha(raw)!=EXPECTED_PAYLOAD_SHA:raise ValueError("Revision payload SHA")
    payload=json.loads(raw)
    old=Path(payload["old_root"]);root=Path(payload["new_root"])
    if root.exists():raise FileExistsError("Independent v2 root must be absent")
    root.mkdir()
    prep=root/"preparation";prep.mkdir()
    write(prep/"INPUT_SELECTION_REVISION_V2.original.json",raw)
    write(prep/"PREPARE_SOURCE_V2.original.py",Path(__file__).read_bytes())
    old_source,old_sm=load_manifest(old/"source","SOURCE_MANIFEST.json",payload["old_source_manifest_sha256"])
    old_exec,old_em=load_manifest(old/"execution","EXECUTOR_MANIFEST.json",payload["old_executor_manifest_sha256"])
    source=dict(old_source);source.update(payload["changed_source_files"])
    executor=payload["execution_files"]
    sm=json.loads(source["SOURCE_MANIFEST.json"])
    em=json.loads(executor["EXECUTOR_MANIFEST.json"])
    if set(source)!=set(sm["files"])|{"SOURCE_MANIFEST.json"}:
        raise ValueError("New complete source membership")
    if set(executor)!=set(em["files"])|{"EXECUTOR_MANIFEST.json"}:
        raise ValueError("New complete executor membership")
    if sha(source["SOURCE_MANIFEST.json"].encode())!=payload["new_source_manifest_sha256"]:
        raise ValueError("New source manifest hash")
    if sha(executor["EXECUTOR_MANIFEST.json"].encode())!=payload["new_executor_manifest_sha256"]:
        raise ValueError("New executor manifest hash")
    old_protocol=json.loads(old_source["PROTOCOL.json"])
    new_protocol=json.loads(source["PROTOCOL.json"])
    for name in ("matrix","tolerances","resources","cost","objective","retention"):
        if old_protocol[name]!=new_protocol[name]:
            raise ValueError("Unchanged scientific/retention contract: "+name)
    old_input=old_source["research/walsh_tree_inputs.py"]
    expected=old_input.replace("fwd_001","fwd_002").replace(
      "The original first forward inputs are required",
      "The original second forward trainable-base inputs are required")
    if source["research/walsh_tree_inputs.py"]!=expected:
        raise ValueError("Only the declared saved-member selection Python change")
    if any(old_source[k]!=source[k] for k in old_source if k.startswith("vendor_c0/")):
        raise ValueError("Original C0 inheritance changed")
    if any(old_source[k]!=source[k] for k in old_source if k.endswith(".py") and k!="research/walsh_tree_inputs.py"):
        raise ValueError("Other science Python changed")
    if any(old_exec[k]!=executor[k] for k in old_exec if k.endswith(".py")):
        raise ValueError("Executor Python changed")
    records={};py=[]
    for kind,files,manifest in (("source",source,sm),("execution",executor,em)):
        for name,text in sorted(files.items()):
            data=text.encode()
            expected_row=manifest["files"].get(name)
            if expected_row and {"bytes":len(data),"sha256":sha(data)}!=expected_row:
                raise ValueError("New payload record: "+name)
            path=root/kind/rel(name)
            records[kind+"/"+name]=write(path,data)
            if name.endswith(".py"):
                tree=ast.parse(text,filename=str(path))
                compile(tree,str(path),"exec",dont_inherit=True)
                py.append(kind+"/"+name)
    diff=[]
    for kind,before,after in (("source",old_source,source),("execution",old_exec,executor)):
        for name in sorted(set(before)|set(after)):
            if before.get(name)==after.get(name):continue
            diff.extend(difflib.unified_diff(before.get(name,"").splitlines(True),after.get(name,"").splitlines(True),
                fromfile="v1/"+kind+"/"+name,tofile="v2/"+kind+"/"+name))
    write(prep/"INPUT_SELECTION_V1_TO_V2.patch","".join(diff).encode())
    for name,text in payload["preserved_records"].items():
        write(prep/"originals"/rel(name),text.encode())
    save(prep/"PENDING_SCIENCE_REQUEST.json",payload["pending_science_request"])
    public_packet={"schema":"ndu.walsh-native-tree.complete-source-packet.v2","root":str(root),
      "source_files":source,"executor_files":executor,
      "source_manifest_sha256":payload["new_source_manifest_sha256"],
      "executor_manifest_sha256":payload["new_executor_manifest_sha256"],
      "revision":"Only original successful saved base fwd_002 selected, preserving v1 failure",
      "source_only":True,"science_execution":0}
    packet_record=save(root/"SOURCE_PACKET.original.json",public_packet)
    changed={k:v for k,v in source.items() if old_source.get(k)!=v}
    review={"schema":"ndu.walsh-native-tree.minimal-review.v2","changed_source_files":changed,
      "execution_files":executor,"exact_diff":"".join(diff),
      "old_source_manifest":old_source["SOURCE_MANIFEST.json"],
      "old_executor_manifest":old_exec["EXECUTOR_MANIFEST.json"],
      "new_scientific_runs":0}
    review_record=save(prep/"REVIEW_INPUT_SELECTION_V2.json",review)
    report={"schema":"ndu.walsh-native-tree.static-v2.v1","status":"PASSED",
      "root":str(root),"source_members_with_manifest":len(source),
      "executor_members_with_manifest":len(executor),"python_AST_compile_only":len(py),
      "python_files":py,"all_written_files":records,
      "source_manifest_sha256":payload["new_source_manifest_sha256"],
      "executor_manifest_sha256":payload["new_executor_manifest_sha256"],
      "original_C0_members_exact":sum(k.startswith("vendor_c0/") for k in source),
      "other_Python_unchanged":True,"matrix_tolerances_resources_costs_unchanged":True,
      "source_packet":packet_record,"minimal_review":review_record,
      "new_module_imports":0,"new_initializer_model_native_or_target_calls":0,
      "new_qualification_runs":0,"original_failed_run_unchanged":True,
      "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
      "wall_seconds":time.monotonic()-started}
    save(prep/"STATIC_REPORT.json",report)
    archive=root.with_name(root.name+".source-only.zip")
    if archive.exists():raise FileExistsError(str(archive))
    inventory={str(p.relative_to(root)):read(p,cap=4<<20) for p in sorted(root.rglob("*")) if p.is_file()}
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in inventory.items():z.writestr(name,data)
    with archive.open("rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        if set(z.namelist())!=set(inventory):raise ValueError("Archive complete membership")
        for name,data in inventory.items():
            if z.read(name)!=data:raise ValueError("Archive full member SHA/CRC mismatch")
    archive_data=read(archive,cap=8<<20)
    handoff={"schema":"ndu.walsh-native-tree.static-handoff.v2","status":"PASSED",
        "root":str(root),"source_packet":packet_record,"minimal_review":review_record,
        "source_manifest_sha256":payload["new_source_manifest_sha256"],
        "executor_manifest_sha256":payload["new_executor_manifest_sha256"],
        "python_AST_compile_only":len(py),
        "source_only_archive":{"path":str(archive),"bytes":len(archive_data),"sha256":sha(archive_data),
          "members":len(inventory),"all_SHA_and_CRC_readback":True},
        "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "new_scientific_runs":0}
    save(prep/"STATIC_HANDOFF.json",handoff)
    status=0
    print(json.dumps(handoff,sort_keys=True),flush=True)
except BaseException as exc:
    error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    if prep is not None:
        try:save(prep/"STATIC_FAILURE.json",error)
        except BaseException:pass
    print(json.dumps({"status":"FAILED","error":error},sort_keys=True),flush=True)
sys.exit(status)
