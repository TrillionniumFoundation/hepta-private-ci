import time,resource,signal
ENTRY=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(14)
import sys,json,hashlib,os,subprocess
from pathlib import Path
EXPECTED="dc1a02bc2091cc5554150c4c3dc014f2302efa7f844804d077390349c75d6a5d"
raw=sys.stdin.buffer.read(1048577)
assert len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()==EXPECTED
bundle=json.loads(raw)
root=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-interval-bd719729-20261231-r1/analysis_source_v2")
assert bundle["root"]==str(root)
assert len(bundle["files"])==32
assert len({x["path"] for x in bundle["files"]})==32
root.mkdir(exist_ok=False)
rows=[]
for item in bundle["files"]:
    rel=Path(item["path"])
    assert not rel.is_absolute() and ".." not in rel.parts
    b=item["raw"].encode("utf-8")
    assert len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"]
    path=root/rel
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    back=path.read_bytes()
    assert back==b
    rows.append({"path":str(path),"bytes":len(back),"sha256":hashlib.sha256(back).hexdigest()})
for directory in (root/"provenance",root,root.parent):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
print(json.dumps({"stage":"raw_source_materialized","file_count":len(rows),"source_bytes":sum(x["bytes"] for x in rows),"bundle_sha256":EXPECTED,"scientific_calls":0}),flush=True)
argv=[str(Path(sys.executable).resolve()),"-I","-B",str(root/"check_materialization_metadata.py"),"--freeze-sha256",bundle["freeze_sha256"]]
p=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(10,13-(time.monotonic()-ENTRY)),check=False)
r={"schema":"hepta.posterior-ray-rog-metadata-stage.v2","source_files":rows,"bundle_sha256":EXPECTED,"checker_argv":argv,"checker_exit_code":p.returncode,"checker_stdout":p.stdout.decode(),"checker_stderr":p.stderr.decode(),"source_stage_array_decodes":0,"source_stage_numpy_imports":0,"scientific_calls":0,"elapsed_seconds":time.monotonic()-ENTRY}
if p.returncode==0:
    rp=root/"MATERIALIZATION_RECEIPT.json"
    rb=rp.read_bytes()
    r["materialization_receipt"]={"path":str(rp),"bytes":len(rb),"sha256":hashlib.sha256(rb).hexdigest()}
out=(json.dumps(r,indent=2)+"\n").encode()
with (root/"METADATA_STAGE_OBSERVATION.json").open("xb") as f:f.write(out);f.flush();os.fsync(f.fileno())
fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps(r),flush=True)
assert time.monotonic()-ENTRY<14
sys.exit(0 if p.returncode==0 else 1)
