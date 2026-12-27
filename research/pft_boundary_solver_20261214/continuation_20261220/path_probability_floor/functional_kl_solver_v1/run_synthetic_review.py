"""One frozen synthetic suite; every completed check is written before the next."""
import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

from joint_solver import (SolverOptions,full_evaluate,grouped_evaluate,joint_hessian_vector,
                          joint_jacobi_diagonal,prepare_problem,solve_functional_kl_floor)


def arrays(fixture):
    result = {name:np.array(fixture[name],dtype=np.float64) for name in
              ("hidden","logits","calibration_features","calibration_logits","protection")}
    result.update(targets=np.array(fixture["targets"],dtype=np.int64),
                  writable=np.array(fixture["writable"],dtype=np.int64))
    lower = np.array(fixture["cholesky"],dtype=np.float64)
    result["metric"] = lower@lower.T
    return result


def prepare(arguments, kappa, rho):
    return prepare_problem(arguments["hidden"],arguments["logits"],arguments["targets"],
        arguments["writable"],arguments["calibration_features"],arguments["calibration_logits"],
        arguments.get("protection"),arguments.get("metric"),kappa=kappa,rho=rho)


def counter_checks(report):
    c = report["counts"]
    return bool(all(report["counter_identities"].values())
        and c["inner_solves"] <= report.get("maximum_inner_solves",0)
        and c["lbfgs_objective_gradient_evaluations"] <= report.get("maximum_lbfgs_objective_gradient_evaluations",0)
        and c["grouped_evaluations"] <= report.get("maximum_grouped_evaluations",0)
        and c["refinement_hvp_evaluations"] <= report.get("maximum_refinement_hvp_evaluations",0)
        and c["full_vocabulary_evaluations"] <= report.get("maximum_full_vocabulary_evaluations",0)
        and c["network_forward_calls"]==0 and c["network_backprop_calls"]==0)


def derivative_check(protocol):
    fixture = protocol["fixed_general_metric_fixture"]
    args = arrays(fixture)
    before = {k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in args.items()}
    problem = prepare(args,fixture["kappa"],protocol["toy_rho"])
    value = np.array(fixture["coordinates"])
    direction = np.array(fixture["direction"])
    lam = fixture["multiplier"]
    grouped = grouped_evaluate(problem,value,lam)
    update = problem.lift@value
    full = full_evaluate(problem,update)
    full_objective = full["objective"]+lam*full["path_loss"]
    full_gradient = problem.lift.T@(full["objective_gradient"]+lam*full["path_gradient"])
    width,q = value.shape
    hessian = np.kron(problem.lift.T@problem.metric@problem.lift,np.eye(q))
    calibration_hessian = np.zeros_like(hessian)
    for features,baseline,weight,is_calibration in (
            (problem.reduced_hidden,args["logits"],lam,False),
            (problem.reduced_calibration,args["calibration_logits"],problem.kappa/len(problem.reduced_calibration),True)):
        current = baseline.copy()
        current[:,problem.writable] += features@value
        probabilities = np.exp(current-logsumexp(current,axis=1)[:,None])
        for feature,p in zip(features,probabilities):
            complete_covariance = np.diag(p)-np.outer(p,p)
            writable_covariance = complete_covariance[np.ix_(problem.writable,problem.writable)]
            term = weight*np.kron(np.outer(feature,feature),writable_covariance)
            hessian += term
            if is_calibration:
                calibration_hessian += term
    hvp = joint_hessian_vector(problem,grouped,direction)
    diagonal = joint_jacobi_diagonal(problem,grouped)
    epsilon = protocol["tolerances"]["finite_difference_step"]
    finite_gradient = np.zeros_like(value)
    for ij in np.ndindex(value.shape):
        step = np.zeros_like(value)
        step[ij] = epsilon
        finite_gradient[ij] = (grouped_evaluate(problem,value+step,lam)["objective"]
                              -grouped_evaluate(problem,value-step,lam)["objective"])/(2*epsilon)
    finite_hvp = (grouped_evaluate(problem,value+epsilon*direction,lam)["gradient"]
                  -grouped_evaluate(problem,value-epsilon*direction,lam)["gradient"])/(2*epsilon)
    errors = {"full_objective":abs(grouped["objective"]-full_objective),
        "full_chain_gradient":float(np.max(np.abs(grouped["gradient"]-full_gradient))),
        "full_covariance_hvp":float(np.max(np.abs(hvp.ravel()-hessian@direction.ravel()))),
        "complete_jacobi_diagonal":float(np.max(np.abs(diagonal.ravel()-np.diag(hessian)))),
        "finite_difference_gradient":float(np.max(np.abs(grouped["gradient"]-finite_gradient))),
        "finite_difference_hvp":float(np.max(np.abs(hvp-finite_hvp)))}
    eigenvalues = np.linalg.eigvalsh(hessian)
    upper = 1+problem.kappa*np.linalg.norm(problem.reduced_calibration,2)**2/(2*len(problem.reduced_calibration))+lam*np.linalg.norm(problem.reduced_hidden,2)**2/2
    cal_action = float(np.linalg.norm(calibration_hessian@direction.ravel()))
    unchanged = all(hashlib.sha256(args[k].tobytes()).hexdigest()==digest for k,digest in before.items())
    exact_tol = protocol["tolerances"]["full_vocabulary_value_gradient_hvp"]
    finite_tol = protocol["tolerances"]["finite_difference_derivatives"]
    passed = (all(errors[k]<exact_tol for k in
              ("full_objective","full_chain_gradient","full_covariance_hvp","complete_jacobi_diagonal"))
        and errors["finite_difference_gradient"]<finite_tol and errors["finite_difference_hvp"]<finite_tol
        and eigenvalues[0]>=1-exact_tol and eigenvalues[-1]<=upper+exact_tol
        and cal_action>1e-5 and unchanged and problem.reduction["joint_rank"]==3
        and problem.reduction["protected_width"]==4)
    return {"passed":bool(passed),"errors":errors,"complete_hessian_eigenvalues":eigenvalues.tolist(),
            "hessian_upper_bound":float(upper),"nonzero_calibration_hessian_action_norm":cal_action,
            "input_bytes_unchanged":unchanged,"reduction":problem.reduction}


