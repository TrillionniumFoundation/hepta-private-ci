"""One owned CPU fallback process; no retries; all numerical source is frozen."""
import argparse,datetime,hashlib,json,os,resource,sys,time,traceback
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
parser=argparse.ArgumentParser()
parser.add_argument("--freeze-sha",required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parent
started=time.monotonic()
if sha(root/"SOURCE_FREEZE.json")!=args.freeze_sha:raise ValueError("caller-bound freeze differs")
freeze=json.loads((root/"SOURCE_FREEZE.json").read_text())
for name,expected in freeze["files"].items():
    if sha(root/name)!=expected:raise ValueError("frozen bytes differ: "+name)
protocol=json.loads((root/"RUN_PROTOCOL.json").read_text())
if sha(root.parent/"COORDINATOR_INPUTS.npz")!=protocol["input_sha256"]:raise ValueError("input differs")
with (root/"EXECUTION_STARTED.json").open("x") as f:json.dump({"protocol":protocol["id"],"freeze_sha256":args.freeze_sha,"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"pid":os.getpid(),"scientific_calls_before_dispatch":0},f)
receipt={"schema":"pft.rog-case03-array-execution.v1","protocol":protocol["id"],"source_freeze_sha256":args.freeze_sha,"complete":False,"scientific_success":False,"automatic_retries":0,"new_cloud_jobs":0,"new_model_forwards":0}
result=None
try:
    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
    allowed=os.sched_getaffinity(0)
    os.sched_setaffinity(0,{max(allowed)})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_CPU,(550,560))
    resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    receipt["resource_admission"]={"affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),"address_space_limit":resource.getrlimit(resource.RLIMIT_AS),"cpu_limit":resource.getrlimit(resource.RLIMIT_CPU),"per_file_limit":resource.getrlimit(resource.RLIMIT_FSIZE)}
    sys.path.insert(0,str(root/"deps"))
    sys.path.insert(0,str(root/"run"))
    os.chdir(root/"run")
    import case03_array_runner
    result=case03_array_runner.main(protocol)
    receipt["complete"]=bool(result["complete"])
    receipt["scientific_success"]=bool(result["scientific_success"])
except BaseException as error:
    receipt["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
finally:
    errors=[]
    for name,expected in freeze["files"].items():
        try:
            if sha(root/name)!=expected:errors.append("source changed: "+name)
        except BaseException as e:errors.append("source recheck failed: "+name+": "+repr(e))
    if sha(root/"SOURCE_FREEZE.json")!=args.freeze_sha:errors.append("source freeze changed")
    if sha(root.parent/"COORDINATOR_INPUTS.npz")!=protocol["input_sha256"]:errors.append("input changed")
    receipt["integrity_errors"]=errors
    receipt["source_and_input_unchanged"]=not errors
    if errors:receipt["complete"]=receipt["scientific_success"]=False
    receipt["wall_seconds"]=time.monotonic()-started
    receipt["process_cpu_seconds"]=time.process_time()
    receipt["peak_rss_KiB_linux"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt["finished_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt["artifacts"]={p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in (root/"run").iterdir() if p.is_file() and p.name in protocol["output_artifacts"]}
    with (root/"EXECUTION_RECEIPT.json").open("x") as f:json.dump(receipt,f,indent=2,allow_nan=False);f.write("\n")
print(json.dumps(receipt),flush=True)
raise SystemExit(0 if receipt["complete"] else 1)
