import hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path
from datetime import datetime,timezone
os.umask(0o077)
started=time.perf_counter()
expected_commit="45d60996366ad2da9e0dd3385a03134d9fe6e0a4"
expected_tree="59c698c6feb03124e8adf13becb69276da158550"
base="research/ndu_completion_20261219/main_integration_20261220/"
expected={
base+"AFFINE_BUDGET_LIABILITY_CONTRACT_ZH.md":"afe2268d063996ef493d0b4db39a6ecf350c654e",
base+"affine_budget_liability_20261220/PLAN.json":"7bbf2c56ff195685f35d0510e99ca06fac8153bf",
base+"affine_budget_liability_20261220/check_contract.py":"31156be0cfaaf47af8ee5e723c0d10e817da7f47",
base+"affine_budget_liability_20261220/REVIEWED_SOURCES.json":"fd4262a7a60a96f5292747dbec4be08030c8256b"}
def require(ok,message):
 if not ok: raise ValueError(message)
def ident(data):
 return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def save(path,data):
 with path.open("xb") as stream:
  stream.write(data);stream.flush();os.fsync(stream.fileno())
 path.chmod(0o600)
 return ident(data)
def jsonbytes(value):
 return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
raw=sys.stdin.buffer.read(131073)
require(len(raw)<=131072,"bounded upload exceeded")
payload=json.loads(raw)
require(payload["source_commit"]==expected_commit and payload["source_tree"]==expected_tree,"fixed source")
rows=payload["files"]
require(len(rows)==4 and {r["path"] for r in rows}==set(expected),"exact four Git inputs")
out=Path(sys.argv[1])
require(out.is_absolute() and out.parent==Path("/tmp"),"dedicated artifact path")
out.mkdir(mode=0o700)
save(out/"UPLOAD.json",raw)
save(out/"DRIVER.py",payload["driver_source"].encode())
manifest=[]
for row in rows:
 data=row["content"].encode("utf-8")
 git_sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
 require(row["git_blob_sha"]==expected[row["path"]]==git_sha,"Git text identity mismatch")
 name=Path(row["path"]).name
 manifest.append({"path":row["path"],"local_filename":name,"git_blob_sha":git_sha,**save(out/name,data)})
freeze={"source_commit":expected_commit,"source_tree":expected_tree,"files":manifest,"driver":ident((out/"DRIVER.py").read_bytes()),"upload":ident(raw),"python_version":sys.version,"platform":sys.platform,"source_delivery":"bounded process stdin; Git blob equality verified before checker","checkout_or_native_source_accessed":False}
save(out/"SOURCE_MANIFEST.json",jsonbytes(freeze))
directory_fd=os.open(out,os.O_RDONLY)
try:os.fsync(directory_fd)
finally:os.close(directory_fd)
print(json.dumps({"event":"sources_frozen","source_commit":expected_commit,"source_tree":expected_tree,"files":manifest},sort_keys=True),flush=True)
attempt={"checker_attempt":1,"automatic_retry":False,"started_utc":datetime.now(timezone.utc).isoformat(),"command":[sys.executable,"-I","-B","check_contract.py","--output","RESULT.json"]}
save(out/"ATTEMPT.json",jsonbytes(attempt))
before=resource.getrusage(resource.RUSAGE_CHILDREN)
child_started=time.perf_counter()
code=1
child=None
raw_returncode=None
try:
 child=subprocess.Popen(attempt["command"],cwd=out)
 raw_returncode=child.wait()
 code=raw_returncode
finally:
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 changed=[]
 for row in manifest:
  if ident((out/row["local_filename"]).read_bytes())!={"bytes":row["bytes"],"sha256":row["sha256"]}:changed.append(row["path"])
 pipeline={"source_commit":expected_commit,"source_tree":expected_tree,"checker_invocation_attempts":1,"checker_process_started":child is not None,"raw_checker_returncode":raw_returncode,"checker_process_wall_seconds":time.perf_counter()-child_started,"checker_child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,"pipeline_wall_seconds":time.perf_counter()-started,"timing_scope":"pipeline includes input decode, private publication and child; child includes checker startup/result write; checker internal times are nested, not additive","input_files_changed":changed,"result":ident((out/"RESULT.json").read_bytes()) if (out/"RESULT.json").is_file() else None,"completed_utc":datetime.now(timezone.utc).isoformat(),"no_cargo_model_cloud_sdk_or_network_operations":True}
 if changed and code==0:code=3
 pipeline["driver_requested_exit_code"]=code
 save(out/"PIPELINE_RESULT.json",jsonbytes(pipeline))
 print(json.dumps({"event":"pipeline_result",**pipeline},sort_keys=True),flush=True)
raise SystemExit(code)
