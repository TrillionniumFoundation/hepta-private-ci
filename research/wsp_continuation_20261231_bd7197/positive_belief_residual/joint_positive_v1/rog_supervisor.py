"""One-shot ROG CPU fallback after authoritative Colab source-size rejection."""
from datetime import datetime, timezone
import hashlib, json, os, signal, subprocess, sys, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"science"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(path,data):
 raw=(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
 with path.open("xb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return sha(raw)
start=time.perf_counter()
record=dict(schema="hepta.hcsn.joint-positive-rog-execution.bd719729.v1",
 utc=datetime.now(timezone.utc).isoformat(),provider="ROG restricted CPU",
 scientific_timeout_seconds=180,supervisor_timeout_seconds=240,scientific_retry_count=0,
 science_started=False,child_exit_code=None)
child=None
def deadline(sig,frame):raise TimeoutError("240-second supervisor deadline")
signal.signal(signal.SIGALRM,deadline);signal.alarm(240)
try:
 binding=json.loads((ROOT/"ROG_EXECUTION_BINDING.json").read_text())
 if sha(Path(__file__).read_bytes())!=binding["supervisor_sha256"]:raise ValueError("Supervisor pin")
 record["execution_binding_sha256"]=sha((ROOT/"ROG_EXECUTION_BINDING.json").read_bytes())
 freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
 for n,expected in freeze["source_sha256"].items():
  if sha((ROOT/n).read_bytes())!=expected:raise ValueError("Source mismatch "+n)
 record["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
 for name,code in (("CLOUD_PLAN.private.json","COLAB_SOURCE_LIMIT_EXCEEDED"),("CLOUD_INSPECT_AFTER_REJECTION.private.json","REQUEST_NOT_FOUND")):
  raw=(ROOT/name).read_bytes()
  receipt=json.loads(raw)
  if receipt["request_id"]!="hcsn-joint-positive-bd719729-20261231-v1" or receipt["exit_code"]!=2:
   raise ValueError("Cloud decision not authoritative")
  decision=json.loads(receipt["stdout"])
  if decision.get("ok")is not False or decision.get("error",{}).get("code")!=code:
   raise ValueError("Cloud state unresolved")
  record[name+"_sha256"]=sha(raw)
 if OUT.exists():raise RuntimeError("Refuse to reuse scientific result directory")
 before=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{before[0]})
 record["affinity_before"]=before;record["affinity_actual"]=sorted(os.sched_getaffinity(0))
 mem=dict(line.split(":",1)for line in Path("/proc/meminfo").read_text().splitlines())
 record["mem_available_kib"]=int(mem["MemAvailable"].strip().split()[0])
 record["memory_pressure"]=Path("/proc/pressure/memory").read_text()
 if record["mem_available_kib"]<2*1024*1024:raise RuntimeError("Less than 2 GiB headroom; no LP")
 env=os.environ.copy();env["HCSN_EXECUTION_PROVIDER"]="ROG restricted CPU; Colab plan COLAB_SOURCE_LIMIT_EXCEEDED"
 for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[key]="1"
 command=[sys.executable,"-B",str(ROOT/"joint_positive.py"),"--output-directory",str(OUT)]
 record["child_started_utc"]=datetime.now(timezone.utc).isoformat()
 record["science_started"]=True
 cstart=time.perf_counter()
 with (ROOT/"science.stdout").open("xb")as sout,(ROOT/"science.stderr").open("xb")as serr:
  child=subprocess.Popen(command,cwd=ROOT,env=env,stdout=sout,stderr=serr,start_new_session=True)
  record["child_pid"]=child.pid
  try:record["child_exit_code"]=child.wait(timeout=180)
  except subprocess.TimeoutExpired:
   record["scientific_timeout_reached"]=True;os.killpg(child.pid,signal.SIGTERM)
   try:child.wait(timeout=3)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
   record["child_exit_code"]=child.returncode
 record["scientific_process_seconds"]=time.perf_counter()-cstart
 record["status"]="child_terminal"
except BaseException as error:
 record.update(status="supervisor_failure",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 if child is not None and child.poll()is None:
  try:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
  except Exception as failure:record["cleanup_error"]=str(failure)
finally:
 signal.alarm(0)
 record["supervisor_seconds"]=time.perf_counter()-start
 if (OUT/"RESULT.json").is_file():
  raw=(OUT/"RESULT.json").read_bytes();record["result_sha256"]=sha(raw)
  r=json.loads(raw)
  record["scientific_summary"]={k:r.get(k)for k in ("execution_id","status","lp_call_attempts","all_two_lp_attempted","accepted_stored_fields","elapsed_seconds","peak_rss_bytes")}
  record["solver_summary"]={name:dict(status=v.get("solver_status"),success=v.get("solver_success"),phase=v.get("phase"),accepted=v.get("stored_check",{}).get("accepted"),cost_upper=v.get("stored_check",{}).get("actual_cost_upper"),candidate_sha256=v.get("candidate_array_sha256"))for name,v in r.get("probes",{}).items()}
 write(ROOT/"ROG_EXECUTION.json",record)
 print(json.dumps(record,sort_keys=True),flush=True)
