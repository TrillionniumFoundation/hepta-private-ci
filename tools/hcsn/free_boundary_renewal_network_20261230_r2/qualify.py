"""One frozen window-network qualification; no repeated single-neuron panel."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import time
import traceback
import uuid
import numpy as np
import mpmath as mp
import scipy
import model as M
from editor import edit_refractory, exact_interval

HERE = Path(__file__).resolve().parent
PHI = np.tile(np.array([.08,.02,.23,.6,.27,.01,61.68,.85,.8,.2],dtype=np.float64),(2,1))
SCALES = np.tile(np.array([.01,.01,.1,.1,.1,.01,10.,.2,.2,.1]),(2,1))
INPUTS = (-.6,-.1,.35,.8)
TARGETS = np.array([[.35,.13],[.40,.15],[.46,.17],[.50,.20]])
STEPS = (1e-4,3e-5)
POINT_INPUT, FINAL = .2, 1.2
POINT_TARGET = np.array([.43,.16])


def clean(value):
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, dict):
        return {str(key):clean(item) for key,item in value.items()}
    if isinstance(value,(tuple,list)):
        return [clean(item) for item in value]
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite":repr(value)}
    if isinstance(value,(Path,Fraction)):
        return str(value)
    return value


def vector_error(actual, expected):
    a, b = np.asarray(actual,dtype=float),np.asarray(expected,dtype=float)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        return {"passed":False,"shape_actual":a.shape,"shape_expected":b.shape}
    difference = a-b
    maximum = float(np.max(np.abs(difference),initial=0.))
    norm = float(np.linalg.norm(b))
    relative = float(np.linalg.norm(difference)/max(norm,1e-14))
    return {"maximum_absolute_error":maximum,"relative_l2_error":relative,
            "expected_l2_norm":norm,"absolute_gate":2e-6,"relative_gate":2e-5,
            "passed":maximum <= 2e-6 and (norm < 1e-10 or relative <= 2e-5)}


def loss(result, target=POINT_TARGET):
    residual=np.asarray(result["prediction"],dtype=float)-target
    return .5*float(residual@residual)


def source_hashes(root, manifest):
    observed={}
    for row in manifest["files"]:
        path=root/row["path"]
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise RuntimeError("Frozen dependency changed: "+row["path"])
        observed[row["path"]]=digest
    return observed


def lower_float(value):
    return 0. if value == 0 else math.nextafter(float(value),-math.inf)


def upper_float(value):
    return 0. if value == 0 else math.nextafter(float(value),math.inf)


def run(source_commit, output):
    started=time.perf_counter()
    output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    root=HERE.parents[2]
    hashes=source_hashes(root,manifest)
    result={"schema":"hepta.hcsn.frozen-window-network.qualification.v1",
        "execution_id":os.environ.get("HCSN_EXECUTION_ID",str(uuid.uuid4())),
        "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        "started_at_utc":datetime.now(timezone.utc).isoformat(),
        "source_commit":source_commit,"source_sha256":hashes,
        "manifest_sha256":hashlib.sha256((HERE/"SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "parameters":PHI.tolist(),"parameter_scales":SCALES.tolist(),
        "fixed_input":POINT_INPUT,"window_T":FINAL,"point_target":POINT_TARGET.tolist(),
        "objective":"0.5 * squared Euclidean output error",
        "status":"running","accepted":False,
        "scope":"Frozen-context feedforward expectations; no within-window changing drift or boundary, no semantic-learning claim."}
    network=None
    calls=0
    oracle_calls=0
    call_file=(output/"FORWARD_CALLS.jsonl").open("x")
    oracle_file=(output/"ORACLE_CALLS.jsonl").open("x")

    def save():
        result["elapsed_seconds"]=time.perf_counter()-started
        if network is not None:
            result["counts"]=dict(network.budget.counts)
            result["arithmetic_operations"]=dict(network.budget.operations)
        temporary=output/"RESULTS.json.tmp"
        temporary.write_text(json.dumps(clean(result),indent=2,allow_nan=False)+"\n")
        temporary.replace(output/"RESULTS.json")

    def record(handle,row):
        handle.write(json.dumps(clean(row),separators=(",",":"),allow_nan=False)+"\n")
        handle.flush()

    def forward(parameters,u,final,label,mode="full"):
        nonlocal calls
        calls+=1
        record(call_file,{"call_id":calls,"label":label,"parameters":parameters.copy(),
                 "input":u,"T":final,"derivative_mode":mode,"status":"started"})
        when=time.perf_counter()
        try:
            value=network.forward(parameters,u,final=final,derivative_mode=mode)
        except Exception as error:
            record(call_file,{"call_id":calls,"status":"failed","error":type(error).__name__+": "+str(error),
                              "seconds":time.perf_counter()-when})
            raise
        record(call_file,{"call_id":calls,"status":"completed","result":value,"seconds":time.perf_counter()-when})
        return value

    save()

    try:
        if not np.array_equal(M.baseline(),PHI) or not np.array_equal(M.SCALES,SCALES.ravel()):
            raise ValueError("Model defaults differ from the frozen protocol")
        network=M.WindowNetwork()
        original_point=network.oracle_point
        def audited_point(values,kind="renewal"):
            nonlocal oracle_calls
            oracle_calls+=1
            identity=oracle_calls
            record(oracle_file,{"oracle_id":identity,"status":"started","kind":kind,"parameters":values})
            when=time.perf_counter()
            try:
                value=original_point(values,kind)
            except Exception as error:
                record(oracle_file,{"oracle_id":identity,"status":"failed","kind":kind,
                    "error":type(error).__name__+": "+str(error),"seconds":time.perf_counter()-when})
                raise
            record(oracle_file,{"oracle_id":identity,"status":"completed","kind":kind,
                                "result":value,"seconds":time.perf_counter()-when})
            return value
        network.oracle_point=audited_point
        result["active_stage"]="baseline"
        base=forward(PHI,POINT_INPUT,FINAL,"base")
        prediction=np.asarray(base["prediction"],dtype=float)
        jacobian=np.asarray(base["jacobian"],dtype=float)
        if prediction.shape!=(2,) or jacobian.shape!=(2,22):
            raise ValueError("Declared 2-output/22-tangent contract was not returned")
        seed=prediction-POINT_TARGET
        gradient=jacobian.T@seed
        result["baseline"]={"forward":base,"loss":loss(base),"loss_gradient":gradient}
        save()
        parameter_rows=[]
        result["parameter_finite_differences"]=parameter_rows
        for step in STEPS:
            result["active_stage"]="parameter_fd_"+str(step)
            row={"normalized_step":step,"components":[]}
            parameter_rows.append(row)
            numerical=np.empty(20)
            for column in range(20):
                amount=step*SCALES.ravel()[column]
                plus=PHI.copy()
                minus=PHI.copy()
                plus.ravel()[column]+=amount
                minus.ravel()[column]-=amount
                right=forward(plus,POINT_INPUT,FINAL,"parameter_"+str(column)+"_plus_"+str(step))
                left=forward(minus,POINT_INPUT,FINAL,"parameter_"+str(column)+"_minus_"+str(step))
                right_loss,left_loss=loss(right),loss(left)
                numerical[column]=(right_loss-left_loss)/(2*amount)
                row["components"].append({"column":column,"physical_step":amount,
                    "loss_plus":right_loss,"loss_minus":left_loss,"finite_difference":numerical[column]})
                save()
            row["physical_error"]=vector_error(numerical,gradient[:20])
            row["scaled_error"]=vector_error(numerical*SCALES.ravel(),gradient[:20]*SCALES.ravel())
            row["finite_difference_gradient"]=numerical
            save()

        result["active_stage"]="input_time_fd"
        external_rows=[]
        for step in STEPS:
            row={"absolute_step":step,"components":[]}
            numerical=[]
            for label,column in (("u",20),("T",21)):
                u_plus,u_minus=POINT_INPUT,POINT_INPUT
                t_plus,t_minus=FINAL,FINAL
                if label=="u":
                    u_plus+=step
                    u_minus-=step
                else:
                    t_plus+=step
                    t_minus-=step
                right=forward(PHI, u_plus,t_plus,label+"_plus_"+str(step))
                left=forward(PHI,u_minus,t_minus,label+"_minus_"+str(step))
                value=(loss(right)-loss(left))/(2*step)
                numerical.append(value)
                row["components"].append({"coordinate":label,"column":column,
                    "loss_plus":loss(right),"loss_minus":loss(left),"finite_difference":value})
            row["error"]=vector_error(numerical,gradient[20:])
            external_rows.append(row)
            result["input_time_finite_differences"]=external_rows
            save()
        result["active_stage"]="independent_reverse"
        shadow=dict(base)
        shadow["jacobian"]=np.full_like(jacobian,np.nan)
        reversed_gradient=np.asarray(network.vjp(shadow,seed),dtype=float)
        result["independent_vjp"]={
            "cotangent":seed,"global_jacobian_replaced_with_nan":True,
            "reverse_gradient":reversed_gradient,"forward_pullback":gradient,
            "maximum_absolute_error":float(np.max(np.abs(reversed_gradient-gradient))),
            "passed":bool(np.allclose(reversed_gradient,gradient,rtol=1e-12,atol=1e-12))}
        result["active_stage"]="frozen_boundary_control"
        frozen=forward(PHI,POINT_INPUT,FINAL,"frozen_boundary_control","frozen_boundary")
        frozen_gradient=np.asarray(frozen["jacobian"]).T@(np.asarray(frozen["prediction"])-POINT_TARGET)
        frozen_error=vector_error(frozen_gradient[:20],gradient[:20])
        prediction_difference=float(np.max(np.abs(np.asarray(frozen["outputs"])-np.asarray(base["outputs"]))))
        result["frozen_boundary_control"]={
            "forward":frozen,"loss_gradient":frozen_gradient,
            "maximum_forward_difference":prediction_difference,"gradient_error":frozen_error,
            "scaled_gradient_error":vector_error(frozen_gradient[:20]*SCALES.ravel(),gradient[:20]*SCALES.ravel()),
            "passed":prediction_difference<=1e-12 and frozen_error["relative_l2_error"]>1e-3}
        save()

        result["active_stage"]="population_closure_counterexample"
        populations=[network.oracle_point((gap,".85","0",".8",".2","1.2"),"counterexample")
                     for gap in (".4",".6",".8")]
        left,center,right=[exact_interval(item) for item in populations]
        gap_lower=(left[0]+right[0])/2-center[1]
        gap_upper=(left[1]+right[1])/2-center[0]
        result["population_closure"]={
            "points":populations,"same_initial_mean_gap":".6","mixture_weights":[".5",".5"],
            "mean_difference_lower_fraction":str(gap_lower),"mean_difference_upper_fraction":str(gap_upper),
            "mean_difference_lower":lower_float(gap_lower),"mean_difference_upper":upper_float(gap_upper),
            "strict_positive_difference":gap_lower>0,
            "scope":"Same threshold and mean gap do not determine the future count of a general population."}
        save()

        result["active_stage"]="four_input_baseline"
        grid=[]
        for u,target in zip(INPUTS,TARGETS):
            answer=forward(PHI,u,FINAL,"grid_base_"+str(u))
            grid.append({"input":u,"target":target,"before":answer,"loss_before":loss(answer,target)})
        result["four_input_panel"]=grid
        save()

        result["active_stage"]="single_refractory_edit"
        edited=edit_refractory(network,PHI,base,output/"edit")
        result["edit"]=edited
        save()
        edit_verified=False
        lower_preserved=False
        coarse_consistent=False
        if edited["status"]=="accepted":
            artifact=output/"edit"/"REFRACTORY_PARAMETERS.npy"
            candidate=np.load(artifact,allow_pickle=False)
            other_preserved=(candidate.shape==(2,10) and candidate.dtype==np.dtype("float64")
                             and candidate.ravel()[:-1].tobytes()==PHI.ravel()[:-1].tobytes())
            if not other_preserved:
                raise ArithmeticError("Independent storage check found changed parameters")
            after=forward(candidate,POINT_INPUT,FINAL,"stored_edit_replay")
            lower_preserved=(np.asarray(after["outputs"][0],dtype=np.float64).tobytes()
                             == np.asarray(base["outputs"][0],dtype=np.float64).tobytes())
            lower,upper=exact_interval(after["contexts"][1]["renewal"])
            target=Fraction.from_float(edited["target"])
            residual=max(abs(lower-target),abs(upper-target))
            beta=Fraction.from_float(edited["density_lower_bound"])
            root_error=residual/beta
            edit_verified=(beta>0 and residual<=Fraction("1e-10")
                           and root_error<=Fraction("1e-8") and lower_preserved)
            result["stored_edit_replay"]={
                "forward":after,"other_parameters_bitwise_preserved":other_preserved,
                "lower_output_bitwise_preserved":lower_preserved,
                "target_residual_fraction":str(residual),"target_residual_upper":upper_float(residual),
                "root_error_fraction":str(root_error),"root_error_upper":upper_float(root_error),
                "artifact_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest(),
                "passed":edit_verified}
            coarse=edited["coarse_storage"]
            lo,hi=exact_interval(coarse["result"])
            coarse_residual=max(abs(lo-target),abs(hi-target))
            coarse_accept=(coarse_residual<=Fraction("1e-10") and
                           coarse_residual/beta<=Fraction("1e-8"))
            coarse_consistent=bool(coarse["accepted"])==coarse_accept and not coarse["adopted"]
            result["coarse_storage_independent_gate"]={
                "residual_fraction":str(coarse_residual),"root_error_fraction":str(coarse_residual/beta),
                "accepted":coarse_accept,"reported_decision_matches":coarse_consistent}
            result["active_stage"]="four_input_edit_drift"
            for row,target in zip(grid,TARGETS):
                answer=forward(candidate,row["input"],FINAL,"grid_edited_"+str(row["input"]))
                row["after"]=answer
                row["loss_after"]=loss(answer,target)
                row["prediction_drift"]=np.asarray(answer["prediction"])-np.asarray(row["before"]["prediction"])
                row["lower_output_bitwise_preserved"]=(
                    np.asarray(answer["outputs"][0],dtype=np.float64).tobytes()
                    == np.asarray(row["before"]["outputs"][0],dtype=np.float64).tobytes())
                save()
            result["four_input_mean_loss_before"]=float(np.mean([row["loss_before"] for row in grid]))
            result["four_input_mean_loss_after"]=float(np.mean([row["loss_after"] for row in grid]))
        else:
            result["stored_edit_replay"]={"passed":False,"not_run_reason":edited["status"]}
        checks={
            "two_scale_twenty_parameter_fd":all(row["physical_error"]["passed"] and row["scaled_error"]["passed"] for row in parameter_rows),
            "two_scale_input_and_time_fd":all(row["error"]["passed"] for row in external_rows),
            "independent_reverse_vjp":result["independent_vjp"]["passed"],
            "frozen_boundary_negative_control":result["frozen_boundary_control"]["passed"],
            "strict_population_closure_counterexample":result["population_closure"]["strict_positive_difference"],
            "unknown_target_edit_stored_replay":edit_verified,
            "lower_layer_exact_preservation":lower_preserved and all(row.get("lower_output_bitwise_preserved",False) for row in grid),
            "coarse_storage_decision_rechecked":coarse_consistent,
            "four_input_drift_recorded":all("prediction_drift" in row for row in grid),
            "frozen_source_bytes_preserved":source_hashes(root,manifest)==hashes}
        result.update(status="checks_computed",checks=checks)

    except Exception as error:
        result.update(status="failed",accepted=False,
            failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
        if network is not None:
            result["last_partial_forward"]=network.last_result
            result["last_oracle_result"]=network.last_oracle_result
            result["last_edit_result"]=getattr(network,"last_edit_result",None)
    finally:
        call_file.close()
        oracle_file.close()
        events=[] if network is None else network.events
        (output/"MODEL_EVENTS.json").write_text(json.dumps(clean(events),separators=(",",":"),allow_nan=False)+"\n")
        points=[event for event in events if event["operation"]=="refractory_point"]
        def gate(event):
            try:
                value=event["result"]
                return (event["status"]=="completed" and value["status"]=="accepted"
                    and set(value["outputs"])==set(M.RF.LABELS)
                    and set(value["absolute_error_upper"])==set(M.RF.LABELS)
                    and all(math.isfinite(value["outputs"][name]) and
                            math.isfinite(value["absolute_error_upper"][name]) and
                            0<=value["absolute_error_upper"][name]<=1e-12 for name in M.RF.LABELS))
            except (KeyError,TypeError,ValueError):
                return False
        result["renewal_precision_audit"]={
            "attempts":len(points),"all_passed":bool(points) and all(gate(event) for event in points),
            "maximum_error_upper":max((max(event["result"]["absolute_error_upper"].values())
                for event in points if event.get("status")=="completed"),default=None)}
        result["recorded_calls"]={"forward_attempts":calls,"oracle_point_attempts":oracle_calls,
                                  "vjp_calls":int("independent_vjp" in result),
                                  "old_single_neuron_panels":0}
        result["environment"]={"python":platform.python_version(),"numpy":np.__version__,
            "scipy":scipy.__version__,"mpmath":mp.__version__,
            "openblas_threads":os.environ.get("OPENBLAS_NUM_THREADS"),
            "omp_threads":os.environ.get("OMP_NUM_THREADS")}
        result["budget"]={"limits":M.Budget.LIMITS,"science_seconds":180,"external_seconds":240}
        result["raw_artifacts"]=[]
        for relative in ("FORWARD_CALLS.jsonl","ORACLE_CALLS.jsonl","MODEL_EVENTS.json","edit/REFRACTORY_PARAMETERS.npy"):
            path=output/relative
            if path.exists():
                data=path.read_bytes()
                result["raw_artifacts"].append({"path":relative,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})

        checks=result.setdefault("checks",{})
        checks["execution_completed"]=result["status"]=="checks_computed"
        checks["every_renewal_passed_precision_gate"]=result["renewal_precision_audit"]["all_passed"]
        checks["all_call_budgets_and_wall_time"]=(
            network is not None and all(network.budget.counts[name]<=limit for name,limit in M.Budget.LIMITS.items())
            and time.perf_counter()-started<=180)
        checks["audit_counts_match"]=(
            network is not None and calls==network.budget.counts["forward"]
            and oracle_calls==len(points))
        if result["status"]=="checks_computed":
            result["status"]="completed"
        result["accepted"]=result["status"]=="completed" and all(checks.values())
        result["active_stage"]=None
        save()
    print(json.dumps({"status":result["status"],"accepted":result["accepted"],
                      "checks":result["checks"],"counts":result.get("counts"),
                      "elapsed_seconds":result["elapsed_seconds"]}),flush=True)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args()
    result=run(args.source_commit,args.output_directory)
    raise SystemExit(0 if result["accepted"] else 2)