def geometry_check(protocol):
    fixture = protocol["fixed_general_metric_fixture"]
    args = arrays(fixture)
    problem = prepare(args,fixture["kappa"],protocol["toy_rho"])
    update = np.array(fixture["original_projection_probe"])
    projected = problem.lift@(problem.lift.T@problem.metric@update)
    removed = update-projected
    analytic = update.copy()
    analytic[3] = -(problem.metric[3,:3]@update[:3])/problem.metric[3,3]
    original_full,projected_full = full_evaluate(problem,update),full_evaluate(problem,projected)
    energy_removed = float(.5*np.sum(removed*(problem.metric@removed)))
    errors = {"analytic_projection":float(np.max(np.abs(projected-analytic))),
        "protection":float(np.max(np.abs(problem.protection@projected))),
        "target_output":float(np.max(np.abs(problem.hidden@removed))),
        "calibration_output":float(np.max(np.abs(problem.calibration_features@removed))),
        "full_target_loss":abs(original_full["path_loss"]-projected_full["path_loss"]),
        "full_calibration_KL":abs(original_full["calibration_kl"]-projected_full["calibration_kl"]),
        "metric_cross_inner_product":abs(float(np.sum(projected*(problem.metric@removed)))),
        "energy_pythagorean":abs(original_full["energy"]-projected_full["energy"]-energy_removed)}
    passed = (all(x<protocol["tolerances"]["geometry"] for x in errors.values())
              and np.linalg.norm(removed)>1 and energy_removed>0
              and original_full["energy"]>projected_full["energy"])
    return {"passed":bool(passed),"errors":errors,"original_energy":original_full["energy"],
            "projected_energy":projected_full["energy"],"removed_energy":energy_removed,
            "original_update":update.tolist(),"projected_update":projected.tolist(),
            "analytic_projected_update":analytic.tolist()}


def toy_arguments(width=2, tokens=1):
    return {"hidden":np.array([[1.,0.]] if width==2 else [[1.,0.,0.]]),
            "logits":np.zeros((tokens,2)),"targets":np.zeros(tokens,dtype=np.int64),
            "writable":np.array([0]),"calibration_features":np.array([[1.,1.]] if width==2 else [[1.,1.,0.]]),
            "calibration_logits":np.zeros((1,2))}


def logcosh(x):
    return float(np.logaddexp(x,-x)-math.log(2.))


