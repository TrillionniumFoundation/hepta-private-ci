"""Single fixed scientific child; absolute deadlines, no retry, durable artifact closure."""
from __future__ import annotations
import argparse,hashlib,json,os,resource,signal,stat,subprocess,sys,time,zipfile
from pathlib import Path
START=time.monotonic();SUCCESS=START+480;HARD=START+484
def interrupted(signum,frame):raise TimeoutError("owner wall/CPU deadline")
signal.signal(signal.SIGALRM,interrupted);signal.signal(signal.SIGXCPU,interrupted)
signal.setitimer(signal.ITIMER_REAL,max(.001,SUCCESS-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(20,961))
resource.setrlimit(resource.RLIMIT_AS,(536870912,8589934592))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
TASK=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TASK/"source"))
from once_common import (need,sha,wire,descriptor,read_exact,write_json,write_new,
 load_contract,verify_descriptors,RESOURCE,EXECUTION_ID,EXPECTED_PYTHON,cgroup_identity,root_input_plan)
PROCESS=None;LEADER=None;CLEANED=False;CLEANUP={}
def child_limits():
 resource.setrlimit(resource.RLIMIT_CPU,(960,961))
 resource.setrlimit(resource.RLIMIT_AS,(8589934592,8589934592))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 resource.setrlimit(resource.RLIMIT_NOFILE,(256,256))
 allowed=sorted(os.sched_getaffinity(0));need(allowed==[0,1],"two bound available CPUs")
 os.sched_setaffinity(0,set(allowed[:2]))
def observe_leader():
 need(LEADER is not None,"leader not registered")
 return os.waitid(os.P_PID,LEADER,os.WEXITED|os.WNOHANG|os.WNOWAIT)
def cleanup():
 global CLEANED,CLEANUP
 if CLEANED:return CLEANUP
 CLEANED=True
 r={"attempted":LEADER is not None,"leader_pid":LEADER,"WNOWAIT_before_reap":False,
    "term_sent":False,"kill_sent":False,"reaped":False,"returncode":None}
 if LEADER is None:CLEANUP=r;return r
 observed=observe_leader();r["WNOWAIT_before_reap"]=observed is not None
 if observed is None:
  try:os.killpg(LEADER,signal.SIGTERM);r["term_sent"]=True
  except ProcessLookupError:pass
  grace=min(HARD-1,time.monotonic()+.75)
  while time.monotonic()<grace:
   if observe_leader() is not None:break
   time.sleep(min(.025,max(.001,grace-time.monotonic())))
 # Keep the owned leader unreaped until the final process-group kill.
 # The still-owned PID/PGID cannot be reused before this direct wait.
 try:os.killpg(LEADER,signal.SIGKILL);r["kill_sent"]=True
 except ProcessLookupError:pass
 need(time.monotonic()<HARD,"cleanup deadline before reap")
 rc=PROCESS.wait(timeout=max(.001,HARD-time.monotonic()))
 r["returncode"]=rc;r["reaped"]=True;CLEANUP=r;return r
def file_list(root):
 rows=[]
 for p in sorted(root.rglob("*")):
  need(not p.is_symlink(),"artifact symlink rejected")
  if p.is_file():rows.append(descriptor(p))
 return rows
def bounded_output(rows):
 need(sum(d["bytes"] for d in rows)<=RESOURCE["output_bytes_max"],"output byte budget")
