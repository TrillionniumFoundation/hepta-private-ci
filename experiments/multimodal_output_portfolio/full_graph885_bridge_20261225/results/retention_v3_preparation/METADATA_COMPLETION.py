import hashlib,importlib.metadata,json,os,platform,sys,time,zipfile
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v3")
OUT=ROOT/"metadata_completion_v1"
JOB=os.environ.get("HEPTA_RUNTIME_JOB_ID")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encode(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def write(path,raw):
    with path.open("xb",buffering=0) as stream:
        view=memoryview(raw)
        while view:
            n=stream.write(view)
            if not n:raise OSError("Non-progressing metadata write")
            view=view[n:]
        os.fsync(stream.fileno())
    if path.read_bytes()!=raw:raise OSError("Metadata readback differs")
def identity(path):
    raw=path.read_bytes();return {"bytes":len(raw),"sha256":sha(raw)}
def check():
    if time.monotonic()-START>25:raise TimeoutError("Metadata-only deadline")
payload=json.loads(sys.stdin.buffer.read(131073))
OUT.mkdir(exist_ok=False)
write(OUT/"REQUEST.json",encode(payload))
mf_raw=(ROOT/"FILE_MANIFEST.json").read_bytes();mf=json.loads(mf_raw)
if len(mf["errors"])!=1 or "PackageNotFoundError" not in mf["errors"][0]["error"]:raise ValueError("Unexpected original static failure")
for name,row in mf["files"].items():
    check()
    if identity(ROOT/name)!=row:raise ValueError("Original static member differs:"+name)
source=ROOT/"source";sm_raw=(source/"SOURCE_MANIFEST.json").read_bytes();sm=json.loads(sm_raw)
if sha(sm_raw)!="8ce46c060c7be0b053b8b3d2fd88993b930eb6e9a715219b33dc0de08f05ba84":raise ValueError("Source identity differs")
if identity(source/"execution/EXECUTOR_MANIFEST.json")["sha256"]!="841dfb2abe63e1ebcfdc3f337582e0e75c84085b984c85729dba60a8be72a558":raise ValueError("Executor differs")
for name,row in sm["files"].items():
    if identity(source/name)!=row:raise ValueError("Source member differs")
binding=json.loads((source/"UPSTREAM_BINDING.json").read_bytes())
for row in binding["closure_members"]:
    if identity(ROOT/"closure"/row["closure_path"])!={"bytes":row["bytes"],"sha256":row["sha256"]}:raise ValueError("Closure member differs")
lock_raw=(source/"ENVIRONMENT_LOCK.observed.json").read_bytes();lock=json.loads(lock_raw)
env={"python_executable":sys.executable,"python_version":sys.version,"implementation":platform.python_implementation(),
     "numpy":importlib.metadata.version("numpy"),"python_executable_sha256":sha(Path(sys.executable).read_bytes())}
if any(env[k]!=lock[k] for k in env):raise ValueError("Actual normal-I environment differs")
archive=json.loads((ROOT/"ARCHIVE_RECEIPT.json").read_bytes())
if identity(Path(archive["path"]))!={"bytes":archive["bytes"],"sha256":archive["sha256"]}:raise ValueError("Original static archive differs")
with zipfile.ZipFile(archive["path"]) as z:
    if z.testzip() is not None:raise ValueError("Original archive CRC failed")
original=payload["original_stdout"]
if original["ast_compile_only"]!=80 or original["source_files"]!=32 or original["closure_files"]!=78 or original["passed"] is not False:raise ValueError("Original phase evidence differs")
if JOB!=os.environ.get("HEPTA_RUNTIME_JOB_ID"):raise ValueError("Job changed")
receipt={"schema":"full885.v3.static-metadata-completion.v1","passed":True,
 "original_static_job":"1a2b0c8fd18-d253-2c848","original_exit":1,"original_failure":mf["errors"],
 "original_source_manifest_sha256":sha(sm_raw),"executor_manifest_sha256":"841dfb2abe63e1ebcfdc3f337582e0e75c84085b984c85729dba60a8be72a558",
 "original_output_manifest_sha256":sha(mf_raw),"original_archive":archive,
 "source_members_verified":len(sm["files"])+1,"closure_members_verified":len(binding["closure_members"]),
 "ast_compile_count_from_original_completed_prefix":80,"ast_compile_rerun":0,"candidate_imports":0,"storage_cases":0,"model_calls":0,
 "scope":"Original job remains failed. Its80 AST/compile and exact-delta checks preceded the metadata error; this separate job verifies retained bytes and only completes environment metadata.",
 "environment":env,"original_environment_lock_sha256":sha(lock_raw),"current_runtime_job":JOB,
 "metadata_wall_seconds":time.monotonic()-START}
write(OUT/"RECEIPT.json",encode(receipt))
write(OUT/"FILE_MANIFEST.json",encode({"files":{p.name:identity(p) for p in OUT.iterdir() if p.is_file()}}))
print(json.dumps({"passed":True,"runtime_job":JOB,"receipt":str(OUT/"RECEIPT.json"),**identity(OUT/"RECEIPT.json"),"wall":time.monotonic()-START},sort_keys=True),flush=True)
