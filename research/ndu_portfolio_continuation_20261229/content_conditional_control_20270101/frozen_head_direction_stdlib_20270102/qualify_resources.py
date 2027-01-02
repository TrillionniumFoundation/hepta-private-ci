"""One bounded synthetic run of the prospective resource shim, not science."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

BUNDLE=Path("/tmp/ndu-alpha-direction-candidate-288d085a-v1")
ROOT=Path("/tmp/ndu-alpha-resource-control-288d085a-v1")
PYTHON="/tmp/ndu-local-environment-288d085a-v2/venv/bin/python"
if sys.version.split()[0]!="3.12.3":
    raise ValueError("exact current interpreter for resource-only control")
ROOT.mkdir(mode=0o700,exist_ok=False)
sys.path.insert(0,str(BUNDLE))
from local_supervisor import supervise
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS",
            "NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","TBB_NUM_THREADS"):
    os.environ[key]="1"
os.environ["CUDA_VISIBLE_DEVICES"]="-1"
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
allowed=sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0,allowed[:1])
resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,)*2)
resource.setrlimit(resource.RLIMIT_DATA,(512*1024**2,1024**3))
def write(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (ROOT/name).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
config={"schema":"hepta.local-readonly-algebra-child.v1",
    "entry":str(BUNDLE/"resource_fixture.py"),"scientific_args":[],"cpu":allowed[0],
    "resource_receipt":str(ROOT/"RESOURCE_BEFORE.private.json"),
    "resource_after_receipt":str(ROOT/"RESOURCE_AFTER.private.json")}
pin=write("COMMAND.private.json",config)
started=time.monotonic()
result=supervise({"schema":"hepta.local-rss-supervisor-command.v1",
    "argv":[PYTHON,"-I","-B",str(BUNDLE/"alpha_child_entry.py"),"--config",str(ROOT/"COMMAND.private.json"),
            "--config-sha256",pin["sha256"]],
    "stdout":str(ROOT/"stdout.log"),"stderr":str(ROOT/"stderr.log"),
    "deadline_seconds":10,"rss_threshold_bytes":2*1024**3})
write("SUPERVISION.private.json",result)
if not result["complete_tree_quiescent"]:
    raise RuntimeError("control tree not quiescent; no output reading")
output=json.loads((ROOT/"stdout.log").read_bytes())
before=json.loads((ROOT/"RESOURCE_BEFORE.private.json").read_bytes())
after=json.loads((ROOT/"RESOURCE_AFTER.private.json").read_bytes())
observed={"schema":"hepta.zerohead-resource-control.v1",
    "passed":result["passed"] and output["passed"] and before["inherited_data_bytes"]==[512*1024**2,1024**3],
    "fixture_checks":output["checks"],"seconds":time.monotonic()-started,
    "complete_tree_quiescent":True,"child_exit":result["scientific_exit_code"],
    "same_nproc_at_exit":after["nproc"]==[0,0],
    "same_data_at_exit":after["data_bytes"]==[1024**3]*2,
    "shim_sha256":hashlib.sha256((BUNDLE/"alpha_child_entry.py").read_bytes()).hexdigest(),
    "supervisor_sha256":hashlib.sha256((BUNDLE/"local_supervisor.py").read_bytes()).hexdigest(),
    "fixture_sha256":hashlib.sha256((BUNDLE/"resource_fixture.py").read_bytes()).hexdigest(),
    "actual_train_algebra_runs":0,"real_train_data_read":False,"model_calls":0,"ndu_roots":0,
    "scope":"only synthetic resource shim and ECHILD supervision; not actual train source qualification",
    "rss_observation_is_not_cgroup":True}
write("CONTROL_RESULT.json",observed)
print(json.dumps(observed,sort_keys=True),flush=True)
raise SystemExit(0 if observed["passed"] else 1)
