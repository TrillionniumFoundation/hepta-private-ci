"""One explicitly authorized continuation; no HCSN re-solve and at most one EWMA call."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback
ROOT=Path(__file__).resolve().parent;OLD=ROOT.parent;OUT=ROOT/"actual_once"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def write(path,value):
 b=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode();tmp=path.with_name(path.name+".pending")
 with tmp.open("wb")as f:f.write(b);f.flush();os.fsync(f.fileno())
 tmp.replace(path);return sha(b)
started=time.perf_counter();child=None;owned=False
state=dict(schema="hepta.joint-positive.explicit-continuation.bd719729.v1",
 utc=datetime.now(timezone.utc).isoformat(),status="preparing",hcsn_lp_repeated=False,
 original_family_lp_calls=1,continuation_lp_calls=0,family_lp_calls=1,
 previously_completed_other_unit_lp_calls=4,upstream_unknown_lp_calls=None,
 candidates={},steps={},resource_limits=dict(cpu=1,child_address_space_bytes=1<<30,
 family_scientific_seconds=180,continuation_supervisor_seconds=240))
def alarm(sig,frame):raise TimeoutError("Continuation supervisor deadline")
signal.signal(signal.SIGALRM,alarm);signal.alarm(240)
try:
 need(not OUT.exists(),"Continuation already has a disposition; no automatic replay")
 OUT.mkdir();owned=True
 freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
 for n,h in freeze["source_sha256"].items():need(sha((ROOT/n).read_bytes())==h,"Continuation source pin")
 protocol=json.loads((ROOT/"PROTOCOL.json").read_text())
 for rel,h in protocol["original_pins"].items():need(sha((OLD/rel).read_bytes())==h,"Original failed record pin "+rel)
 original=json.loads((OLD/"science/RESULT.json").read_text())
 prior_run=json.loads((OLD/"ROG_EXECUTION.json").read_text())
 need(original["lp_call_attempts"]==1 and set(original["probes"])=={"hcsn"},"Original count fence")
 need(prior_run["child_exit_code"]==1 and not Path("/proc/"+str(prior_run["child_pid"])).exists(),"Original worker not terminal/absent")
 need(not (OLD/"science/ewma_LP_INPUT.json").exists(),"EWMA was already prepared")
 state["original_process_seconds"]=prior_run["scientific_process_seconds"]
 state["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 state["actual_affinity"]=sorted(os.sched_getaffinity(0))
 mem=dict(x.split(":",1)for x in Path("/proc/meminfo").read_text().splitlines())
 state["mem_available_kib"]=int(mem["MemAvailable"].strip().split()[0])
 need(state["mem_available_kib"]>=2*1024*1024,"Less than 2GiB host headroom")
 env=os.environ.copy()
 for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[key]="1"
 consumed=state["original_process_seconds"]
 def run(label,argv):
  global child,consumed
  remaining=180-consumed;need(remaining>0,"Original family scientific budget exhausted")
  entry=dict(argv=argv,started_utc=datetime.now(timezone.utc).isoformat(),timeout_seconds=min(60.,remaining))
  state["steps"][label]=entry;write(OUT/"OWNER_STATE.json",state)
  tick=time.perf_counter()
  with (OUT/(label+".stdout")).open("xb")as sout,(OUT/(label+".stderr")).open("xb")as serr:
   child=subprocess.Popen(argv,cwd=ROOT,env=env,stdout=sout,stderr=serr,start_new_session=True)
   entry["pid"]=child.pid
   try:entry["exit_code"]=child.wait(timeout=min(60.,remaining))
   except subprocess.TimeoutExpired:
    entry["timeout_reached"]=True;os.killpg(child.pid,signal.SIGTERM)
    try:child.wait(timeout=3)
    except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
    entry["exit_code"]=child.returncode
  entry["seconds"]=time.perf_counter()-tick;consumed+=entry["seconds"]
  state["family_scientific_process_seconds"]=consumed;write(OUT/"OWNER_STATE.json",state)
  child=None
  return entry
 run("hcsn_consumer",[sys.executable,"-B",str(ROOT/"consume_saved_solution.py"),"--case","hcsn","--solution-sha256",protocol["original_pins"]["science/RESULT.json"]])
 state["ewma_dispatch_intent"]=dict(remaining_lp_budget=1,hcsn_resolve_forbidden=True)
 write(OUT/"OWNER_STATE.json",state)
 run("ewma_solver",[sys.executable,"-B",str(ROOT/"ewma_solver_once.py")])
 attempt=OUT/"ewma_solver/LP_ATTEMPT.json";raw=OUT/"ewma_solver/RAW_RESULT.json"
 if attempt.exists():
  n=json.loads(attempt.read_text())["lp_call_attempts"];need(n==1,"EWMA call counter")
  state["continuation_lp_calls"]=n
 state["family_lp_calls"]=1+state["continuation_lp_calls"]
 need(state["family_lp_calls"]<=2,"Original family LP cap")
 if raw.exists():
  value=json.loads(raw.read_text());state["ewma_solver_status"]=value.get("solver_status")
  state["ewma_raw_result_sha256"]=sha(raw.read_bytes())
  if value.get("solver_status")==0 and value.get("solver_success"):
   run("ewma_consumer",[sys.executable,"-B",str(ROOT/"consume_saved_solution.py"),"--case","ewma","--solution-sha256",state["ewma_raw_result_sha256"]])
 for name in ("hcsn","ewma"):
  path=OUT/(name+"_consumer")/"QUALIFICATION.json"
  if path.exists():
   value=json.loads(path.read_text())
   state["candidates"][name]={k:value.get(k)for k in ("status","accepted","candidate_generated","candidate_array_sha256","candidate_bytes","fields_archive_sha256","head_readout_rows_completed","guard_completed","elapsed_seconds","peak_rss_bytes")}
   state["candidates"][name]["qualification_sha256"]=sha(path.read_bytes())
  else:state["candidates"][name]={"accepted":False,"qualification_missing":True}
 state["accepted_candidates"]=[n for n,v in state["candidates"].items()if v.get("accepted")is True]
 state["our_cumulative_lp_calls"]=4+state["family_lp_calls"]
 state["status"]="all_continuation_steps_terminal"
except BaseException as error:
 state.update(status="continuation_failed",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 if child is not None and child.poll()is None:
  try:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
  except Exception as e:state["cleanup_error"]=str(e)
finally:
 signal.alarm(0);state["continuation_owner_seconds"]=time.perf_counter()-started
 if owned:
  attempt=OUT/"ewma_solver/LP_ATTEMPT.json"
  if attempt.exists():
   try:
    count=json.loads(attempt.read_text())["lp_call_attempts"]
    need(count==1,"EWMA durable counter outside allowed range")
    state["continuation_lp_calls"]=count
   except Exception as err:state["counter_reconciliation_error"]=str(err);state["continuation_lp_calls"]=None
  state["family_lp_calls"]=None if state["continuation_lp_calls"]is None else 1+state["continuation_lp_calls"]
  state["our_cumulative_lp_calls"]=None if state["family_lp_calls"]is None else 4+state["family_lp_calls"]
  write(OUT/"OWNER_STATE.json",state);write(OUT/"CONTINUATION_RESULT.json",state)
 print(json.dumps(state,sort_keys=True),flush=True)