def archive_once(out,c,inf,source_freeze):
 members={};data=[]
 for d in file_list(out):
  relative="actual/"+Path(d["path"]).relative_to(out).as_posix()
  members[relative]=d
 for d in source_freeze["files"]:
  q=TASK/d["path"];members["source_bundle/"+d["path"]]=descriptor(q)
 for name in ("SOURCE_FREEZE.json","RUN_CONFIG.json","ROOT_ADMISSION.json","FINAL_EXECUTION_REVIEW.json"):
  members["source_bundle/"+name]=descriptor(TASK/name)
 members["source_bundle/INPUT_FREEZE.json"]=c["input_freeze"]
 pin=root_input_plan(json.loads(read_exact(next(d for d in inf["files"] if d["path"]==str(TASK/"FIXED_INPUTS.json")))))
 for d in pin["official_files"]:data.append(d)
 for case in pin["cases"]:data.extend((case["checkpoint"],case["training_metadata"]))
 data.extend(pin["raw_files"])
 for d in data:
  relative="fixed_public_inputs/"+d["sha256"]+"/"+Path(d["path"]).name
  need(relative not in members or members[relative]==d,"archive identity collision");members[relative]=d
 manifest={"schema":"hepta.diagnosis-repair.archive-manifest.v1",
  "execution_id":EXECUTION_ID,"members":[dict(member=k,**v) for k,v in sorted(members.items())],
  "runtime_key_binary_bytes_embedded":False,
  "prior_environment_binding_raw_object_embedded":False,"archive_metadata_not_new_science":True}
 md=write_json(out/"ARTIFACT_MANIFEST.json",manifest)
 members["actual/ARTIFACT_MANIFEST.json"]=md
 total=sum(d["bytes"] for d in members.values());need(total<=RESOURCE["output_bytes_max"],"archive input extent")
 zpath=out/"DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip"
 with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,d in sorted(members.items()):
   need(time.monotonic()<SUCCESS,"archive deadline")
   raw=read_exact(d);z.writestr(name,raw)
 os.chmod(zpath,0o600)
 with zpath.open("rb") as f:os.fsync(f.fileno())
 pfd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(pfd)
 finally:os.close(pfd)
 zd=descriptor(zpath);need(zd["bytes"]<=RESOURCE["artifact_bytes_max"]-1048576,"ZIP export extent with final metadata reserve")
 # No scientific recomputation: complete CRC and member size/SHA readback only.
 with zipfile.ZipFile(zpath) as z:
  need(z.namelist()==sorted(members),"archive namespace")
  for name,d in members.items():
   need(time.monotonic()<SUCCESS,"archive readback deadline")
   raw=z.read(name);need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"archive readback")
 return {"zip":zd,"manifest":md,"members":len(members),"uncompressed_bytes":total}

def run(args):
 global PROCESS,LEADER
 out=TASK/"execution_once";out.mkdir(mode=0o700,exist_ok=False)
 intent=write_json(out/"OWNER_INTENT.json",{"schema":"hepta.diagnosis-repair.owner-intent.v1",
  "execution_id":EXECUTION_ID,"pid":os.getpid(),"config_sha256":args.config_sha,
  "admission_sha256":args.admission_sha,"resources":RESOURCE,"one_child_maximum":1,
  "success_monotonic_deadline_ns":int(SUCCESS*1e9),"hard_monotonic_deadline_ns":int(HARD*1e9)})
 c,a,sf,inf,inputs,pre=load_contract(args.config,args.config_sha,args.admission,args.admission_sha,SUCCESS)
 cg=cgroup_identity();allowed=sorted(os.sched_getaffinity(0));need(allowed==[0,1],"two bound visible CPUs")
 os.sched_setaffinity(0,set(allowed[:2]))
 stdout_path=out/"worker.stdout";stderr_path=out/"worker.stderr"
 stdout=stdout_path.open("xb");stderr=stderr_path.open("xb")
 for f in (stdout,stderr):os.fchmod(f.fileno(),0o600)
 cmd=[EXPECTED_PYTHON,"-I","-B",str(TASK/"source"/"run_worker.py"),
  "--config",args.config,"--config-sha",args.config_sha,
  "--admission",args.admission,"--admission-sha",args.admission_sha,
  "--absolute-deadline-ns",str(int(SUCCESS*1e9))]
 result=None;error=None
 try:
  # Mask only the spawn/registration critical section. The child explicitly
  # installs its handlers and then unblocks these inherited signals.
  mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU})
  try:
   PROCESS=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
    cwd=str(TASK),start_new_session=True,preexec_fn=child_limits,close_fds=True)
   LEADER=PROCESS.pid
  finally:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
  resource.setrlimit(resource.RLIMIT_CPU,(20,21))
  resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
  write_json(out/"CHILD_DISPATCH.json",{"execution_id":EXECUTION_ID,"argv":cmd,
   "pid":LEADER,"pgid":LEADER,"new_session":True,"actual_cgroup":cg,
   "launches":1,"automatic_retry":False})
  while True:
   need(time.monotonic()<SUCCESS,"owner success deadline")
   for f in (stdout,stderr):need(os.fstat(f.fileno()).st_size<=RESOURCE["log_bytes_max"],"live log cap")
   if observe_leader() is not None:break
   time.sleep(.05)
 except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc)[:4096]}
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  remaining=HARD-time.monotonic()
  if remaining>0:signal.setitimer(signal.ITIMER_REAL,remaining)
  try:clean=cleanup()
  except BaseException as exc:
   clean=dict(CLEANUP);clean["cleanup_error"]={"type":type(exc).__name__,"message":str(exc)[:2048]}
   if error is None:error={"type":"CleanupFailure","message":str(exc)[:4096]}
  for f in (stdout,stderr):
   try:
    f.flush();os.fsync(f.fileno())
    need(os.fstat(f.fileno()).st_size<=RESOURCE["log_bytes_max"],"final log cap")
   except BaseException as exc:
    if error is None:error={"type":"LogFailure","message":str(exc)[:4096]}
   finally:f.close()
  if time.monotonic()<SUCCESS:
   signal.setitimer(signal.ITIMER_REAL,max(.001,SUCCESS-time.monotonic()))
  else:signal.setitimer(signal.ITIMER_REAL,max(.001,HARD-time.monotonic()))
 need(error is None,"child lifecycle "+str(error))
 need(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024<=RESOURCE["worker_rss_success_cap_bytes"],"worker observed RSS success cap (not a physical hard limit)")
 need(clean.get("reaped") is True and clean.get("returncode")==0,"actual worker exit")
 wt=json.loads((out/"WORKER_TERMINAL.json").read_bytes())
 need(wt["status"]=="completed" and wt["exit_code"]==0 and wt["error"] is None,"worker terminal")
 result=json.loads(read_exact(wt["result"]))
 need(result["schema"]=="hepta.diagnosis-repair.current-source-result.v1"
      and result["status"]=="completed_current_source_adapter"
      and result["all_fixed_arms_completed"] is True,"actual numerical completion")
 need(result["case_count"]==9 and result["fixed_state_slots"]==324
      and result["counts"]["optimizer_steps_source_inferred_completed"]==72000
      and result["counts"]["adam_epoch_yields"]==18000
      and result["counts"]["metric_capture_argmax_returns"]==5508
      and result["counts"]["prediction_vectors_persisted"]==972
      and result["counts"]["prediction_bytes_persisted"]==5241996,"fixed scientific counts")
 need(result["test_selected_winner"] is None and result["test_used_for_training"] is False
      and result["production_adoption_count"]==0,"selection boundary")
 post=verify_descriptors(inputs,SUCCESS);need(post==pre,"complete original input preservation")
 bounded_output(file_list(out))
 archive=archive_once(out,c,inf,sf)
 need(time.monotonic()<SUCCESS,"all artifacts before success deadline")
 return {"result":wt["result"],"worker_terminal":descriptor(out/"WORKER_TERMINAL.json"),
  "archive":archive,"input_precheck":pre,"input_postcheck":post,"cleanup":clean,
  "actual_cgroup":cg,"owner_intent":intent,"child_dispatch":descriptor(out/"CHILD_DISPATCH.json")}
