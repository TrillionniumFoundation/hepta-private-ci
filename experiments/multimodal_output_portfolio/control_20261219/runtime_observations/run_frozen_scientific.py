import hashlib,json,os,platform,resource,runpy,sys,time
from pathlib import Path
config=json.loads(sys.argv[1])
root=Path(config["root"])
script=root/config["script"]
prep=root/"SOURCE_PREPARATION_RECEIPT.json"
prepared=json.loads(prep.read_text())
assert prepared["status"]=="ready" and prepared["freeze_commit"]==config["freeze_commit"]
for name,identity in prepared["files"].items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==identity["sha256"]
row=next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
group=Path("/sys/fs/cgroup")/row.split("::",1)[1].lstrip("/")
limits={name:(group/name).read_text().strip() for name in ("memory.max","cpu.max")}
assert limits["memory.max"]=="2147483648"
quota,period=map(int,limits["cpu.max"].split());assert quota==period
record={"schema":"hepta-scientific-execution-resource.v1","freeze_commit":config["freeze_commit"],"python":platform.python_version(),"executable":sys.executable,"source_preparation_receipt_sha256":hashlib.sha256(prep.read_bytes()).hexdigest(),"resource_limits":limits,"thread_env":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS")},"native_threads_before":len(list(Path("/proc/self/task").iterdir())),"scientific_argv":[str(script),*config["args"]],"completed":False}
receipt=root/"EXECUTION_RESOURCES.json"
with receipt.open("x") as f:json.dump(record,f,indent=2)
sys.path.insert(0,str(script.parent))
sys.argv=[str(script),*config["args"]]
started=time.monotonic()
try:
 runpy.run_path(str(script),run_name="__main__")
finally:
 record.update(completed=True,launcher_wall_seconds=time.monotonic()-started,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,native_threads_after=len(list(Path("/proc/self/task").iterdir())))
 temporary=root/"EXECUTION_RESOURCES.json.tmp"
 temporary.write_text(json.dumps(record,indent=2)+"\n")
 os.replace(temporary,receipt)