def analytic_toy_check(protocol, kappa, protected=False):
    rho = protocol["toy_rho"]
    margin = math.log(rho/(1-rho))
    args = toy_arguments(3 if protected else 2)
    if protected:
        lower = np.array(protocol["protected_toy"]["cholesky"])
        metric = lower@lower.T
        args.update(metric=metric,protection=np.array([[0.,0.,1.]]))
    else:
        metric = np.eye(2)
    root = brentq(lambda x:metric[1,0]*margin+metric[1,1]*x+
                  .5*kappa*math.tanh((margin+x)/2),-margin,0.,xtol=1e-14,rtol=1e-14)
    analytic = np.array([[margin],[root]]+([[0.]] if protected else []))
    analytic_kl = logcosh((margin+root)/2)
    analytic_energy = float(.5*np.sum(analytic*(metric@analytic)))
    analytic_objective = analytic_energy+kappa*analytic_kl
    derivative = metric[0,0]*margin+metric[0,1]*root+.5*kappa*math.tanh((margin+root)/2)
    analytic_lambda = derivative/(1-rho)
    analytic_xi = -(metric[2,:2]@analytic[:2,0]) if protected else None
    update,report = solve_functional_kl_floor(**args,kappa=kappa,rho=rho,**protocol["solver_options"])
    result = {"kappa":kappa,"protected":protected,"analytic_update":analytic.tolist(),
              "analytic_energy":analytic_energy,"analytic_KL":analytic_kl,
              "analytic_objective":analytic_objective,"analytic_path_nll_multiplier":analytic_lambda,
              "analytic_equality_multiplier":None if analytic_xi is None else float(analytic_xi),
              "solver_report":report,"passed":False}
    if update is None:
        return result
    objective_error = abs(report["objective"]-analytic_objective)
    coordinate_error = float(np.max(np.abs(update-analytic)))
    multiplier_error = abs(report["multiplier"]-analytic_lambda)
    lower_excess = report["best_dual_lower_diagnostic"]-analytic_objective
    xi_error = 0. if not protected else abs(report["equality_multiplier"][0][0]-analytic_xi)
    tolerance = protocol["tolerances"]
    passed = (report["accepted"] and counter_checks(report)
        and coordinate_error<tolerance["analytic_coordinate"]
        and objective_error<tolerance["analytic_relative_objective"]*max(1.,abs(analytic_objective))
        and multiplier_error<tolerance["analytic_relative_multiplier"]*max(1.,abs(analytic_lambda))
        and xi_error<tolerance["analytic_coordinate"]*max(1.,abs(analytic_xi or 0.))
        and lower_excess<tolerance["analytic_lower_bound"]*max(1.,abs(analytic_objective))
        and report["objective"]>=analytic_objective-tolerance["analytic_lower_bound"]*max(1.,abs(analytic_objective))
        and report["path_loss"]<=-math.log(rho) and report["path_probability_F64"]>=rho)
    result.update(passed=bool(passed),coordinate_error=coordinate_error,objective_error=objective_error,
                  path_nll_multiplier_error=multiplier_error,equality_multiplier_error=float(xi_error),
                  lower_diagnostic_minus_analytic_optimum=lower_excess,returned_update=update.tolist())
    return result


def whole_path_check(protocol):
    config = protocol["whole_path_toy"]
    n,rho,kappa = config["tokens"],config["rho"],config["kappa"]
    conditional = rho**(1/n)
    margin = math.log(conditional/(1-conditional))
    args = {"hidden":np.eye(n),"logits":np.zeros((n,2)),"targets":np.zeros(n,dtype=np.int64),
            "writable":np.array([0]),"calibration_features":np.eye(n),
            "calibration_logits":np.zeros((n,2))}
    analytic = np.full((n,1),margin)
    objective = .5*n*margin**2+kappa*logcosh(margin/2)
    multiplier = (margin+kappa*math.tanh(margin/2)/(2*n))/(1-conditional)
    update,report = solve_functional_kl_floor(**args,kappa=kappa,rho=rho,**protocol["solver_options"])
    result = {"passed":False,"analytic_update":analytic.tolist(),"analytic_objective":objective,
              "analytic_path_nll_multiplier":multiplier,"solver_report":report}
    if update is None:
        return result
    tolerance = protocol["tolerances"]
    result.update(coordinate_error=float(np.max(np.abs(update-analytic))),
                  objective_error=abs(report["objective"]-objective),
                  multiplier_error=abs(report["multiplier"]-multiplier),
                  lower_diagnostic_minus_analytic_optimum=report["best_dual_lower_diagnostic"]-objective)
    result["passed"] = bool(report["accepted"] and counter_checks(report)
        and result["coordinate_error"]<tolerance["analytic_coordinate"]
        and result["objective_error"]<tolerance["analytic_relative_objective"]*max(1.,objective)
        and result["multiplier_error"]<tolerance["analytic_relative_multiplier"]*max(1.,multiplier)
        and result["lower_diagnostic_minus_analytic_optimum"]<tolerance["analytic_lower_bound"]*max(1.,objective)
        and report["path_loss"]<=-math.log(rho) and report["path_probability_F64"]>=rho)
    return result


