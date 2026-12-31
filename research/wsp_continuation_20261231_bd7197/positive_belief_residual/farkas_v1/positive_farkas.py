"""Two frozen normalized Farkas LPs; exact certificate correction on stored original-mu rows."""
from datetime import datetime, timezone
from fractions import Fraction
import argparse, hashlib, io, json, math, os
from pathlib import Path
import platform, resource, sys, time, traceback, uuid
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
 os.environ[key]="1"
AFFINITY_BEFORE=sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0,{AFFINITY_BEFORE[0]})
resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
import numpy as np
import scipy
from scipy.optimize import linprog
ROOT=Path(__file__).resolve().parent
PINS={"hcsn_LP_INPUT.json":"c0a1ead882a43bfef6ee834bc91255b202cc05a0103408a799a5f2202dc9bf14",
 "ewma_LP_INPUT.json":"dc6edebc9fc3e3408b745fe07dee27b6370717bcd43857e424fc70281b37e669"}
OPTIONS=dict(presolve=True,maxiter=10000,time_limit=10.,
 primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
 simplex_dual_edge_weight_strategy="steepest-devex")
F=lambda x:Fraction.from_float(float(x))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(condition,message):
 if not condition:raise ValueError(message)
def write(path,value):
 raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
 p=path.with_name(path.name+".pending")
 with p.open("wb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
 p.replace(path);return sha(raw)
def jsonify(v):
 if isinstance(v,dict):return {str(k):jsonify(x)for k,x in v.items()}
 if isinstance(v,np.ndarray):return jsonify(v.tolist())
 if isinstance(v,(tuple,list)):return [jsonify(x)for x in v]
 if isinstance(v,np.generic):return jsonify(v.item())
 if isinstance(v,float)and not math.isfinite(v):return {"nonfinite":repr(v)}
 return v
def outward(v,up=False):
 a=float(v)
 if (up and F(a)<v)or(not up and F(a)>v):a=math.nextafter(a,math.inf if up else -math.inf)
 return a
def exact_certificate(proposal,matrix,rhs,cost,named):
 values=np.asarray(proposal,dtype="<f8")
 need(values.shape==(355,)and np.isfinite(values).all(),"Finite 355-variable returned proposal")
 lam=[F(x)for x in values[:354]]
 need(all(x>=0 for x in lam),"Negative returned lambda; no clipping")
 need(values[-1]>=0,"Negative returned nu")
 projection=[sum(lam[i]*matrix[i][j]for i in range(354))for j in range(12)]
 need(all(x>=0 for x in cost),"Negative cost coordinate")
 zero_fail=[j for j in range(12)if cost[j]==0 and projection[j]>0]
 if zero_fail:
  return dict(certificate_valid=False,original_mu_budget_four_infeasible_proved=False,
   reason="Positive dual projection on a zero-cost coordinate",zero_cost_failures=zero_fail,
   lambda_exact=list(map(str,lam)),projection_exact=list(map(str,projection)))
 nu=max([Fraction(0)]+[projection[j]/cost[j]for j in range(12)if cost[j]>0])
 inequalities=[projection[j]<=nu*cost[j]for j in range(12)]
 value=sum(lam[i]*rhs[i]for i in range(354));gap=value-4*nu
 valid=all(x>=0 for x in lam)and nu>=0 and all(inequalities)
 need(valid,"Exact corrected certificate invalid")
 support=[dict(constraint_index=i,row_id=named["constraint_row_ids"][i],
   role=named["roles"][i],sign=named["signs"][i],lambda_exact=str(lam[i]),
   original_rhs_exact=str(rhs[i]))for i in range(354)if lam[i]]
 return dict(certificate_valid=valid,original_mu_budget_four_infeasible_proved=valid and gap>0,
  unbounded_budget_cone_infeasible_proved=valid and gap>0 and nu==0,
  lambda_exact=list(map(str,lam)),returned_nu_exact=str(F(values[-1])),
  corrected_nu_exact=str(nu),projection_exact=list(map(str,projection)),
  projection_inequalities_verified=inequalities,c_exact=list(map(str,cost)),
  lambda_rhs_exact=str(value),gap_exact=str(gap),gap_lower=outward(gap),
  normalization_before_correction_exact=str(sum(lam)+F(values[-1])),
  normalization_after_correction_exact=str(sum(lam)+nu),
  normalization_required_for_certificate=False,support=support,
  interpretation="Only frozen stored-feature original-mu constraints with fixed original 24 weights and nonnegative 12-coordinate residual at original q RMS budget 4. No state-generation, population or full-model impossibility claim.")

def main(output):
 start=time.perf_counter();output=Path(output);output.mkdir(parents=True,exist_ok=False)
 result=dict(schema="hepta.hcsn.positive-residual-normalized-farkas.bd719729.v1",
  execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
  provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
  status="preparing",scientific_order=["hcsn","ewma"],lp_call_attempts=0,
  prior_primal_lp_calls=2,scientific_retries=0,new_seeds=0,filter_calls=0,
  core_forward_calls=0,backward_passes=0,gradient_steps=0,new_validation_rows_decoded=0,
  state_generation_calls=0,candidate_fields_generated=0,probes={})
 def save():
  result["elapsed_seconds"]=time.perf_counter()-start
  write(output/"RESULT.json",result)
 save()
 try:
  freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
  for n,v in freeze["source_sha256"].items():need(sha((ROOT/n).read_bytes())==v,"Source pin "+n)
  result["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
  result["protocol_sha256"]=sha((ROOT/"PROTOCOL.json").read_bytes())
  environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
   executable_sha256=sha(Path(sys.executable).resolve().read_bytes()),machine=platform.machine(),
   platform=platform.platform(),affinity_before=AFFINITY_BEFORE,
   affinity_actual=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
   recorded_before_any_lp=True)
  result["environment_sha256"]=write(output/"ENVIRONMENT.json",environment)
  result["input_sha256"]=PINS;save()
  for name in ("hcsn","ewma"):
   raw=(ROOT/"inputs"/(name+"_LP_INPUT.json")).read_bytes()
   need(sha(raw)==PINS[name+"_LP_INPUT.json"],"Frozen exact matrix pin")
   named=json.loads(raw)
   matrix=[[Fraction(x)for x in row]for row in named["M_exact"]]
   required=list(map(Fraction,named["required_margins"]))
   parent=list(map(Fraction,named["fixed_parent_scores"]))
   signs=named["signs"];cost=list(map(Fraction,named["c_exact"]))
   need(len(matrix)==354 and all(len(row)==12 for row in matrix),"354x12 matrix")
   need(len(required)==len(parent)==len(signs)==354 and all(x in (-1,1)for x in signs),"354 original margins/signs")
   need(all(x>=0 for x in required)and len(cost)==12 and all(x>=0 for x in cost),"Original nonnegative margins/cost")
   need(named["admission_budget"]==4 and named["internal_norm_cap"]is None,"Original budget identity")
   need(len(set(named["constraint_row_ids"]))==354 and all(i in named["constraint_row_ids"]for i in (24220104,24220105)),"All protected row identities")
   rhs=[required[i]-int(signs[i])*parent[i]for i in range(354)]
   A=np.asarray([[float(matrix[i][j])for i in range(354)]+[-float(cost[j])]for j in range(12)],dtype="<f8")
   objective=np.asarray([-float(x)for x in rhs]+[4.],dtype="<f8")
   zeros=np.zeros(12,dtype="<f8");ones=np.ones((1,355),dtype="<f8")
   np.savez(output/(name+"_DUAL_ARRAYS.npz"),c=objective,A_ub=A,b_ub=zeros,A_eq=ones,b_eq=np.ones(1,dtype="<f8"))
   write(output/(name+"_ORIGINAL_MU_RHS.json"),dict(required_exact=list(map(str,required)),
    rhs_exact=list(map(str,rhs)),c_exact=list(map(str,cost)),all_costs_strictly_positive=all(x>0 for x in cost)))
   info=dict(phase="prepared",variables=355,original_constraints=354,dual_inequalities=12,
    dual_normalization_equalities=1,primal_margin="original archived mu; no 1.1 multiplier",
    primal_budget=4,all_c_strictly_positive=all(x>0 for x in cost),
    input_sha256=PINS[name+"_LP_INPUT.json"],solver_method="highs-ds",solver_options=OPTIONS,
    exact_infeasibility_claimed=False,lp_call_attempts=0)
   result["probes"][name]=info;save()
   info["phase"]="solver_running";info["lp_call_attempts"]=1;result["lp_call_attempts"]+=1;save()
   step=time.perf_counter()
   try:
    solved=linprog(objective,A_ub=A,b_ub=zeros,A_eq=ones,b_eq=np.ones(1),bounds=[(0.,None)]*355,
     method="highs-ds",options=OPTIONS)
    info.update(phase="solver_returned",solver_seconds=time.perf_counter()-step,
     solver_status=int(solved.status),solver_success=bool(solved.success),solver_message=str(solved.message),
     simplex_iterations=int(solved.nit),raw_solver_result=jsonify(dict(solved)))
    save()
    if solved.success and solved.status==0:
     info["reported_maximum_normalized_gap"]=-float(solved.fun)
     info["exact_certificate"]=exact_certificate(solved.x,matrix,rhs,cost,named)
     info["exact_infeasibility_claimed"]=info["exact_certificate"]["original_mu_budget_four_infeasible_proved"]
     info["phase"]="exact_certificate_checked"
    else:
     info.update(phase="solver_terminal_without_certificate",status_scope="No exact proof obtained.")
   except Exception as error:
    info.update(phase="probe_exception",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
   save()
  result.update(status="completed",all_two_lp_attempted=result["lp_call_attempts"]==2,
   certified_original_mu_infeasible=[n for n,v in result["probes"].items()if v.get("exact_infeasibility_claimed")],
   cumulative_primal_plus_dual_lp_calls=2+result["lp_call_attempts"])
 except Exception as error:
  result.update(status="failed_before_or_between_probes",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 finally:
  result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024;save()
  write(output/"EXECUTION_RECEIPT.json",dict(execution_id=result["execution_id"],status=result["status"],
   lp_call_attempts=result["lp_call_attempts"],scientific_retries=0,elapsed_seconds=time.perf_counter()-start,
   peak_rss_bytes=result["peak_rss_bytes"],result_sha256=sha((output/"RESULT.json").read_bytes())))
 print(json.dumps(dict(status=result["status"],execution_id=result["execution_id"],lp_call_attempts=result["lp_call_attempts"],
  probes={n:dict(status=v.get("solver_status"),phase=v["phase"],proved=v.get("exact_infeasibility_claimed"),
   gap_lower=v.get("exact_certificate",{}).get("gap_lower"))for n,v in result["probes"].items()},
  elapsed_seconds=result["elapsed_seconds"],result_sha256=sha((output/"RESULT.json").read_bytes()))))
 return 0 if result["status"]=="completed"else 1
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--output-directory",required=True)
 raise SystemExit(main(p.parse_args().output_directory))
