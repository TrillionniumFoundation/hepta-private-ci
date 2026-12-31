"""One frozen positive residual LP per representation; saved TRAIN only."""
from datetime import datetime, timezone
from fractions import Fraction
import argparse, gzip, hashlib, io, json, math, os
from pathlib import Path
import platform, resource, sys, time, traceback, uuid, zipfile
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
AFFINITY_BEFORE = sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0, {AFFINITY_BEFORE[0]})
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
import numpy as np
import scipy
from scipy.optimize import linprog
ROOT = Path(__file__).resolve().parent
PINS = {
 "TASK_EDIT_RESULTS.zip":"7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9",
 "REACHABILITY_V1.zip":"e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680",
 "POSTERIOR_REACHABILITY_V1.zip":"19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"}
OPTIONS = dict(presolve=True,maxiter=10000,time_limit=10.,
 primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
 simplex_dual_edge_weight_strategy="steepest-devex")
F = lambda x: Fraction.from_float(float(x))
U = Fraction(1,1 << 53)
GAMMA = 99*U/(1-99*U)
UNDERFLOW = Fraction(196,1 << 1074)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(condition, message):
    if not condition: raise ValueError(message)
def write(path, value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    temp=path.with_name(path.name+".pending")
    with temp.open("wb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    temp.replace(path)
    return sha(raw)
def jsonify(value):
    if isinstance(value,dict):return {str(k):jsonify(v) for k,v in value.items()}
    if isinstance(value,np.ndarray):return jsonify(value.tolist())
    if isinstance(value,(tuple,list)):return [jsonify(v) for v in value]
    if isinstance(value,np.generic):return jsonify(value.item())
    if isinstance(value,float) and not math.isfinite(value):return {"nonfinite":repr(value)}
    return value
def outward(value,up):
    number=float(value)
    if (up and F(number)<value) or (not up and F(number)>value):
        number=math.nextafter(number,math.inf if up else -math.inf)
    return number
def materialize(a,prior):
    need(a.shape==(12,) and np.isfinite(a).all() and np.all(a>=0),"Negative/invalid proposal; no clipping permitted")
    field=prior.copy();half=np.asarray(.5*a,dtype="<f4")
    need(np.isfinite(half).all(),"Nonfinite F32 proposal")
    field[1,24::2]=half;field[1,25::2]=-half
    field[0,24::2]=-half;field[0,25::2]=half
    return field
def certify(field,prior,h,signs,required,rms,proposal):
    need(field.dtype==np.dtype("<f4") and field.shape==(2,48),"Stored F32 shape")
    need(field[:,:24].tobytes()==prior[:,:24].tobytes(),"Old 24 weights changed")
    need(np.array_equal(field[0],-field[1]),"Output antisymmetry lost")
    weights=[[F(x) for x in row]for row in field]
    old=[[F(x) for x in row]for row in prior]
    a=[weights[1][24+2*j]-weights[0][24+2*j]for j in range(12)]
    need(all(v>=0 for v in a),"Stored negative residual")
    need(all(weights[1][25+2*j]-weights[0][25+2*j]==-a[j]for j in range(12)),"q-pair antisymmetry lost")
    metric=sum(F(rms[j])*abs(weights[1][j]-weights[0][j]-old[1][j]+old[0][j])for j in range(48))
    need(metric==sum((F(rms[24+2*j])+F(rms[25+2*j]))*a[j]for j in range(12)),"Raw q-column metric")
    actual=h@field.astype(np.float64).T;actual=actual[:,1]-actual[:,0]
    checked=[]
    for i,row in enumerate(h):
        values=list(map(F,row))
        score=sum(values[j]*(weights[1][j]-weights[0][j])for j in range(48))
        magnitude=sum(abs(values[j]*weights[k][j])for j in range(48)for k in (0,1))
        error=GAMMA*magnitude+UNDERFLOW
        lower=int(signs[i])*score-error;mu=F(required[i])
        enclosed=abs(F(actual[i])-score)<=error
        checked.append(dict(constraint_index=i,exact_score=str(score),signed_lower_exact=str(lower),
          required_exact=str(mu),excess_exact=str(lower-mu),excess_lower=outward(lower-mu,False),
          rounding_bound_exact=str(error),actual_binary64_score=float(actual[i]),
          observed_inside_bound=enclosed,original_margin_pass=bool(lower>=mu and enclosed),
          buffered_margin_pass=bool(lower>=F(float(1.1*required[i])) and enclosed)))
    passed=all(row["original_margin_pass"]for row in checked)
    return dict(accepted=passed and metric<=4,original_margin_pass=passed,budget_pass=metric<=4,
      metric_exact=str(metric),metric_upper=outward(metric,True),old24_bytes_unchanged=True,
      output_rows_antisymmetric=True,q_pairs_antisymmetric=True,effective_a_nonnegative=True,
      effective_a_exact=list(map(str,a)),coefficient_rounding_error_exact=[str(x-F(y))for x,y in zip(a,proposal)],
      minimum_original_excess_lower=min(row["excess_lower"]for row in checked),
      failed_margin_rows=[row["constraint_index"]for row in checked if not row["original_margin_pass"]],
      buffered_margin_failures=sum(not row["buffered_margin_pass"]for row in checked),
      original_raw_q_columns_used=True,ideal_posterior_claimed=False,rows=checked)

def main(output):
    started=time.perf_counter();output=Path(output);output.mkdir(parents=True,exist_ok=False)
    result=dict(schema="hepta.hcsn.positive-posterior-residual.bd719729.v1",
      execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
      provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
      status="preparing",scientific_order=["hcsn","ewma"],lp_call_attempts=0,
      new_seeds=0,filter_calls=0,core_forward_calls=0,backward_passes=0,gradient_steps=0,
      new_validation_rows_decoded=0,old_train_is_exposed_development=True,
      old_validation_informed_design=True,production_adoptions=0,probes={})
    fields={}
    def save():
        result["elapsed_seconds"]=time.perf_counter()-started
        write(output/"RESULT.json",result)
    def save_fields():
        stream=io.BytesIO();np.savez(stream,**fields);raw=stream.getvalue()
        temp=output/"FIELDS.npz.pending"
        with temp.open("wb")as handle:
            handle.write(raw);handle.flush();os.fsync(handle.fileno())
        temp.replace(output/"FIELDS.npz")
        result["fields_archive_sha256"]=sha(raw)
        result["field_array_sha256"]={k:sha(v.tobytes())for k,v in fields.items()}
        save()
    save()
    try:
        freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
        for name,expected in freeze["source_sha256"].items():
            need(sha((ROOT/name).read_bytes())==expected,"Source pin "+name)
        result["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
        result["protocol_sha256"]=sha((ROOT/"PROTOCOL.json").read_bytes())
        environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
          executable_sha256=sha(Path(sys.executable).resolve().read_bytes()),
          machine=platform.machine(),platform=platform.platform(),affinity_before=AFFINITY_BEFORE,
          affinity_actual=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
          recorded_before_any_lp=True)
        result["environment_sha256"]=write(output/"ENVIRONMENT.json",environment)
        archives={}
        for name,expected in PINS.items():
            raw=(ROOT/"inputs"/name).read_bytes();need(sha(raw)==expected,"Archive "+name)
            archives[name]=zipfile.ZipFile(io.BytesIO(raw))
        train=archives["TASK_EDIT_RESULTS.zip"];oldzip=archives["REACHABILITY_V1.zip"]
        fitzip=archives["POSTERIOR_REACHABILITY_V1.zip"]
        members={
          "training":train.read("results/TRAIN_EPISODES.jsonl.gz"),
          "constraints":oldzip.read("results/RESULTS.json"),
          "fit":fitzip.read("results/science/RESULTS.json"),
          "posterior":fitzip.read("results/science/POSTERIOR.npz")}
        expected_members={
          "training":"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea",
          "constraints":"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4",
          "fit":"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718",
          "posterior":"de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e"}
        for key,expected in expected_members.items():need(sha(members[key])==expected,"Member "+key)
        rows=[json.loads(line)for line in gzip.decompress(members["training"]).splitlines()]
        need(len(rows)==384 and all(row["split"]=="train"for row in rows),"Original TRAIN only")
        old=json.loads(members["constraints"]);fit=json.loads(members["fit"])
        with np.load(io.BytesIO(members["posterior"]),allow_pickle=False)as data:q=np.array(data["joint"],copy=True)
        need(q.shape==(384,24)and q.dtype==np.dtype("<f8")and np.isfinite(q).all()and np.all(q>0),"Stored posterior")
        prior_files=[np.load(io.BytesIO(archive.read(member)),allow_pickle=False)for archive,member in (
          (train,"results/FIELDS.npz"),(oldzip,"results/FIELDS.npz"),(fitzip,"results/science/FIELDS.npz"))]
        q_exact=[[F(value)for value in row]for row in q]
        q_rms=np.asarray(fit["probes"]["hcsn"]["rms"][24:],dtype="<f8")
        need(np.array_equal(q_rms,np.asarray(fit["probes"]["ewma"]["rms"][24:])),"Shared frozen q RMS")
        result.update(input_archive_sha256=PINS,input_member_sha256=expected_members,
          q_rms_exact=list(map(lambda x:str(F(x)),q_rms)),q_array_sha256=sha(q.tobytes()))
        save()
        for name in ("hcsn","ewma"):
            plan=old["probes"][name];saved=fit["probes"][name]
            prior24=np.array(prior_files[0][name+"_prior"],copy=True)
            need(prior24.shape==(2,24)and prior24.dtype==np.dtype("<f4"),"Original F32 prior")
            need(prior24.tobytes()==prior_files[1][name+"_prior"].tobytes()==prior_files[2][name+"_prior"][:,:24].tobytes(),"Prior bytes")
            ids=np.asarray(plan["constraint_row_indices"],dtype=np.int64)
            signs=np.asarray(plan["constraint_signs"],dtype=np.int64)
            required=np.asarray(plan["required_margins"],dtype="<f8")
            need(len(ids)==354 and len(set(ids.tolist()))==354,"354 distinct original constraints")
            for left,right in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
                need(plan[left]==saved[right],"Archived constraints "+left)
            need([rows[int(i)]["row_id"]for i in ids]==plan["constraint_row_ids"],"Named row alignment")
            need(all(i in plan["constraint_row_ids"]for i in (24220104,24220105)),"Wrong parent signs retained")
            need(plan["selected_seeds"]==[12010000,12010004,12010007,12010010],"Original target seeds")
            rms=np.r_[np.asarray(plan["rms"],dtype="<f8"),q_rms]
            need(np.array_equal(rms,np.asarray(saved["rms"])),"Archived RMS preserved")
            need(rms.shape==(48,) and np.isfinite(rms).all() and np.all(rms>0),"Positive finite archived scales")
            need(np.isin(signs,(-1,1)).all() and np.isfinite(required).all() and np.all(required>=0),"Original signs and margins")
            need(np.array_equal(prior24[0],-prior24[1]) and np.isfinite(prior24).all(),"Centered finite prior")
            h24=np.asarray([row["features"][name]for row in rows],dtype="<f8")
            h=np.column_stack((h24,q));prior=np.zeros((2,48),dtype="<f4");prior[:,:24]=prior24
            need(h24.shape==(384,24) and np.isfinite(h).all() and np.max(abs(h))<=1+2e-12,"Original bounded raw features")
            fields[name+"_prior"]=prior
            old_w=[F(prior24[1,j])-F(prior24[0,j])for j in range(24)]
            c_exact=[F(q_rms[2*j])+F(q_rms[2*j+1])for j in range(12)]
            matrix=[];rhs=[];parent_scores=[]
            for index,sign,mu in zip(ids,signs,required):
                i=int(index);sg=int(sign)
                parent=sum(F(h24[i,j])*old_w[j]for j in range(24))
                matrix.append([sg*(q_exact[i][2*j]-q_exact[i][2*j+1])for j in range(12)])
                parent_scores.append(parent);rhs.append(F(float(1.1*mu))-sg*parent)
            exact_input=dict(representation=name,constraint_row_ids=plan["constraint_row_ids"],
              constraint_row_indices=ids.tolist(),signs=signs.tolist(),roles=plan["constraint_roles"],
              required_margins=[str(F(x))for x in required],fixed_parent_scores=list(map(str,parent_scores)),
              M_exact=[[str(x)for x in row]for row in matrix],buffered_rhs_exact=list(map(str,rhs)),
              c_exact=list(map(str,c_exact)),internal_norm_cap=None,admission_budget=4)
            input_sha=write(output/(name+"_LP_INPUT.json"),exact_input)
            A=-np.asarray([[float(x)for x in row]for row in matrix],dtype="<f8")
            b=-np.asarray([float(x)for x in rhs],dtype="<f8");c=np.asarray([float(x)for x in c_exact],dtype="<f8")
            np.savez(output/(name+"_LP_ARRAYS.npz"),c=c,A_ub=A,b_ub=b,required=required,rms=rms)
            info=dict(phase="prepared",variables=12,constraints=354,nonnegative_variables=True,
              objective="sum_j (S_q_plus+S_q_minus)*a_j",old24_weights_fixed=True,
              wrong_old_sign_row_ids=[24220104,24220105],lp_input_sha256=input_sha,
              margin_buffer=1.1,acceptance_margin="original mu",internal_norm_cap=None,admission_budget=4,
              solver_method="highs-ds",solver_options=OPTIONS,exact_infeasibility_witness=None,
              mathematical_infeasibility_claimed=False)
            result["probes"][name]=info;save_fields()
            result["lp_call_attempts"]+=1;info.update(phase="solver_running",lp_call_attempts=1);save()
            solver_start=time.perf_counter()
            try:
                solved=linprog(c,A_ub=A,b_ub=b,bounds=[(0.,None)]*12,method="highs-ds",options=OPTIONS)
                info.update(solver_seconds=time.perf_counter()-solver_start,solver_status=int(solved.status),
                  solver_success=bool(solved.success),solver_message=str(solved.message),
                  simplex_iterations=int(solved.nit),raw_solver_result=jsonify(dict(solved)),phase="solver_returned")
                save()
                if solved.success and solved.status==0:
                    a=np.asarray(solved.x,dtype="<f8")
                    info.update(proposed_a=a.tolist(),reported_buffered_objective=float(solved.fun),
                      maximum_float_lp_violation=max(0.,float(np.max(A@a-b))))
                    save();candidate=materialize(a,prior);fields[name+"_positive_residual"]=candidate
                    info.update(candidate_array_sha256=sha(candidate.tobytes()),phase="candidate_stored");save_fields()
                    info["stored_check"]=certify(candidate,prior,h[ids],signs,required,rms,a)
                    info["phase"]="certified"
                else:
                    info.update(phase="solver_terminal_without_field",
                      status_scope="Floating buffered-LP status only; no exact infeasibility theorem.")
            except Exception as exc:
                info.update(phase="probe_exception",error_type=type(exc).__name__,error=str(exc),
                  traceback=traceback.format_exc(),solver_seconds=time.perf_counter()-solver_start)
            save()
        result.update(status="completed",all_two_lp_attempted=result["lp_call_attempts"]==2,
          accepted_stored_fields=[name for name,info in result["probes"].items()if info.get("stored_check",{}).get("accepted")],
          unseen_validation_claimed=False)
    except Exception as exc:
        result.update(status="failed_before_or_between_probes",error_type=type(exc).__name__,
          error=str(exc),traceback=traceback.format_exc())
    finally:
        result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        save_fields();save()
        write(output/"EXECUTION_RECEIPT.json",dict(execution_id=result["execution_id"],status=result["status"],
          lp_call_attempts=result["lp_call_attempts"],scientific_retries=0,
          elapsed_seconds=time.perf_counter()-started,peak_rss_bytes=result["peak_rss_bytes"],
          environment_sha256=result.get("environment_sha256"),result_sha256=sha((output/"RESULT.json").read_bytes())))
    print(json.dumps(dict(status=result["status"],execution_id=result["execution_id"],lp_call_attempts=result["lp_call_attempts"],
      probes={k:dict(status=v.get("solver_status"),success=v.get("solver_success"),phase=v["phase"],
      accepted=v.get("stored_check",{}).get("accepted"))for k,v in result["probes"].items()},
      elapsed_seconds=result["elapsed_seconds"],result_sha256=sha((output/"RESULT.json").read_bytes()))))
    return 0 if result["status"]=="completed"else 1
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output-directory",required=True)
    raise SystemExit(main(parser.parse_args().output_directory))