def main(argv=None):
 p=argparse.ArgumentParser()
 p.add_argument("--config",required=True);p.add_argument("--config-sha",required=True)
 p.add_argument("--admission",required=True);p.add_argument("--admission-sha",required=True)
 args=p.parse_args(argv);result=None;error=None;code=1
 try:result=run(args);code=0
 except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc)[:4096]}
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  remaining=HARD-time.monotonic()
  if remaining>0:
   signal.setitimer(signal.ITIMER_REAL,remaining)
   try:
    if not CLEANED:cleanup()
    out=TASK/"execution_once"
    if out.is_dir():
     terminal=write_json(out/"OWNER_TERMINAL.json",{
      "schema":"hepta.diagnosis-repair.owner-terminal.v1","execution_id":EXECUTION_ID,
      "status":"completed" if code==0 else "failed","exit_code":code,"result":result,"error":error,
      "cleanup":CLEANUP,"one_child_started":LEADER is not None,"automatic_retry":False,
      "elapsed_before_terminal_fsync_s":time.monotonic()-START,
      "elapsed_kind":"overlapping_prefix_before_final_fsync",
      "process_cpu_s":time.process_time(),"children_usage":list(resource.getrusage(resource.RUSAGE_CHILDREN)),
      "existing_artifacts_preserved":True,"partial_science_unknown_if_no_worker_return":True,
      "production_adoption_count":0})
     bounded_output(file_list(out))
     elapsed=time.monotonic()-START
     if code==0 and elapsed>480:code=1
     print(json.dumps({"exit_code":code,"terminal":terminal,
      "elapsed_after_terminal_fsync_s":elapsed,"elapsed_kind":"owner_interval_through_terminal_fsync",
      "not_whole_workflow_end_to_end":True},sort_keys=True),flush=True)
   except BaseException as exc:
    code=1;print(json.dumps({"terminal_failed":type(exc).__name__,"error":str(exc)[:2048]}),flush=True)
  else:code=1
  signal.setitimer(signal.ITIMER_REAL,0)
 return code
if __name__=="__main__":raise SystemExit(main())
