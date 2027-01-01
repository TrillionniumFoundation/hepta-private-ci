import contextlib,hashlib,json,os,resource,runpy,sys,time,traceback
from pathlib import Path
p=json.load(sys.stdin)
O=Path(p["execution_root"]);D=Path(p["output"]);assert not O.exists() and not D.exists()
os.umask(0o077);O.mkdir(parents=True,mode=0o700)
def ident(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):
 path=Path(path);assert path.is_file() and not path.is_symlink(),str(path)
 return path.read_bytes()
def save(path,raw):
 with Path(path).open("xb") as f:f.write(raw)
 assert read(path)==raw
def js(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
save(O/"RUN_PREPARE.py",p["runner"].encode());save(O/"INVOCATION.json",js({k:v for k,v in p.items() if k!="runner"}))
started=time.monotonic();record={"schema":"hepta.shared-capture-prepare-runtime.v1","preparation_started":False,"preparation_completed":False,"new_model_calls":0}
primary=None
try:
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_CPU,(30,30))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 record["actual_resources"]={"pid":os.getpid(),"affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),"rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU))}
 assert len(record["actual_resources"]["affinity"])==1 and record["actual_resources"]["rlimit_as"]==[268435456]*2
 freeze_raw=read(p["source_freeze"]);assert ident(freeze_raw)==p["source_freeze_identity"]
 loc_raw=read(p["source_locations"]);assert ident(loc_raw)==p["source_locations_identity"]
 frozen=json.loads(freeze_raw)["files"];locations=json.loads(loc_raw)["files"]
 assert len(frozen)==len(locations)==41 and {x["relative_path"] for x in locations}==set(frozen)
 before={}
 for row in locations:
  actual=ident(read(row["source_path"]));assert actual==frozen[row["relative_path"]]=={"bytes":row["bytes"],"sha256":row["sha256"]},row["relative_path"]
  before[row["source_path"]]=actual
 record["source_before"]=before
 cg=Path("/proc/self/cgroup").read_text()
 record["actual_resources"]["proc_self_cgroup"]=cg
 for line in cg.splitlines():
  if line.startswith("0::"):
   base=Path("/sys/fs/cgroup")/line[3:].lstrip("/")
   record["actual_resources"]["cgroup"]={"path":str(base),"memory.max":(base/"memory.max").read_text().strip(),"cpu.max":(base/"cpu.max").read_text().strip(),"self_member":str(os.getpid()) in (base/"cgroup.procs").read_text().split()}
 with (O/"prepare.stdout.log").open("x") as out,(O/"prepare.stderr.log").open("x") as err:
  with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
   record["preparation_started"]=True
   try:
    sys.path.insert(0,p["import_parent"]);sys.argv=p["argv"]
    runpy.run_module(p["module"],run_name="__main__")
    record["preparation_completed"]=True
   except BaseException:
    traceback.print_exc();raise
 assert "torch" not in sys.modules
 record["torch_imported"]=False
 after={path:ident(read(path)) for path in before};assert after==before
 record["source_after"]=after
 manifest_raw=read(D/"INPUT_MANIFEST.json");manifest=json.loads(manifest_raw)
 assert len(manifest["files"])==10
 outputs={}
 for name,expected in manifest["files"].items():
  actual=ident(read(D/name));assert actual==expected,name;outputs[name]=actual
 outputs["INPUT_MANIFEST.json"]=ident(manifest_raw)
 assert len(outputs)==11
 prep=json.loads(read(D/"PREPARE_RECEIPT.json"));assert prep["passed"] and prep["new_model_calls"]==0 and not prep["torch_imported"]
 assert prep["prepared_file_count"]==11 and prep["source_before"]==prep["source_after"]
 record.update(passed=True,output_root=str(D),outputs=outputs,source_preparation_receipt=ident(read(D/"PREPARE_RECEIPT.json")),typed_digests=manifest["input_tensor_digests"],context_digest=manifest["context_digest"],prepared_total_bytes=sum(x["bytes"] for x in outputs.values()),exit_code=0)
except BaseException as error:
 primary=error;record.update(passed=False,error_type=type(error).__name__,error=str(error)[:2048],exit_code=1)
finally:
 record["elapsed_seconds"]=time.monotonic()-started
 record["peak_self_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 for name in ("prepare.stdout.log","prepare.stderr.log"):
  if (O/name).is_file():record[name]=ident(read(O/name))
 save(O/"RUN_RECEIPT.json",js(record))
 print(json.dumps({"passed":record.get("passed",False),"preparation_started":record["preparation_started"],"preparation_completed":record["preparation_completed"],"receipt":str(O/"RUN_RECEIPT.json"),**ident(read(O/"RUN_RECEIPT.json"))},sort_keys=True))
if primary is not None:raise primary
