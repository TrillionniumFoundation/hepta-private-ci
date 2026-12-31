"""Cold stored-solution consumer; NumPy/original guard only, no SciPy or solver."""
import os,resource,sys
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
import argparse,io,json,time,traceback,platform
import numpy as np
from recovery_common import ROOT,ORIGINAL,need,pin,sha,write,verify_freeze,load_problem,process_state
from frozen_stored_ops import materialize,additional_stored_check
from posterior_guard import certify as original_certify
def main(name,solution_sha):
 start=time.perf_counter();out=ROOT/"actual_once"/(name+"_consumer");out.mkdir(exist_ok=False)
 state=dict(schema="hepta.joint-positive.saved-solution-consumer.bd719729.v1",
  representation=name,status="preparing",lp_calls=0,new_state_calls=0,core_forward_calls=0,
  candidate_generated=False,head_readout_rows_completed=0,guard_completed=False,accepted=False)
 try:
  old=verify_freeze();need("scipy"not in sys.modules,"Cold consumer must not import SciPy")
  if name=="hcsn":
   need(solution_sha=="8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d","Original HCSN solution identity")
   solved=old["probes"]["hcsn"]["raw_solver_result"];source=ORIGINAL/"science/RESULT.json"
  else:
   source=ROOT/"actual_once/ewma_solver/RAW_RESULT.json"
   data=json.loads(pin(source,solution_sha))
   need(data["case"]=="ewma"and data["lp_call_attempts"]==1,"One continued EWMA solver")
   solved=data["raw_solver_result"]
  need(solved["status"]==0 and solved["success"],"Successful stored proposal required")
  values=np.asarray(solved["x"],dtype="<f8");need(values.shape==(60,)and np.isfinite(values).all()and np.all(values>=0),"Finite nonnegative stored solution")
  state.update(solution_source_sha256=solution_sha,solution_file=str(source),reported_buffered_objective=solved["fun"],
   pre_guard_environment=process_state(),python=platform.python_version(),numpy=np.__version__,
   scipy_imported=False,source_freeze_sha256=sha((ROOT/"SOURCE_FREEZE.json").read_bytes()))
  write(out/"STATUS.json",state)
  p=load_problem(name)
  candidate,delta,a=materialize(values,p["prior"])
  candidate.flags.writeable=False
  raw=candidate.tobytes()
  with (out/"CANDIDATE.f32").open("xb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
  stream=io.BytesIO();np.savez(stream,**{name+"_prior":p["prior"],name+"_joint_candidate":candidate})
  fields=stream.getvalue()
  with (out/"FIELDS.npz").open("xb")as f:f.write(fields);f.flush();os.fsync(f.fileno())
  state.update(candidate_generated=True,candidate_array_sha256=sha(raw),candidate_bytes=len(raw),
   fields_archive_sha256=sha(fields),field_key=name+"_joint_candidate",actual_field_shape=[2,48],
   actual_field_dtype="<f4",proposal_delta=delta.tolist(),proposal_q_a=a.tolist(),
   before_actual_guard=process_state())
  write(out/"CANDIDATE_IDENTITY.json",{k:state[k]for k in ("representation","solution_source_sha256","candidate_array_sha256","candidate_bytes","fields_archive_sha256","field_key","actual_field_shape","actual_field_dtype")})
  write(out/"STATUS.json",state)
  check=original_certify(candidate,p["prior"],p["h"][p["ids"]],p["signs"],p["mu"],p["rms"],4.)
  state["original_guard_check"]=check;state["guard_completed"]=True;state["head_readout_rows_completed"]=354
  write(out/"STATUS.json",state)
  state["stored_check"]=additional_stored_check(candidate,p["prior"],p["rms"],check)
  state.update(status="completed",accepted=bool(state["stored_check"]["accepted"]),post_guard_environment=process_state())
 except BaseException as error:
  state.update(status="failed",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 finally:
  state.update(elapsed_seconds=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
  write(out/"STATUS.json",state);write(out/"QUALIFICATION.json",state)
 print(json.dumps({k:state.get(k)for k in ("representation","status","accepted","candidate_array_sha256","candidate_bytes","elapsed_seconds","peak_rss_bytes","head_readout_rows_completed")}),flush=True)
 return 0 if state["status"]=="completed"else 1
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--case",choices=("hcsn","ewma"),required=True);p.add_argument("--solution-sha256",required=True);a=p.parse_args()
 raise SystemExit(main(a.case,a.solution_sha256))
