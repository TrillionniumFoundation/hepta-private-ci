"""One old24-free, q12-nonnegative LP per representation; original stored TRAIN contract."""
from datetime import datetime, timezone
from fractions import Fraction
import argparse,gzip,hashlib,io,json,math,os
from pathlib import Path
import platform,resource,sys,time,traceback,uuid
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
AFFINITY_BEFORE=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{AFFINITY_BEFORE[0]})
resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
import numpy as np
import scipy
from scipy.optimize import linprog
from posterior_guard import certify as original_certify,outward
ROOT=Path(__file__).resolve().parent
PINS={
 "TRAIN_EPISODES.jsonl.gz":"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea",
 "TRAIN_FIELDS.npz":"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06",
 "ORIGINAL_CONSTRAINTS.json":"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4",
 "ORIGINAL_FIELDS.npz":"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5",
 "POSTERIOR_FIT_RESULT.json":"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718",
 "POSTERIOR_FIELDS.npz":"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade",
 "POSTERIOR_JOINT.npy":"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"}
OPTIONS=dict(presolve=True,maxiter=10000,time_limit=10.,
 primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
 simplex_dual_edge_weight_strategy="steepest-devex")
F=lambda x:Fraction.from_float(float(x))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def write(path,value):
 raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
 pending=path.with_name(path.name+".pending")
 with pending.open("wb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
 pending.replace(path);return sha(raw)
def jsonify(x):
 if isinstance(x,dict):return {str(k):jsonify(v)for k,v in x.items()}
 if isinstance(x,np.ndarray):return jsonify(x.tolist())
 if isinstance(x,(tuple,list)):return [jsonify(v)for v in x]
 if isinstance(x,np.generic):return jsonify(x.item())
 if isinstance(x,float)and not math.isfinite(x):return {"nonfinite":repr(x)}
 return x
def materialize(values,prior):
 need(values.shape==(60,)and np.isfinite(values).all()and np.all(values>=0),"Finite nonnegative u,v,a required; no clipping")
 delta=values[:24]-values[24:48];a=values[48:]
 candidate=prior.copy()
 with np.errstate(over="ignore",invalid="ignore"):
  candidate[0,:24]=np.asarray(prior[0,:24].astype(np.float64)+.5*delta,dtype="<f4")
  candidate[1,:24]=np.asarray(prior[1,:24].astype(np.float64)-.5*delta,dtype="<f4")
  half=np.asarray(.5*a,dtype="<f4")
  candidate[1,24::2]=half;candidate[1,25::2]=-half
  candidate[0,24::2]=-half;candidate[0,25::2]=half
 need(np.isfinite(candidate).all(),"F32 materialization overflow")
 return candidate,delta,a
def additional_stored_check(field,prior,rms,original_check):
 need(field.dtype==np.dtype("<f4")and field.shape==(2,48),"Actual F32 two-output field")
 need(np.array_equal(field[0],-field[1])and np.array_equal(prior[0],-prior[1]),"New/original centering")
 w=[[F(x)for x in row]for row in field];p=[[F(x)for x in row]for row in prior]
 two=[F(rms[j])*sum(abs(w[k][j]-p[k][j])for k in (0,1))for j in range(48)]
 metric=sum(two);effective=sum(F(rms[j])*abs(w[1][j]-w[0][j]-p[1][j]+p[0][j])for j in range(48))
 need(metric==effective,"Actual two-row absolute metric differs from original guard metric")
 a=[w[1][24+2*j]-w[0][24+2*j]for j in range(12)]
 need(all(x>=0 for x in a),"Stored q residual became negative")
 need(all(w[1][25+2*j]-w[0][25+2*j]==-a[j]for j in range(12)),"Stored q-pair antisymmetry")
 need(sum(two[24:])==sum((F(rms[24+2*j])+F(rms[25+2*j]))*a[j]for j in range(12)),"q raw-column cost")
 need(original_check["stored_rms_coordinate_l1_update"]==outward(metric,1),"Original guard metric agreement")
 return dict(accepted=original_check["accepted"]and metric<=4,
  actual_two_output_absolute_cost_exact=str(metric),actual_cost_upper=outward(metric,1),
  actual_old24_cost_exact=str(sum(two[:24])),actual_q24_cost_exact=str(sum(two[24:])),
  original_guard_metric_matches_two_row_cost=True,stored_budget_pass=metric<=4,
  new_and_parent_rows_centered=True,effective_q_a_nonnegative=True,q_pair_antisymmetric=True,
  effective_q_a_exact=list(map(str,a)),
  actual_old_score_update_exact=[str(w[1][j]-w[0][j]-p[1][j]+p[0][j])for j in range(24)],
  old24_changed_word_count=int(np.count_nonzero(field[:,:24].view("<u4")!=prior[:,:24].view("<u4"))),
  ideal_q_admission_claimed=False)

def main(output):
 start=time.perf_counter();output=Path(output);output.mkdir(parents=True,exist_ok=False)
 result=dict(schema="hepta.hcsn.old24-free-positive-q12.bd719729.v1",
  execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
  provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),status="preparing",
  scientific_order=["hcsn","ewma"],lp_call_attempts=0,prior_primal_and_dual_lp_calls=4,
  state_generation_calls=0,filter_calls=0,core_forward_calls=0,backward_passes=0,
  gradient_steps=0,new_seeds=0,new_validation_rows_decoded=0,scientific_retries=0,
  old_train_is_exposed_development=True,prior_validation_informed_design=True,
  production_adoptions=0,probes={})
 fields={}
 def save():
  result["elapsed_seconds"]=time.perf_counter()-start;write(output/"RESULT.json",result)
 def save_fields():
  buf=io.BytesIO();np.savez(buf,**fields);raw=buf.getvalue()
  pending=output/"FIELDS.npz.pending"
  with pending.open("wb")as f:f.write(raw);f.flush();os.fsync(f.fileno())
  pending.replace(output/"FIELDS.npz")
  result["fields_archive_sha256"]=sha(raw)
  result["field_array_sha256"]={n:sha(a.tobytes())for n,a in fields.items()};save()
 save()
 try:
  freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
  for n,h in freeze["source_sha256"].items():need(sha((ROOT/n).read_bytes())==h,"Source pin "+n)
  need(sha((ROOT/"posterior_guard.py").read_bytes())=="4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f","Unmodified original guard")
  result["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
  result["protocol_sha256"]=sha((ROOT/"PROTOCOL.json").read_bytes())
  result["contract_inputs_sha256"]=sha((ROOT/"CONTRACT_INPUTS.json").read_bytes())
  environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
   executable_sha256=sha(Path(sys.executable).resolve().read_bytes()),platform=platform.platform(),
   machine=platform.machine(),affinity_before=AFFINITY_BEFORE,affinity_actual=sorted(os.sched_getaffinity(0)),
   rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),recorded_before_any_lp=True)
  result["environment_sha256"]=write(output/"ENVIRONMENT.json",environment)
  raw={}
  for n,h in PINS.items():
   b=(ROOT/"inputs"/n).read_bytes();need(sha(b)==h,"Input member pin "+n);raw[n]=b
  index=json.loads((ROOT/"CONTRACT_INPUTS.json").read_text())
  need({n:v["sha256"]for n,v in index["files"].items()}==PINS,"Original member provenance")
  rows=[json.loads(line)for line in gzip.decompress(raw["TRAIN_EPISODES.jsonl.gz"]).splitlines()]
  need(len(rows)==384 and all(r["split"]=="train"for r in rows),"384 original TRAIN rows")
  old=json.loads(raw["ORIGINAL_CONSTRAINTS.json"]);fit=json.loads(raw["POSTERIOR_FIT_RESULT.json"])
  q=np.load(io.BytesIO(raw["POSTERIOR_JOINT.npy"]),allow_pickle=False)
  need(q.shape==(384,24)and q.dtype==np.dtype("<f8")and np.isfinite(q).all()and np.all(q>0),"Original joint posterior")
  need(sha(q.tobytes())=="e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d","Unchanged posterior payload")
  q_rms=np.asarray(fit["probes"]["hcsn"]["rms"][24:],dtype="<f8")
  need(np.array_equal(q_rms,np.asarray(fit["probes"]["ewma"]["rms"][24:])),"Shared original q RMS")
  loaded=[np.load(io.BytesIO(raw[n]),allow_pickle=False)for n in ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz")]
  q_exact=[[F(x)for x in row]for row in q]
  result.update(input_member_sha256=PINS,q_array_sha256=sha(q.tobytes()),
   original_archive_sha256=index["original_archive_sha256"],original_guard_sha256=index["original_guard_sha256"])
  save()
  for name in ("hcsn","ewma"):
   plan=old["probes"][name];saved=fit["probes"][name]
   old24=np.array(loaded[0][name+"_prior"],copy=True)
   need(old24.dtype==np.dtype("<f4")and old24.shape==(2,24),"Original 2x24 F32 parent")
   need(old24.tobytes()==loaded[1][name+"_prior"].tobytes()==loaded[2][name+"_prior"][:,:24].tobytes(),"Parent source identity")
   need(np.isfinite(old24).all()and np.array_equal(old24[0],-old24[1]),"Centered finite original parent")
   ids=np.asarray(plan["constraint_row_indices"],dtype=np.int64);signs=np.asarray(plan["constraint_signs"],dtype=np.int64)
   required=np.asarray(plan["required_margins"],dtype="<f8")
   need(len(ids)==354 and len(set(ids.tolist()))==354 and np.isin(signs,(-1,1)).all(),"354 original constraints")
   for left,right in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
    need(plan[left]==saved[right],"Unchanged original constraint "+left)
   need([rows[int(i)]["row_id"]for i in ids]==plan["constraint_row_ids"],"Named row order")
   need(all(i in plan["constraint_row_ids"]for i in (24220104,24220105)),"Wrong-parent-sign protections retained")
   need(plan["selected_seeds"]==[12010000,12010004,12010007,12010010],"Original selected targets")
   rms=np.r_[np.asarray(plan["rms"],dtype="<f8"),q_rms]
   need(np.array_equal(rms,np.asarray(saved["rms"]))and np.isfinite(rms).all()and np.all(rms>0),"Original RMS")
   h24=np.asarray([r["features"][name]for r in rows],dtype="<f8");h=np.column_stack((h24,q))
   need(h24.shape==(384,24)and np.isfinite(h).all()and np.max(abs(h))<=1+2e-12,"Original bounded stored features")
   prior=np.zeros((2,48),dtype="<f4");prior[:,:24]=old24;fields[name+"_prior"]=prior
   need(prior.tobytes()==loaded[2][name+"_prior"].tobytes(),"Full original 48D zero-q parent bytes")
   w0=[F(old24[1,j])-F(old24[0,j])for j in range(24)]
   old_cost=[F(x)for x in rms[:24]]
   q_cost=[F(rms[24+2*j])+F(rms[25+2*j])for j in range(12)]
   signed_old=[];signed_q=[];parent_scores=[];rhs=[]
   for index_i,sg,mu in zip(ids,signs,required):
    i=int(index_i);sign=int(sg)
    parent=sum(F(h24[i,j])*w0[j]for j in range(24))
    signed_old.append([sign*F(h24[i,j])for j in range(24)])
    signed_q.append([sign*(q_exact[i][2*j]-q_exact[i][2*j+1])for j in range(12)])
    parent_scores.append(parent);rhs.append(F(float(1.1*mu))-sign*parent)
   exact_input=dict(representation=name,score_convention="row1-row0",delta_direction="row0; ideal score update is -delta",
    constraint_row_ids=plan["constraint_row_ids"],constraint_row_indices=ids.tolist(),roles=plan["constraint_roles"],
    signs=signs.tolist(),required_margins=list(map(lambda x:str(F(x)),required)),
    fixed_parent_scores=list(map(str,parent_scores)),signed_old_H_exact=[[str(x)for x in row]for row in signed_old],
    signed_q_difference_exact=[[str(x)for x in row]for row in signed_q],
    buffered_rhs_exact=list(map(str,rhs)),old_cost_exact=list(map(str,old_cost)),
    q_cost_exact=list(map(str,q_cost)),primal_matrix="[-signed_old,+signed_old,signed_q]",
    scipy_A_ub="[+signed_old,-signed_old,-signed_q]",internal_norm_cap=None,admission_budget=4)
   exact_sha=write(output/(name+"_LP_INPUT.json"),exact_input)
   A=np.asarray([[float(x)for x in oldrow]+[-float(x)for x in oldrow]+[-float(x)for x in qrow]
     for oldrow,qrow in zip(signed_old,signed_q)],dtype="<f8")
   b=-np.asarray([float(x)for x in rhs],dtype="<f8")
   c=np.asarray([float(x)for x in old_cost+old_cost+q_cost],dtype="<f8")
   np.savez(output/(name+"_LP_ARRAYS.npz"),c=c,A_ub=A,b_ub=b,required=required,rms=rms)
   info=dict(phase="prepared",lp_call_attempts=0,variables=60,constraints=354,
    old24_weights_fixed=False,q12_variables_nonnegative=True,delta_direction="row0",
    score_convention="row1-row0",old24_parent_array_sha256=sha(old24.tobytes()),
    lp_input_sha256=exact_sha,solver_method="highs-ds",solver_options=OPTIONS,
    margin_buffer=1.1,acceptance_margin="original archived mu",internal_norm_cap=None,admission_budget=4,
    wrong_old_sign_row_ids=[24220104,24220105],mathematical_infeasibility_claimed=False,
    head_readout_rows_completed=0)
   result["probes"][name]=info;save_fields()
   info["phase"]="solver_running";info["lp_call_attempts"]=1;result["lp_call_attempts"]+=1;save()
   step=time.perf_counter()
   try:
    solved=linprog(c,A_ub=A,b_ub=b,bounds=[(0.,None)]*60,method="highs-ds",options=OPTIONS)
    info.update(phase="solver_returned",solver_seconds=time.perf_counter()-step,
     solver_status=int(solved.status),solver_success=bool(solved.success),solver_message=str(solved.message),
     simplex_iterations=int(solved.nit),raw_solver_result=jsonify(dict(solved)))
    save()
    if solved.success and solved.status==0:
     values=np.asarray(solved.x,dtype="<f8")
     info.update(reported_minimum_buffered_cost=float(solved.fun),
      maximum_float_lp_violation=max(0.,float(np.max(A@values-b))),proposed_u=values[:24].tolist(),
      proposed_v=values[24:48].tolist(),proposed_a=values[48:].tolist())
     save();candidate,delta,a=materialize(values,prior);candidate.flags.writeable=False
     fields[name+"_joint_candidate"]=candidate
     info.update(phase="candidate_stored",proposed_row0_delta=delta.tolist(),
      candidate_array_sha256=sha(candidate.tobytes()),candidate_field_bytes=int(candidate.nbytes),
      proposed_delta_exact=[str(F(u)-F(v))for u,v in zip(values[:24],values[24:48])])
     save_fields()
     check=original_certify(candidate,prior,h[ids],signs,required,rms,4.)
     info["original_guard_check"]=check;info["head_readout_rows_completed"]=354;save()
     info["stored_check"]=additional_stored_check(candidate,prior,rms,check)
     info["phase"]="actual_f32_guard_checked"
    else:
     info.update(phase="solver_terminal_without_field",status_scope="Floating buffered status only; no exact infeasibility proof for this new family.")
   except Exception as error:
    info.update(phase="probe_exception",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
   save()
  result.update(status="completed",all_two_lp_attempted=result["lp_call_attempts"]==2,
   accepted_stored_fields=[n for n,v in result["probes"].items()if v.get("stored_check",{}).get("accepted")],
   cumulative_our_scientific_lp_calls=4+result["lp_call_attempts"],
   upstream_unknown_request_calls_excluded_from_our_count=True,
   unseen_validation_claimed=False)
 except Exception as error:
  result.update(status="failed_before_or_between_probes",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
 finally:
  result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
  save_fields();save()
  write(output/"EXECUTION_RECEIPT.json",dict(execution_id=result["execution_id"],status=result["status"],
   lp_call_attempts=result["lp_call_attempts"],scientific_retries=0,
   elapsed_seconds=time.perf_counter()-start,peak_rss_bytes=result["peak_rss_bytes"],
   result_sha256=sha((output/"RESULT.json").read_bytes())))
 print(json.dumps(dict(status=result["status"],execution_id=result["execution_id"],lp_call_attempts=result["lp_call_attempts"],
  probes={n:dict(status=v.get("solver_status"),phase=v["phase"],accepted=v.get("stored_check",{}).get("accepted"),
   cost_upper=v.get("stored_check",{}).get("actual_cost_upper"),candidate_sha256=v.get("candidate_array_sha256"))
   for n,v in result["probes"].items()},elapsed_seconds=result["elapsed_seconds"],
  result_sha256=sha((output/"RESULT.json").read_bytes()))))
 return 0 if result["status"]=="completed"else 1
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--output-directory",required=True)
 raise SystemExit(main(p.parse_args().output_directory))