def failure_controls(protocol):
    rho = protocol["toy_rho"]
    entries = []
    args = toy_arguments()
    args["logits"] = np.array([[4.,0.]])
    update,report = solve_functional_kl_floor(**args,kappa=10.,rho=rho,**protocol["solver_options"])
    entries.append({"name":"zero_update_already_feasible","report":report,
        "passed":bool(update is not None and np.array_equal(update,np.zeros((2,1)))
                      and report["accepted"] and report["counts"]["inner_solves"]==0 and counter_checks(report))})
    args = toy_arguments()
    args["protection"] = np.eye(2)
    update,report = solve_functional_kl_floor(**args,kappa=1.,rho=rho,**protocol["solver_options"])
    entries.append({"name":"zero_joint_space","report":report,
        "passed":bool(update is None and report["status"]=="zero_joint_rank_cannot_meet_registered_boundary"
                      and report["counts"]["inner_solves"]==0
                      and not report["general_infeasibility_proven"] and counter_checks(report))})
    options = dict(protocol["solver_options"])
    options.update(initial_lambda=.001,max_lambda=.001,max_bracket_steps=1,max_bisections=0,
                   inner_maxiter=1,inner_maxfun=1,refinement_max_steps=0)
    update,report = solve_functional_kl_floor(**toy_arguments(),kappa=1.,rho=rho,**options)
    entries.append({"name":"hard_objective_budget","report":report,
        "passed":bool(update is None and not report["accepted"]
                      and report["counts"]["inner_budget_exhaustions"]==1
                      and report["counts"]["lbfgs_objective_gradient_evaluations"]==1
                      and not report["general_infeasibility_proven"] and counter_checks(report))})
    args = toy_arguments()
    args.update(protection=np.array([[1.,0.]]),calibration_features=np.array([[0.,1.]]))
    options = dict(protocol["solver_options"])
    options.update(initial_lambda=1.,max_lambda=2.,max_bracket_steps=2,max_bisections=0)
    update,report = solve_functional_kl_floor(**args,kappa=1.,rho=rho,**options)
    entries.append({"name":"target_in_protection_but_joint_space_nonzero","report":report,
        "passed":bool(update is None and report["status"]=="bounded_multiplier_search_found_no_feasible_point"
                      and report["reduction"]["joint_rank"]==1
                      and report["counts"]["bracket_evaluations"]==2
                      and not report["general_infeasibility_proven"] and counter_checks(report))})
    return {"passed":all(row["passed"] for row in entries),"entries":entries}


