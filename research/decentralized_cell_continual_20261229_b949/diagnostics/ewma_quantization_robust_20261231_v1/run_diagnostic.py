"""One frozen EWMA common-slack LP with actual F32 acceptance evidence."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import warnings
import numpy as np
import scipy
from scipy.optimize import linprog
import exact_check as exact
import input_contract as source
import robust_math as robust

OPTIONS=dict(presolve=True,maxiter=10000,time_limit=10.,
    primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
    simplex_dual_edge_weight_strategy="steepest-devex",threads=1)
EXPECTED_WARNING="Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim."

def sha(raw): return hashlib.sha256(raw).hexdigest()
def write(path,obj):
    raw=(json.dumps(obj,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as handle: handle.write(raw)
    return dict(bytes=len(raw),sha256=sha(raw))
def original(value):
    if isinstance(value,np.ndarray):
        return dict(dtype=value.dtype.str,shape=list(value.shape),values=original(value.tolist()))
    if isinstance(value,np.generic): return original(value.item())
    if isinstance(value,dict): return {str(k):original(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [original(v) for v in value]
    if isinstance(value,float): return {"float_hex":value.hex()}
    if value is None or isinstance(value,(str,int,bool)): return value
    raise TypeError("Unrecorded solver result type: "+type(value).__name__)

def metrics(p,prediction):
    old=p["old_predictions"]; y=p["labels"].tolist();out={}
    for kind,mask in (("static",[k=="static" for k in p["kinds"]]),("dynamic",[k!="static" for k in p["kinds"]])):
        ii=[i for i,v in enumerate(mask) if v]
        out[kind]=dict(rows=len(ii),correct_before=sum(old[i]==y[i] for i in ii),
            correct_after=sum(prediction[i]==y[i] for i in ii),
            repairs=sum(old[i]!=y[i] and prediction[i]==y[i] for i in ii),
            losses=sum(old[i]==y[i] and prediction[i]!=y[i] for i in ii),
            prediction_changes=sum(old[i]!=prediction[i] for i in ii))
    out["target_rows_correct"]=sum(prediction[i]==y[i] for i,r in zip(p["indices"],p["roles"]) if r=="static_selected_repair")
    return out

def one(problem,out,events,counters):
    p=problem;rep=p["representation"];n=len(p["indices"]);start=time.monotonic()
    info=dict(representation=rep,lp_started=False,lp_returned=False,
        exact_budget_infeasibility_proved=False,stored_f32_witness_accepted=False,
        status="not_started",errors=[])
    model=robust.build(p)
    with (out/(rep+"_INPUTS.npz")).open("xb") as handle:
        np.savez(handle,H=p["h"],prior=p["prior"],RMS=p["scale"],labels=p["labels"],
            selected_indices=np.asarray(p["indices"],dtype="<i8"),
            signs=np.asarray(p["signs"],dtype="i1"),
            row_ids=np.asarray(p["row_ids"],dtype="<i8"),
            A_ub=model["a"],b_ub=model["b"],objective=model["objective"],
            original_delta_A_ub=p["a"],original_delta_b_ub=p["b"])
    write(out/(rep+"_ROBUST_MODEL.json"),
        dict(constants=model["constants"],domain=model["domain"],
             variables=model["variables"],row_groups=model["row_groups"],
             bounds=model["bounds"],objective="minimize -sigma",
             source_of_actual_gate="unchanged original 332 rows, margin 1/10000 and stored RMS L1<=4"))
    write(out/(rep+"_CONTRACT.json"),dict(target_seeds=list(source.TARGET_SEEDS),
        margin=str(exact.MARGIN),budget=str(exact.BUDGET),
        exact_variables="raw score w[24], d>=|w-w0|[24], z>=|w|[24], sigma>=0",
        solver_proposal="Round the exact robust coefficients once to binary64; solver status does not certify feasibility",
        robust_margin="s_i H_i w-kappa sum_j |H_ij| z_j-sigma >= mu+(1+gamma51)*eta32*sum_j|H_ij|+tau",
        robust_budget="sum_j S_j d_j+u32*sum_j S_j z_j+eta32*sum_j S_j <= 4",
        roles=p["roles"],row_ids=p["row_ids"],signs=p["signs"],
        constraints=n,variables=73,lp_inequalities=429,
        constraints_source_sha256=sha((out/(rep+"_INPUTS.npz")).read_bytes())))
    try:
        counters["lp_started"]+=1;info["lp_started"]=True
        events("solver_started",representation=rep,ordinal=counters["lp_started"])
        before=time.monotonic()
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter("always")
            answer=linprog(model["objective"],A_ub=model["a"],b_ub=model["b"],
                bounds=model["bounds"],method="highs-ds",options=dict(OPTIONS))
        info["solver_seconds"]=time.monotonic()-before
        counters["lp_returned"]+=1;info["lp_returned"]=True
        info["warnings"]=[dict(category=type(w.message).__name__,message=str(w.message)) for w in messages]
        info["expected_thread_forwarding_warning_only"]=info["warnings"]==[dict(category="OptimizeWarning",message=EXPECTED_WARNING)]
        write(out/(rep+"_SOLVER_ORIGINAL.json"),original(dict(answer)))
        info.update(solver_status=int(answer.status),solver_success=bool(answer.success),
            solver_message=str(answer.message),simplex_iterations=int(answer.nit))
        events("solver_returned",representation=rep,status=int(answer.status),success=bool(answer.success))
        info["dual_certificate"]=dict(status="unavailable",proved_budget_infeasible=False)
        marginal=getattr(answer.ineqlin,"marginals",None)
        if marginal is not None and np.shape(marginal)==(429,) and np.isfinite(marginal).all():
            try:
                # Any nonnegative proposal is valid for the OLD exact C,t check;
                # a numerical refusal of this sufficient robust LP is not proof.
                proof=exact.dual_certificate(p["c_exact"],p["t_exact"],(-np.asarray(marginal[:n])).tolist())
                write(out/(rep+"_EXACT_ORIGINAL_DUAL.json"),proof)
                info["dual_certificate"]={k:v for k,v in proof.items() if k not in ("weights","column_sums")}
                info["exact_budget_infeasibility_proved"]=proof["proved_budget_infeasible"]
            except (ValueError,OverflowError) as error:
                info["dual_certificate"]=dict(status="exact_check_rejected",error=str(error),proved_budget_infeasible=False)
        decision=getattr(answer,"x",None)
        if decision is not None and np.shape(decision)==(73,) and np.isfinite(decision).all():
            decision=np.asarray(decision,dtype="<f8")
            with (out/(rep+"_DECISION.npy")).open("xb") as handle:
                np.save(handle,decision,allow_pickle=False)
            info["proposed_sigma"]=float(decision[72])
            info["floating_objective"]=float(model["objective"]@decision)
            info["floating_maximum_inequality_violation"]=max(0.,float(np.max(model["a"]@decision-model["b"])))
            exact_proposal=robust.inspect_exact_proposal(model,decision)
            write(out/(rep+"_EXACT_ROBUST_PROPOSAL.json"),exact_proposal)
            info["exact_robust_proposal"]={k:v for k,v in exact_proposal.items() if k!="residuals"}
            raw=decision[:24]
            if any(abs(exact.q(v))>bound for v,bound in zip(raw.tolist(),model["box"])):
                info["errors"].append("raw_weight_outside_prechecked_overflow_domain")
            else:
                field,quantization=robust.centered_field(raw)
                with (out/(rep+"_CANDIDATE.npy")).open("xb") as handle:
                    np.save(handle,field,allow_pickle=False)
                write(out/(rep+"_QUANTIZATION_CHECK.json"),quantization)
                info["candidate_file_sha256"]=sha((out/(rep+"_CANDIDATE.npy")).read_bytes())
                info["quantization_bounds_pass"]=quantization["all_quantization_bounds_pass"]
                values=p["h"]@field.astype(np.float64).T
                scores=values[:,1]-values[:,0]
                if np.isfinite(scores).all():
                    with (out/(rep+"_ACTUAL_SCORES.npy")).open("xb") as handle:
                        np.save(handle,scores.astype("<f8"),allow_pickle=False)
                    check=exact.candidate_certificate(field.tolist(),p["prior"].tolist(),
                        p["h"][p["indices"]].tolist(),p["scale"].tolist(),p["signs"],p["row_ids"],
                        scores[p["indices"]].tolist())
                    write(out/(rep+"_STORED_F32_CHECK.json"),check)
                    info["stored_f32_witness_accepted"]=bool(check["accepted"] and quantization["all_quantization_bounds_pass"])
                    info["stored_check"]={k:v for k,v in check.items() if k!="rows"}
                    info["training_classification"]=metrics(p,np.where(scores>0,1,-1).tolist())
                    if info["stored_f32_witness_accepted"] and info["exact_budget_infeasibility_proved"]:
                        raise ValueError("Original exact witness and contradiction cannot both hold")
                else:
                    info["errors"].append("nonfinite_actual_readout")
        info["status"]="completed_fixed_diagnostic"
    except BaseException as error:
        info.update(status="failed_preserved",error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    info["candidate_total_seconds"]=time.monotonic()-start
    write(out/(rep+"_RESULT.json"),info)
    print(json.dumps({k:info[k] for k in ("representation","status","lp_started","lp_returned","exact_budget_infeasibility_proved","stored_f32_witness_accepted")}),flush=True)
    return info

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--r2-archive",type=Path,required=True)
    parser.add_argument("--r3-archive",type=Path,required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args();out=args.output_directory;out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();counters={"lp_started":0,"lp_returned":0,"new_core_calls":0}
    def event(kind,**values):
        with (out/"EVENTS.jsonl").open("a") as f:
            f.write(json.dumps(dict(event=kind,utc=datetime.now(timezone.utc).isoformat(),**values))+"\n")
    result=dict(schema="hepta.fixed-ewma-robust-slack.v1",status="running",counts=counters,
        runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        options=OPTIONS,targets=list(source.TARGET_SEEDS),task_generalization_claim=False)
    try:
        if result["runtime"]!=dict(python="3.12.16",numpy="2.3.5",scipy="1.17.0"):
            raise ValueError("New fixed diagnostic runtime changed")
        if hasattr(os,"sched_setaffinity"):
            old=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{old[0]})
            result["affinity"]=sorted(os.sched_getaffinity(0))
        def deny(event,_args):
            if event in ("subprocess.Popen","os.fork","os.forkpty","os.posix_spawn","socket.connect","socket.getaddrinfo"):
                raise RuntimeError("No child, network or external model allowed")
        sys.addaudithook(deny)
        result["exact_controls"]=exact.check_controls()
        result["quantization_controls"]=robust.preflight_controls()
        problems=source.load(args.r2_archive,args.r3_archive)
        if len(problems)!=1 or problems[0]["representation"]!="ewma":
            raise ValueError("Exactly one fixed EWMA problem; HCSN is excluded")
        event("all_input_contracts_verified",representations=[p["representation"] for p in problems])
        result["diagnostics"]=[one(p,out,event,counters) for p in problems]
        result["status"]="completed" if counters["lp_started"]==counters["lp_returned"]==1 and all(x["status"]=="completed_fixed_diagnostic" for x in result["diagnostics"]) else "failed_or_incomplete"
    except BaseException as error:
        result.update(status="failed_preserved",error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    result["child_seconds_before_result_write"]=time.monotonic()-started
    write(out/"RESULT.json",result)
    return 0 if result["status"]=="completed" else 1
if __name__=="__main__": raise SystemExit(main())
