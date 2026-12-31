"""The one previously unattempted EWMA LP. No post-solver BLAS or candidate materialization."""
import os,resource
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
import json,time,traceback,platform
import numpy as np
import scipy
from scipy.optimize import linprog
from recovery_common import ROOT,ORIGINAL,verify_freeze,load_problem,lp_arrays,write,sha,jsonify,process_state
OPTIONS=dict(presolve=True,maxiter=10000,time_limit=10.,
 primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
 simplex_dual_edge_weight_strategy="steepest-devex")
def main():
 start=time.perf_counter();out=ROOT/"actual_once/ewma_solver";out.mkdir(exist_ok=False)
 result=dict(schema="hepta.joint-positive.remaining-ewma-lp.bd719729.v1",case="ewma",
  status="preparing",lp_call_attempts=0,original_hcsn_lp_calls=1,hcsn_lp_repeated=False,
  state_generation_calls=0,core_forward_calls=0,candidate_fields_generated=0)
 try:
  verify_freeze();p=load_problem("ewma");c,A,b=lp_arrays(p)
  np.savez(out/"LP_ARRAYS.npz",c=c,A_ub=A,b_ub=b,required=p["mu"],rms=p["rms"])
  result.update(source_freeze_sha256=sha((ROOT/"SOURCE_FREEZE.json").read_bytes()),
   original_source_freeze_sha256=sha((ORIGINAL/"SOURCE_FREEZE.json").read_bytes()),
   arrays_sha256=sha((out/"LP_ARRAYS.npz").read_bytes()),solver_options=OPTIONS,
   python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
   before_solver=process_state())
  write(out/"STATUS.json",result)
  result.update(status="solver_running",lp_call_attempts=1)
  write(out/"LP_ATTEMPT.json",result);write(out/"STATUS.json",result)
  step=time.perf_counter()
  solved=linprog(c,A_ub=A,b_ub=b,bounds=[(0.,None)]*60,method="highs-ds",options=OPTIONS)
  result.update(status="solver_returned",solver_seconds=time.perf_counter()-step,
   raw_solver_result=jsonify(dict(solved)),solver_status=int(solved.status),
   solver_success=bool(solved.success),after_solver=process_state())
  write(out/"RAW_RESULT.json",result)
 except BaseException as error:
  result.update(status="failed",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 finally:
  result.update(elapsed_seconds=time.perf_counter()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
  write(out/"STATUS.json",result)
 print(json.dumps({k:result.get(k)for k in ("status","lp_call_attempts","solver_status","solver_success","elapsed_seconds","peak_rss_bytes")}),flush=True)
 return 0 if result["status"]=="solver_returned"else 1
if __name__=="__main__":raise SystemExit(main())