def invalid_controls(protocol):
    entries = []
    for name in protocol["invalid_controls"]:
        args = toy_arguments()
        options = dict(protocol["solver_options"])
        kappa,rho = 1.,protocol["toy_rho"]
        if name=="negative_kappa":
            kappa = -1.
        elif name=="rho_one":
            rho = 1.
        elif name=="missing_writable_target":
            args["writable"] = np.array([1])
        elif name=="nonfinite_calibration":
            args["calibration_features"] = np.array([[np.nan,1.]])
        elif name=="indefinite_metric":
            args["metric"] = -np.eye(2)
        elif name=="ambiguous_joint_rank":
            args["calibration_features"] = np.array([[0.,1e-13]])
        elif name=="boolean_iteration_limit":
            options["inner_maxiter"] = True
        elif name=="mismatched_calibration_vocabulary":
            args["calibration_logits"] = np.zeros((1,3))
        elif name=="invalid_options_object":
            options = {"options":"invalid"}
        else:
            raise ValueError("unregistered invalid control "+name)
        update,report = solve_functional_kl_floor(**args,kappa=kappa,rho=rho,**options)
        entries.append({"name":name,"report":report,"passed":bool(
            update is None and not report["accepted"] and report["counts"]["inner_solves"]==0
            and report["status"] in ("invalid_input_or_reduction_rejection","numerical_rejection"))})
    return {"passed":all(row["passed"] for row in entries),"entries":entries}


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    arguments = parser.parse_args()
    output = Path(arguments.output)
    if not output.is_dir():
        raise ValueError("registered wrapper must create the output directory")
    cases = output/"cases"
    cases.mkdir(exist_ok=False)
    source = Path(__file__).resolve().parent
    protocol = json.loads((source/"PROTOCOL.json").read_text())
    if asdict(SolverOptions()) != protocol["solver_options"]:
        raise ValueError("source defaults differ from frozen protocol")
    runtime = {"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__}
    expected = protocol["execution"]["runtime"]
    if any(runtime[name]!=expected[name] for name in runtime):
        raise ValueError("runtime differs from frozen synthetic protocol")
    started = time.monotonic()
    results = {}
    tasks = [
        ("full_vocabulary_derivatives_and_complete_Hessian",lambda:derivative_check(protocol)),
        ("non_diagonal_metric_and_joint_null_projection",lambda:geometry_check(protocol))]
    labels = ("0","0p1","1","10")
    if len(protocol["toy_kappa"]) != len(labels):
        raise ValueError("registered toy count changed")
    for label,kappa in zip(labels,protocol["toy_kappa"]):
        tasks.append(("analytic_toy_kappa_"+label,lambda kappa=kappa:analytic_toy_check(protocol,kappa)))
    tasks.extend([
        ("protected_metric_analytic_toy",lambda:analytic_toy_check(protocol,protocol["protected_toy"]["kappa"],True)),
        ("two_token_whole_path_analytic_toy",lambda:whole_path_check(protocol)),
        ("zero_update_zero_space_and_bounded_failures",lambda:failure_controls(protocol)),
        ("invalid_input_controls",lambda:invalid_controls(protocol))])
    if [name for name,_ in tasks] != protocol["fixed_checks"]:
        raise ValueError("check order differs from protocol")
    with (output/"EVENTS.jsonl").open("x",buffering=1) as events,threadpool_limits(limits=protocol["execution"]["threads"]):
        for name,call in tasks:
            item_started = time.monotonic()
            events.write(json.dumps({"event":"check_started","name":name})+"\n")
            try:
                result = call()
            except Exception as error:
                result = {"passed":False,"error":repr(error),"traceback":traceback.format_exc()}
            result.update(name=name,wall_seconds=time.monotonic()-item_started)
            write_json(cases/(name+".json"),result)
            results[name] = result
            events.write(json.dumps({"event":"check_finished","name":name,"passed":result["passed"]})+"\n")
    toys = [results["analytic_toy_kappa_"+label] for label in labels]
    if all(row["passed"] for row in toys):
        tolerance = protocol["tolerances"]["pareto_roundoff"]
        pareto = all(
            toys[i+1]["solver_report"]["calibration_kl"]<=toys[i]["solver_report"]["calibration_kl"]+tolerance
            and toys[i+1]["solver_report"]["energy"]>=toys[i]["solver_report"]["energy"]-tolerance
            for i in range(len(toys)-1))
    else:
        pareto = False
    rows = [{"path":str((cases/(name+".json")).relative_to(output)),
             "bytes":(cases/(name+".json")).stat().st_size,
             "sha256":hashlib.sha256((cases/(name+".json")).read_bytes()).hexdigest(),
             "passed":result["passed"]} for name,result in results.items()]
    final = {"schema":"pft.functional-kl-solver.synthetic-results.v1","runtime":runtime,
             "checks":rows,"passed":bool(all(row["passed"] for row in rows) and pareto),
             "pareto_monotonicity":bool(pareto),"model_calls":0,"actual_feature_files_opened":0,
             "physical_owner_jobs":0,"hia_executions":0,"wall_seconds":time.monotonic()-started,
             "scope":"Frozen synthetic solver/derivative/geometry validation; no actual quality conclusion."}
    write_json(output/"RESULTS.json",final)
    print(json.dumps(final,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
