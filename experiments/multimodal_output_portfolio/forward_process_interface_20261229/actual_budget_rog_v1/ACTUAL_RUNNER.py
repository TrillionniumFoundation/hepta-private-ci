import hashlib,json,os,pathlib,resource,signal,subprocess,sys,time
base=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/shared_forward_budget_v1")
repo=base/"science_repo"
source=repo/"experiments/multimodal_output_portfolio/forward_process_interface_20261229"
run=base/"actual_rog_v1"
run.mkdir(exist_ok=False)
freeze_path=source/"SOURCE_FREEZE.json"
freeze_raw=freeze_path.read_bytes()
if hashlib.sha256(freeze_raw).hexdigest()!="f5a3a6bd67edb299f5b670fedb423996c71cfd5b2b1103482f2d9e0bc344146d": raise ValueError("freeze mismatch")
freeze=json.loads(freeze_raw)
def identities():
 out={}
 for f in freeze["files"]:
  data=(source/f["path"]).read_bytes()
  out[f["path"]]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
 return out
expected={f["path"]:{"bytes":f["bytes"],"sha256":f["sha256"]} for f in freeze["files"]}
before=identities()
if before!=expected: raise ValueError("source mismatch")
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
cgroup=pathlib.Path("/proc/self/cgroup").read_text()
group=cgroup.split("0::",1)[1].strip()
cgroot=pathlib.Path("/sys/fs/cgroup")/group.lstrip("/")
limits={name:(cgroot/name).read_text().strip() for name in ("memory.max","cpu.max")}
if limits["memory.max"]!="536870912": raise ValueError("aggregate memory gate")
quota,period=map(int,limits["cpu.max"].split())
if quota>period: raise ValueError("CPU quota gate")
environment=dict(os.environ)
environment.update({"PYTHONHASHSEED":"0","PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
command=[sys.executable,"-S","-m","experiments.multimodal_output_portfolio.forward_process_interface_20261229.qualify_budget","--output",str(run/"results")]
receipt={"schema":"hepta.shared-budget-actual-run.v1","source_freeze_sha256":hashlib.sha256(freeze_raw).hexdigest(),"command":command,"cwd":str(repo),"resource_limits":{"cpu_affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":resource.getrlimit(resource.RLIMIT_AS),"cgroup":cgroup,"limits":limits,"wall_seconds":30},"sources_before":before,"training_steps":0,"actual_model_calls":0}
started=time.monotonic()
child=subprocess.Popen(command,cwd=repo,env=environment,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
timed_out=False
try:
 stdout,stderr=child.communicate(timeout=30)
except subprocess.TimeoutExpired:
 timed_out=True
 os.killpg(child.pid,signal.SIGKILL)
 stdout,stderr=child.communicate(timeout=5)
(run/"STDOUT.txt").write_bytes(stdout)
(run/"STDERR.txt").write_bytes(stderr)
receipt.update({"elapsed_seconds":time.monotonic()-started,"exit_code":child.returncode,"timed_out":timed_out,"sources_after":identities(),"child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss})
result=run/"results/QUALIFICATION.json"
if result.exists():
 raw=result.read_bytes()
 receipt["qualification"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"all_passed":json.loads(raw)["all_passed"]}
receipt["source_unchanged"]=receipt["sources_after"]==before
receipt["all_passed"]=child.returncode==0 and not timed_out and receipt["source_unchanged"] and receipt.get("qualification",{}).get("all_passed",False)
(run/"RUN_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt))
raise SystemExit(0 if receipt["all_passed"] else 1)
