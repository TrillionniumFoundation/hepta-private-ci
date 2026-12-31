"""Single exposed-control panel; no gradient/old scientific panel reruns."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import time
import traceback
import uuid
import numpy as np
import scipy
import mpmath as mp
from guard import admit_task, exact_interval, directed_float, loss_interval, real_array, scalar
from editor import solve_refractory_target

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WINDOW = ROOT/"tools/hcsn/free_boundary_renewal_network_20261230_r2/model.py"
WINDOW_SHA256 = "7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f"
if hashlib.sha256(WINDOW.read_bytes()).hexdigest() != WINDOW_SHA256:
    raise RuntimeError("Frozen window model differs")
spec = importlib.util.spec_from_file_location("frozen_window_task_edit_model",WINDOW)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

PHI = np.tile(np.array([.08,.02,.23,.6,.27,.01,61.68,.85,.8,.2]),(2,1))
INPUTS = (-.6,-.1,.35,.8)
TARGETS = np.array([[.35,.13],[.40,.15],[.46,.17],[.50,.20]])
POINT_INPUT, FINAL = .2, 1.2
POINT_TARGET = np.array([.43,.16])


class Budget(M.Budget):
    LIMITS = {"forward":40,"financial":100,"interval_terms":1000,
              "edit":40,"counterexample":0}


def clean(value):
    if isinstance(value,np.ndarray):
        return clean(value.tolist())
    if isinstance(value,np.generic):
        return clean(value.item())
    if isinstance(value,dict):
        return {str(key):clean(item) for key,item in value.items()}
    if isinstance(value,(list,tuple)):
        return [clean(item) for item in value]
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite":repr(value)}
    if isinstance(value,(Path,Fraction)):
        return str(value)
    return value


def digest(value):
    return hashlib.sha256(json.dumps(clean(value),sort_keys=True,
               separators=(",",":"),allow_nan=False).encode()).hexdigest()


def source_hashes(manifest):
    output={}
    for row in manifest["files"]:
        raw=(ROOT/row["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise RuntimeError("Frozen source differs: "+row["path"])
        output[row["path"]]=row["sha256"]
    return output


def mechanical_inputs():
    class ZeroOracle:
        calls=0
        def oracle_point(self,*args,**kwargs):
            self.calls+=1
            raise AssertionError("Invalid input reached an oracle")
    network=ZeroOracle()
    cases=[("complex",1+2j),("numpy_complex",np.complex128(1+2j)),
           ("bool",True),("numpy_bool",np.bool_(False)),("nan",math.nan),
           ("inf",math.inf),("shape",[.5])]
    rows=[]
    for name,target in cases:
        try:
            solve_refractory_target(network,PHI,{},target,HERE/"unused_invalid_output")
        except ValueError:
            rows.append({"case":name,"rejected":True})
        else:
            raise AssertionError("Invalid target was not rejected")
    for name,parameters in [("complex_parameters",PHI.astype(complex)+1j),
                             ("parameter_shape",np.zeros(20))]:
        try:
            solve_refractory_target(network,parameters,{},.5,HERE/"unused_invalid_output")
        except ValueError:
            rows.append({"case":name,"rejected":True})
        else:
            raise AssertionError("Invalid parameters were not rejected")
    if network.calls!=0:
        raise AssertionError("Mechanical checks made oracle calls")
    return {"cases":rows,"oracle_calls":network.calls}


def run(source_commit,output):
    start=time.perf_counter()
    output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    frozen=source_hashes(manifest)
    result={"schema":"hepta.hcsn.window-task-edit.qualification.v1",
        "execution_id":os.environ.get("HCSN_EXECUTION_ID",str(uuid.uuid4())),
        "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        "started_at_utc":datetime.now(timezone.utc).isoformat(),
        "source_commit":source_commit,"source_sha256":frozen,
        "manifest_sha256":hashlib.sha256((HERE/"SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "status":"running","accepted":False,"parameters":PHI.tolist(),
        "point_input":POINT_INPUT,"T":FINAL,"point_target":POINT_TARGET.tolist(),
        "control_inputs":INPUTS,"control_targets":TARGETS.tolist(),
        "target_rule":"baseline_M + clip(POINT_TARGET_M-baseline_M,-.002,.002)",
        "candidate_selection_attempts":0,"guard_calls":0,
        "scope":"One method iteration on already exposed controls; no held-out or semantic-learning claim."}
    network=None
    adopted=PHI.copy()
    forward_calls=oracle_calls=0
    forward_file=(output/"FORWARD_CALLS.jsonl").open("x")
    oracle_file=(output/"ORACLE_CALLS.jsonl").open("x")

    def record(handle,item):
        handle.write(json.dumps(clean(item),separators=(",",":"),allow_nan=False)+"\n")
        handle.flush()

    def save():
        result["elapsed_seconds"]=time.perf_counter()-start
        if network is not None:
            result["counts"]=dict(network.budget.counts)
            result["arithmetic_operations"]=dict(network.budget.operations)
        temporary=output/"RESULTS.json.tmp"
        temporary.write_text(json.dumps(clean(result),indent=2,allow_nan=False)+"\n")
        temporary.replace(output/"RESULTS.json")

    def forward(parameters,u,label):
        nonlocal forward_calls
        forward_calls+=1
        record(forward_file,{"call_id":forward_calls,"label":label,"parameters":parameters,
                            "input":u,"T":FINAL,"status":"started"})
        when=time.perf_counter()
        try:
            value=network.forward(parameters,u,final=FINAL)
        except Exception as error:
            record(forward_file,{"call_id":forward_calls,"status":"failed",
                   "error":type(error).__name__+": "+str(error),"seconds":time.perf_counter()-when})
            raise
        record(forward_file,{"call_id":forward_calls,"status":"completed",
               "result":value,"seconds":time.perf_counter()-when})
        return value

    save()
    try:
        result["active_stage"]="legacy_and_mechanical_checks"
        legacy=json.loads((HERE/"LEGACY_GUARD.json").read_text())
        legacy_pass=(legacy["accepted"] is False and legacy["new_oracle_calls"]==0
                     and legacy["all_four_increases_strictly_proved"] is True
                     and all(Fraction(row["loss_change_interval"][0])>0 for row in legacy["rows"]))
        if not legacy_pass:
            raise ArithmeticError("Frozen legacy task rejection missing")
        result["legacy_rejection"]={"result_sha256":hashlib.sha256(
            (HERE/"LEGACY_GUARD.json").read_bytes()).hexdigest(),
            "accepted":False,"all_four_increases_strictly_proved":True,"new_oracle_calls":0}
        result["mechanical_inputs"]=mechanical_inputs()
        network=M.WindowNetwork(Budget(seconds=90.))
        original_oracle=network.oracle_point

        def logged_oracle(values,kind="renewal"):
            nonlocal oracle_calls
            oracle_calls+=1
            record(oracle_file,{"call_id":oracle_calls,"kind":kind,
                               "parameters":values,"status":"started"})
            when=time.perf_counter()
            try:
                value=original_oracle(values,kind)
            except Exception as error:
                record(oracle_file,{"call_id":oracle_calls,"status":"failed",
                    "error":type(error).__name__+": "+str(error),"seconds":time.perf_counter()-when})
                raise
            record(oracle_file,{"call_id":oracle_calls,"status":"completed",
                               "result":value,"seconds":time.perf_counter()-when})
            return value
        network.oracle_point=logged_oracle
        result["active_stage"]="before_forwards"
        baseline=forward(PHI,POINT_INPUT,"baseline_before")
        before=[forward(PHI,u,"control_before_"+str(index)) for index,u in enumerate(INPUTS)]
        result["baseline_before"]=baseline
        result["controls_before"]=before
        baseline_digest=digest(baseline)
        target=scalar(baseline["prediction"][0]+np.clip(
            POINT_TARGET[0]-baseline["prediction"][0],-.002,.002),"declared target")
        result.update(explicit_target=target,target_fraction=str(Fraction.from_float(target)),
                      baseline_before_digest=baseline_digest)
        save()
        result["active_stage"]="one_explicit_target_solve"
        result["candidate_selection_attempts"]=1
        proposal=solve_refractory_target(network,PHI,baseline,target,output/"edit")
        result["proposal"]=proposal
        result["baseline_unmodified"]=digest(baseline)==baseline_digest
        if not result["baseline_unmodified"]:
            raise ArithmeticError("Baseline was modified by the editor")
        numerical_ok=proposal["status"]=="numerically_qualified"
        task_ok=False
        independent_numeric=False
        lower_baseline_preserved=False
        baseline_context_preserved=False
        adopted=PHI.copy()
        if numerical_ok:
            artifact=output/"edit"/"PROPOSED_PARAMETERS.npy"
            loaded=np.load(artifact,allow_pickle=False)
            if loaded.shape!=(2,10) or loaded.dtype!=np.dtype("float64"):
                raise ArithmeticError("Stored candidate shape or dtype differs")
            candidate=real_array(loaded,(2,10),"stored candidate")
            result["active_stage"]="stored_after_forwards"
            baseline_after=forward(candidate,POINT_INPUT,"baseline_after_stored")
            after=[forward(candidate,u,"control_after_"+str(index)) for index,u in enumerate(INPUTS)]
            result["baseline_after"]=baseline_after
            result["controls_after"]=after
            lower_baseline_preserved=baseline["outputs"][0].tobytes()==baseline_after["outputs"][0].tobytes()
            keep=[0,1,2,3,5]
            baseline_context_preserved=(baseline["contexts"][1]["parameters"][keep].tobytes()==
                                        baseline_after["contexts"][1]["parameters"][keep].tobytes())
            lo,hi=exact_interval(baseline_after["contexts"][1]["renewal"])
            goal=Fraction.from_float(target)
            residual=max(abs(lo-goal),abs(hi-goal))
            root_error=residual/Fraction.from_float(proposal["density_lower_bound"])
            independent_numeric=(residual<=Fraction("1e-10") and root_error<=Fraction("1e-8"))
            result["stored_numeric_recheck"]={"target_residual_fraction":str(residual),
                "root_error_fraction":str(root_error),
                "target_residual_upper":directed_float(residual,True),
                "root_error_upper":directed_float(root_error,True),"accepted":independent_numeric}
            result["guard_calls"]+=1
            guard=admit_task(before,after,TARGETS,PHI,candidate)
            result["task_guard"]=guard
            task_ok=guard["accepted"]
            point_before=loss_interval(baseline,POINT_TARGET)
            point_after=loss_interval(baseline_after,POINT_TARGET)
            result["point_loss"]={"before_fraction":str(point_before[2]),"after_fraction":str(point_after[2]),
                "before":float(point_before[2]),"after":float(point_after[2]),
                "change_interval":[str(point_after[0]-point_before[1]),str(point_after[1]-point_before[0])],
                "reported_only_not_substitute_for_control_guard":True}
            result["control_nominal_mean_losses"]={
                "before":float(sum(loss_interval(v,t)[2] for v,t in zip(before,TARGETS))/4),
                "after":float(sum(loss_interval(v,t)[2] for v,t in zip(after,TARGETS))/4)}
            if independent_numeric and task_ok and lower_baseline_preserved and baseline_context_preserved:
                adopted=candidate.copy()
        accepted=(numerical_ok and independent_numeric and task_ok and
                  lower_baseline_preserved and baseline_context_preserved and result["baseline_unmodified"])
        result.update(status="completed",candidate_admitted=accepted)
        result["checks"]={"legacy_candidate_rejected_without_new_oracle":legacy_pass,
            "invalid_inputs_rejected_without_oracle":result["mechanical_inputs"]["oracle_calls"]==0,
            "single_explicit_target_and_single_proposal":result["candidate_selection_attempts"]==1 and
                    proposal["candidate_files_written"]==1,
            "baseline_not_falsified":result["baseline_unmodified"],
            "stored_numeric_target_and_root_gate":independent_numeric,
            "baseline_lower_and_context_preserved":lower_baseline_preserved and baseline_context_preserved,
            "four_known_control_losses_admitted":task_ok,
            "complete_before_and_after_cost":forward_calls==10}
        result["accepted"]=accepted and all(result["checks"].values())
    except Exception as error:
        result.update(status="failed",accepted=False,error_type=type(error).__name__,
                      error=str(error),traceback=traceback.format_exc(),decision="retain_original")
        if network is not None:
            result["partial_forward"]=network.last_result
            result["partial_oracle"]=network.last_oracle_result
            result["partial_edit"]=getattr(network,"last_edit_result",None)
    finally:
        forward_file.close()
        oracle_file.close()
        result["recorded_calls"]={"forward_attempts":forward_calls,"oracle_attempts":oracle_calls,
                                  "old_gradient_panels":0,"old_single_neuron_panels":0}
        if network is not None:
            events=network.events
            (output/"MODEL_EVENTS.json").write_text(json.dumps(clean(events),indent=2,allow_nan=False)+"\n")
            queried=[event["result"] for event in events if event["operation"]=="refractory_point"
                     and event["status"]=="completed"]
            all_precision=all(q["status"]=="accepted" and
                max(q["absolute_error_upper"].values())<=1e-12 for q in queried)
            result["precision_audit"]={"completed_oracle_calls":len(queried),"all_passed":all_precision,
                "maximum_error_upper":max((max(q["absolute_error_upper"].values()) for q in queried),default=0.)}
            checks=result.setdefault("checks",{})
            checks["all_oracle_precision_gates"]=all_precision and len(queried)==oracle_calls
            checks["budget_and_wall_time"]=(time.perf_counter()-start<=90 and
                all(network.budget.counts[k]<=v for k,v in Budget.LIMITS.items()))
            checks["audit_counts_match"]=(network.budget.counts["forward"]==forward_calls and
                len([e for e in events if e["kind"]=="financial" and e["status"]=="completed"])==
                network.budget.counts["financial"])
        try:
            unchanged=source_hashes(manifest)==frozen
        except Exception as error:
            unchanged=False
            result["source_recheck_error"]=str(error)
        result.setdefault("checks",{})["frozen_source_bytes_preserved"]=unchanged
        result["accepted"]=result["accepted"] and all(result["checks"].values())
        selected=adopted if result["accepted"] else PHI
        try:
            adopted_path=output/"ADOPTED_PARAMETERS.npy"
            with adopted_path.open("xb") as handle:
                np.save(handle,selected,allow_pickle=False)
            reread=np.load(adopted_path,allow_pickle=False)
            stored_matches=(reread.shape==(2,10) and reread.dtype==np.dtype("float64")
                            and reread.tobytes()==selected.tobytes())
            if not stored_matches:
                raise ArithmeticError("Adopted artifact changed on storage")
            result["checks"]["adopted_artifact_matches_decision"]=True
            result.update(decision="adopt_candidate" if result["accepted"] else "retain_original",
                          adopted_parameters=reread.tolist(),
                          adopted_sha256=hashlib.sha256(adopted_path.read_bytes()).hexdigest())
        except Exception as error:
            result.update(accepted=False,status="failed",decision="storage_failed_no_adoption",
                          adoption_error=type(error).__name__+": "+str(error))
            result["checks"]["adopted_artifact_matches_decision"]=False
        result["environment"]={"python":platform.python_version(),"numpy":np.__version__,
            "scipy":scipy.__version__,"mpmath":mp.__version__,
            "openblas_threads":os.environ.get("OPENBLAS_NUM_THREADS"),
            "omp_threads":os.environ.get("OMP_NUM_THREADS")}
        result["budget"]={"limits":Budget.LIMITS,"science_seconds":90,"subprocess_seconds":120}
        artifacts=[]
        for path in sorted(output.rglob("*")):
            if path.is_file() and path.name not in ("RESULTS.json","RESULTS.json.tmp"):
                raw=path.read_bytes()
                artifacts.append({"path":path.relative_to(output).as_posix(),"bytes":len(raw),
                                  "sha256":hashlib.sha256(raw).hexdigest()})
        result["raw_artifacts"]=artifacts
        save()
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args()
    result=run(args.source_commit,args.output_directory)
    print(json.dumps({"status":result["status"],"accepted":result["accepted"],
        "decision":result.get("decision"),"checks":result.get("checks"),
        "counts":result.get("counts"),"elapsed_seconds":result["elapsed_seconds"]}))
    raise SystemExit(0 if result["accepted"] else 2)
