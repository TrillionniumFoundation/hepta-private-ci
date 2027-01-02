"""Frozen finite-grid qualification for the independent central refinement."""
import argparse
import base64
from dataclasses import replace
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback


def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(v) for v in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    start_cpu, start_wall = time.process_time(), time.monotonic()
    checks, calls, errors, inventory = [], [], [], []
    observations = dict(main=[], upwind_baseline=[], sensitivities=[],
                        time_separation=[], far_separation=[], fits=[],
                        bisection=[], regressions=[])
    freeze_bytes = b""
    versions = dict(python=platform.python_version())
    phase = "source_freeze"
    expected_call_failure = False

    def check(name, condition, **detail):
        checks.append(dict(name=name, passed=bool(condition), **clean(detail)))
        if not condition:
            raise AssertionError(name)

    def progress(name):
        print(json.dumps(dict(phase=name, calls=len(calls),
                              cpu_seconds=time.process_time()-start_cpu)), flush=True)

    try:
        freeze_bytes = (source/"REFINED_SOURCE_FREEZE.json").read_bytes()
        freeze = json.loads(freeze_bytes)
        for expected in freeze["files"]:
            name = expected["path"]
            if Path(name).name != name:
                raise ValueError("freeze requires flat exact source names")
            data = (source/name).read_bytes()
            actual = dict(path=name, bytes=len(data),
                          sha256=hashlib.sha256(data).hexdigest(), git_blob=git_blob(data))
            inventory.append(actual)
            check("source_identity_"+name, all(actual[k] == expected[k]
                  for k in ("path", "bytes", "sha256", "git_blob")), actual=actual)
        protocol = json.loads((source/"REFINED_PROTOCOL.json").read_bytes())
        hard_seconds = protocol["budgets"]["process_cpu_hard_seconds"]
        resource.setrlimit(resource.RLIMIT_CPU, (hard_seconds, hard_seconds))
        check("actual_cpu_limit", resource.getrlimit(resource.RLIMIT_CPU)
              == (hard_seconds, hard_seconds), actual=list(resource.getrlimit(resource.RLIMIT_CPU)))
        sys.path.insert(0, str(source))
        import numpy as np
        import scipy
        import mpmath
        import bounded_feedback as upwind
        import refined_feedback as candidate
        import independent_reference as reference
        for module in (upwind, candidate, reference):
            check("module_path_"+module.__name__,
                  Path(module.__file__).resolve() == source/(module.__name__+".py"))
        versions.update(numpy=np.__version__, scipy=scipy.__version__, mpmath=mpmath.__version__)
        limits = protocol["thresholds"]
        problem = candidate.Problem(**protocol["main"])
        grids = [candidate.Grid(**row) for row in protocol["grids"]]
        dual = protocol["comparison_dual"]

        def summary(result):
            omitted = {"policy", "positions", "final_value", "final_risk", "final_energy",
                       "final_risk_dual_derivative", "stages", "fields"}
            row = {k:v for k,v in result.items() if k not in omitted}
            row["policy_shape"] = list(result["policy"].shape)
            row["recorded_full_fields"] = result.get("fields") is not None
            if "stages" in result:
                row["stage_samples"] = result["stages"][:2]+result["stages"][-1:]
            return row

        def instrument(module, implementation):
            original = module.solve

            def wrapped(p, g, d, policy_kind="optimal", **kwargs):
                if len(calls) >= protocol["budgets"]["maximum_candidate_call_entries"]:
                    raise RuntimeError("qualification call-entry budget reached")
                if time.process_time()-start_cpu >= protocol["budgets"]["science_cpu_seconds"]:
                    raise RuntimeError("qualification science CPU budget reached")
                entry = dict(index=len(calls)+1, phase=phase, implementation=implementation,
                             problem=clean(p.__dict__), grid=clean(g.__dict__), dual=clean(d),
                             policy_kind=policy_kind, options=clean(kwargs),
                             expected_failure=expected_call_failure)
                calls.append(entry)
                cpu, wall = time.process_time(), time.monotonic()
                try:
                    result = original(p, g, d, policy_kind, **kwargs)
                    entry.update(status="completed", risk=result["risk"],
                                 original_value=result["original_value"],
                                 penalized_value=result["penalized_value"],
                                 risk_dual_derivative=result.get("risk_dual_derivative"),
                                 linear_solves=result.get("linear_solves"),
                                 howard_iterations=result["howard_iterations"])
                    return result
                except Exception as error:
                    entry.update(status="rejected_or_failed", error_type=type(error).__name__,
                                 error_message=str(error))
                    raise
                finally:
                    entry.update(cpu_seconds=time.process_time()-cpu,
                                 elapsed_seconds=time.monotonic()-wall)
            module.solve = wrapped
        instrument(candidate, "central_midpoint")
        instrument(upwind, "frozen_upwind")

        def validate_result(label, p, g, result):
            check(label+"_finite", all(math.isfinite(result[k]) for k in
                  ("risk", "energy", "original_value", "penalized_value", "risk_dual_derivative")))
            check(label+"_risk_box", -1e-10 <= result["risk"] <= 1+1e-10)
            check(label+"_energy_nonnegative", result["energy"] >= -1e-10)
            check(label+"_action_box", max(abs(result["action_min"]),
                  abs(result["action_max"])) <= p.bound+1e-12)
            check(label+"_decomposition", result["maximum_value_decomposition_error"]
                  <= limits["value_decomposition_abs"],
                  observed=result["maximum_value_decomposition_error"])
            check(label+"_clock", result["stage_count"] == g.time_steps+1
                  and result["stages"][-1]["new"] == p.horizon
                  and abs(result["stage_duration_total"]-p.horizon) <= 4*math.ulp(p.horizon))
            check(label+"_explicit_positive", result["minimum_explicit_diagonal"] >= 0)
            forward = candidate.forward_check(p, g, result)
            check(label+"_adjoint", max(abs(forward[k]) for k in
                  ("risk_difference", "energy_difference", "objective_difference"))
                  <= limits["forward_objective_abs"], forward=forward)
            check(label+"_mass", forward["maximum_mass_error"] <= limits["forward_mass_abs"]
                  and forward["minimum_mass"] >= -1e-12, forward=forward)
            return forward

        references = {}
        for policy, action in protocol["constant_policies"].items():
            references[policy] = reference.constant_reference(
                problem.beta, problem.diffusion, problem.horizon, problem.start,
                action, problem.temperature, problem.hit_cost, dual, dps=80)
        observations["constant_references"] = references
        coarse = {}
        main_rows = {}
        phase = "main_refinement"
        for index, grid in enumerate(grids):
            current = {}
            for policy in protocol["policies"]:
                result = candidate.solve(problem, grid, dual, policy)
                forward = validate_result("main_"+str(index)+"_"+policy, problem, grid, result)
                row = dict(grid_index=index, result=summary(result), forward=forward)
                if policy in references:
                    ref = references[policy]
                    row["reference_errors"] = dict(
                        risk=result["risk"]-ref["probability"],
                        energy=result["energy"]-ref["energy"],
                        penalized_value=result["penalized_value"]-ref["penalized_value"])
                observations["main"].append(row)
                main_rows[(index, policy)] = row
                current[policy] = result
            check("same_dual_dominance_"+str(index),
                  current["optimal"]["penalized_value"] <=
                  current["clipped_free"]["penalized_value"]+limits["grid_dominance_abs"])
            if index == 0:
                coarse = current
            progress("main_grid_"+str(index))
        for policy in references:
            for quantity in ("risk", "energy"):
                if policy == "passive" and quantity == "energy":
                    continue
                values = [abs(main_rows[(i,policy)]["reference_errors"][quantity]) for i in range(3)]
                check("constant_fine_"+policy+"_"+quantity,
                      values[-1] <= limits["constant_"+quantity+"_fine_abs"], errors=values)
                check("constant_refinement_"+policy+"_"+quantity,
                      values[1] <= limits["constant_refinement_ratio"]*values[0]
                      and values[2] <= limits["constant_refinement_ratio"]*values[1], errors=values)

        phase = "frozen_upwind_baseline"
        baseline = protocol["upwind_baseline"]
        baseline_grid = upwind.Grid(**{k:baseline[k] for k in ("extent","space_steps","time_steps")})
        for policy in baseline["policies"]:
            result = upwind.solve(problem, baseline_grid, dual, policy)
            ref = references[policy]
            observations["upwind_baseline"].append(dict(result=summary(result),
                reference_errors=dict(risk=result["risk"]-ref["probability"],
                                      energy=result["energy"]-ref["energy"]),
                comparison_scope="accuracy and observed costs; not an equal-grid claim"))

        phase = "sensitivity"
        sensitivity = protocol["sensitivity"]
        for panel in ("unsaturated", "switching"):
            p = replace(problem, hit_cost=sensitivity["unsaturated_hit_cost"]) if panel == "unsaturated" else problem
            d = sensitivity["unsaturated_dual"] if panel == "unsaturated" else sensitivity["switch_case_dual"]
            steps = sensitivity["steps"] if panel == "unsaturated" else sensitivity["switch_steps"]
            for policy in sensitivity["policy_kinds"]:
                base = candidate.solve(p, grids[0], d, policy) if panel == "unsaturated" else coarse[policy]
                if panel == "unsaturated":
                    check("unsaturated_margin_"+policy,
                          base["minimum_clipping_distance"] >= sensitivity["unsaturated_minimum_distance"],
                          distance=base["minimum_clipping_distance"])
                panel_row = dict(panel=panel, policy=policy, base=summary(base), differences=[])
                for h in steps:
                    minus = candidate.solve(p, grids[0], d-h, policy)
                    plus = candidate.solve(p, grids[0], d+h, policy)
                    value_difference = (plus["penalized_value"]-minus["penalized_value"])/(2*h)
                    risk_difference = (plus["risk"]-minus["risk"])/(2*h)
                    entry = dict(step=h, value_central_difference=value_difference,
                        value_envelope_gap=value_difference-base["risk"],
                        risk_central_difference=risk_difference,
                        risk_sensitivity_gap=risk_difference-base["risk_dual_derivative"],
                        risk_left_difference=(base["risk"]-minus["risk"])/h,
                        risk_right_difference=(plus["risk"]-base["risk"])/h,
                        minimum_switch_distance=min(minus["minimum_clipping_distance"],
                                                    plus["minimum_clipping_distance"],
                                                    base["minimum_clipping_distance"]))
                    panel_row["differences"].append(entry)
                    if panel == "unsaturated":
                        check("unsaturated_perturbation_margin_"+policy+"_"+str(h),
                              entry["minimum_switch_distance"] >= sensitivity["unsaturated_minimum_distance"])
                    threshold = limits["unsaturated_risk_sensitivity_abs"] if panel == "unsaturated" else limits["switch_risk_sensitivity_abs"]
                    check("risk_derivative_"+panel+"_"+policy+"_"+str(h),
                          abs(entry["risk_sensitivity_gap"]) <= threshold, observed=entry)
                    if policy == "optimal":
                        check("value_envelope_"+panel+"_"+str(h),
                              abs(entry["value_envelope_gap"]) <= limits["unsaturated_value_envelope_abs"],
                              observed=entry)
                observations["sensitivities"].append(panel_row)
        progress("sensitivity_complete")

        phase = "time_and_far_separation"
        time_grid = candidate.Grid(**protocol["time_refinement"])
        for policy in ("optimal", "clipped_free"):
            result = candidate.solve(problem, time_grid, dual, policy)
            observations["time_separation"].append(dict(
                result=summary(result),
                coarse_differences={k:result[k]-coarse[policy][k] for k in
                                   ("risk","energy","penalized_value","original_value")}))
        for specification in protocol["far_separation"]:
            grid = candidate.Grid(**specification)
            tail = reference.far_field_reference(
                problem.beta,problem.diffusion,problem.horizon,problem.start,
                grid.extent,problem.bound,problem.temperature,problem.hit_cost+dual,dps=80)
            for policy in ("optimal", "clipped_free"):
                result = candidate.solve(problem, grid, dual, policy)
                differences = {k:result[k]-coarse[policy][k] for k in
                               ("risk","energy","penalized_value","original_value")}
                observations["far_separation"].append(dict(result=summary(result),
                    differences_from_extent_9=differences, continuous_tail_reference=tail,
                    tail_scope="continuous tail only; not a bound on grid error"))
                check("far_value_"+str(grid.extent)+"_"+policy,
                      abs(differences["penalized_value"]) <= limits["far_value_difference_abs"],
                      differences=differences)

        phase = "same_risk_newton"
        config = protocol["same_risk"]
        fit_rows = {}
        for index in config["fit_grid_indices"]:
            for policy in config["policies"]:
                before, cpu = len(calls), time.process_time()
                fit = candidate.fit_budget(problem, grids[index], config["epsilon"],
                    policy_kind=policy, risk_tolerance=config["risk_tolerance"],
                    max_solves=config["newton_max_solves"])
                elapsed_cpu = time.process_time()-cpu
                result = fit["result"]
                forward = validate_result("fit_"+str(index)+"_"+policy, problem, grids[index], result)
                check("fit_feasible_"+str(index)+"_"+policy,
                      0 <= config["epsilon"]-result["risk"] <= config["risk_tolerance"])
                check("fit_accounted_"+str(index)+"_"+policy,
                      len(calls)-before == len(fit["history"]))
                row = dict(grid_index=index, policy=policy, result=summary(result),
                           history=fit["history"], solve_entries=len(calls)-before,
                           cpu_seconds=elapsed_cpu, forward=forward)
                observations["fits"].append(row)
                fit_rows[(index,policy)] = row
            check("same_risk_cost_"+str(index),
                  fit_rows[(index,"optimal")]["result"]["original_value"] <=
                  fit_rows[(index,"clipped_free")]["result"]["original_value"]
                  +limits["fit_objective_agreement_abs"])
            progress("fit_grid_"+str(index))

        def bisect_fit(p, g, epsilon, policy, tolerance, max_solves):
            history = []
            def evaluate(d):
                result = candidate.solve(p,g,d,policy)
                history.append(dict(dual=d,risk=result["risk"],objective=result["original_value"]))
                return result
            base = evaluate(0.)
            if base["risk"] <= epsilon:
                return base, history
            maximum = min(20.,30*p.temperature-p.hit_cost)
            low, high = 0.,min(p.temperature,maximum)
            while len(history) < max_solves:
                result = evaluate(high)
                if result["risk"] <= epsilon:
                    best = result
                    break
                if high == maximum:
                    raise ArithmeticError("reference bisection cannot bracket")
                low, high = high,min(2*high,maximum)
            else:
                raise ArithmeticError("reference bisection bracket budget")
            while len(history) < max_solves:
                if epsilon-best["risk"] <= tolerance:
                    return best,history
                middle = (low+high)/2
                result = evaluate(middle)
                if result["risk"] <= epsilon:
                    high,best = middle,result
                else:
                    low = middle
            if epsilon-best["risk"] <= tolerance:
                return best,history
            raise ArithmeticError("reference bisection budget")

        phase = "same_grid_pure_bisection"
        index = config["bisection_grid_index"]
        for policy in config["policies"]:
            before,cpu = len(calls),time.process_time()
            best,history = bisect_fit(problem,grids[index],config["epsilon"],policy,
                config["risk_tolerance"],config["bisection_max_solves"])
            row = dict(grid_index=index,policy=policy,result=summary(best),history=history,
                       solve_entries=len(calls)-before,cpu_seconds=time.process_time()-cpu)
            observations["bisection"].append(row)
            newton = fit_rows[(index,policy)]
            check("newton_bisection_feasible_"+policy,
                  0 <= config["epsilon"]-best["risk"] <= config["risk_tolerance"])
            check("newton_bisection_cost_"+policy,
                  abs(best["original_value"]-newton["result"]["original_value"])
                  <= limits["fit_objective_agreement_abs"])
            check("newton_fewer_calls_"+policy,
                  newton["solve_entries"] < row["solve_entries"],
                  newton=newton["solve_entries"],bisection=row["solve_entries"])
        progress("bisection_complete")

        phase = "optional_field_capture"
        result = candidate.solve(problem,grids[0],dual,"optimal",return_fields=True)
        fields = result["fields"]
        check("field_shapes", all(fields[k].shape == (grids[0].time_steps+2,
              grids[0].space_steps+1) for k in ("value","risk","energy")))
        check("field_times", np.array_equal(fields["times"],
              np.array([0.]+[s["new"] for s in result["stages"]]))
              and np.all(np.diff(fields["times"]) > 0))
        check("field_theta", np.array_equal(fields["theta"],
              np.array([1.,1.]+[.5]*(grids[0].time_steps-1))))
        check("field_durations", np.array_equal(fields["duration"],np.diff(fields["times"])))
        check("field_finals", all(np.array_equal(fields[k][-1],result["final_"+k])
              for k in ("value","risk","energy")))
        field_error = float(np.max(np.abs(fields["value"]-
                            ((problem.hit_cost+dual)*fields["risk"]+fields["energy"]))))
        check("field_decomposition",field_error <= limits["value_decomposition_abs"],
              maximum_error=field_error)
        check("default_no_fields",coarse["optimal"]["fields"] is None)
        observations["field_capture"] = dict(shape=list(fields["value"].shape),
            time_count=len(fields["times"]),stage_count=len(fields["theta"]),
            minimum_time=float(fields["times"][0]),maximum_time=float(fields["times"][-1]),
            decomposition_error=field_error,
            scope="actual complete time layers checked at runtime; not serialized or a continuous reconstruction")
        del result,fields

        phase = "fit_budget_regressions"
        row = fit_rows[(0,"optimal")]
        bracket_target = row["history"][1]["risk"]+5e-6
        before = len(calls)
        fit = candidate.fit_budget(problem,grids[0],bracket_target,
                                  risk_tolerance=1e-5,max_solves=2)
        check("last_bracketing_solve_accepted",len(calls)-before == 2
              and 0 <= bracket_target-fit["result"]["risk"] <= 1e-5)
        before = len(calls)
        exact_budget = row["solve_entries"]
        fit = candidate.fit_budget(problem,grids[0],config["epsilon"],
            risk_tolerance=config["risk_tolerance"],max_solves=exact_budget)
        check("last_newton_solve_accepted",len(calls)-before == exact_budget
              and 0 <= config["epsilon"]-fit["result"]["risk"] <= config["risk_tolerance"])
        for label, exception, operation, expected_entries in (
            ("unconverged_budget",ArithmeticError,
             lambda:candidate.fit_budget(problem,grids[0],config["epsilon"],
                 risk_tolerance=config["risk_tolerance"],max_solves=2),2),
            ("below_floor",ValueError,
             lambda:candidate.fit_budget(problem,grids[0],candidate.risk_floor(problem)/2),0),
            ("nan_tolerance",ValueError,
             lambda:candidate.fit_budget(problem,grids[0],config["epsilon"],
                                          risk_tolerance=float("nan")),0)):
            before = len(calls)
            caught = None
            try:
                operation()
            except exception as error:
                caught = dict(type=type(error).__name__,message=str(error))
            check("rejected_"+label,caught is not None and len(calls)-before == expected_entries,
                  exception=caught,solve_entries=len(calls)-before)
            observations["regressions"].append(dict(label=label,exception=caught,
                                                    solve_entries=len(calls)-before))
        phase = "invalid_input_admission"
        bad = [
            ("peclet",lambda:candidate.solve(replace(problem,diffusion=.05,beta=2,bound=5),
                                              candidate.Grid(9,20,260),0.)),
            ("explicit_positivity",lambda:candidate.solve(problem,replace(grids[0],time_steps=20),0.)),
            ("space_limit",lambda:candidate.solve(problem,replace(grids[0],space_steps=1601),0.)),
            ("time_limit",lambda:candidate.solve(problem,replace(grids[0],time_steps=8001),0.)),
            ("work_limit",lambda:candidate.solve(problem,candidate.Grid(9,1600,8000),0.)),
            ("nan_dual",lambda:candidate.solve(problem,grids[0],float("nan"))),
            ("negative_dual",lambda:candidate.solve(problem,grids[0],-1.)),
            ("unknown_policy",lambda:candidate.solve(problem,grids[0],0.,"unknown")),
            ("nonbool_fields",lambda:candidate.solve(problem,grids[0],0.,return_fields=1)),
            ("refractory",lambda:candidate.solve(replace(problem,refractory=.5),grids[0],0.)),
            ("dual_limit",lambda:candidate.solve(problem,grids[0],21.)),
            ("tilt_domain",lambda:candidate.solve(replace(problem,temperature=.05),grids[0],2.)),
            ("boolean_grid",lambda:candidate.solve(problem,replace(grids[0],space_steps=True),0.)),
        ]
        for label,operation in bad:
            expected_call_failure = True
            caught = None
            try:
                operation()
            except ValueError as error:
                caught = dict(type=type(error).__name__,message=str(error))
            finally:
                expected_call_failure = False
            check("admission_"+label,caught is not None,exception=caught)
        check("call_indices", [r["index"] for r in calls] == list(range(1,len(calls)+1)))
        check("expected_call_failures",all(r["expected_failure"] for r in calls
              if r["status"] == "rejected_or_failed"))
        check("science_cpu_budget",time.process_time()-start_cpu
              <= protocol["budgets"]["science_cpu_seconds"])
        progress("qualification_complete")
    except Exception as error:
        errors.append(dict(type=type(error).__name__,message=str(error),
                           traceback=traceback.format_exc(),phase=phase))
    result = dict(
        schema="hcsn.refined_bounded_actuator.qualification.v1",
        status="passed" if checks and all(r["passed"] for r in checks) and not errors else "failed",
        checks_total=len(checks),checks_passed=sum(r["passed"] for r in checks),
        checks_failed=sum(not r["passed"] for r in checks),errors=errors,
        source_freeze_sha256=hashlib.sha256(freeze_bytes).hexdigest(),inputs=inventory,
        calls_total=len(calls),calls_completed=sum(r["status"] == "completed" for r in calls),
        calls_rejected_or_failed=sum(r["status"] == "rejected_or_failed" for r in calls),
        science_cpu_seconds=time.process_time()-start_cpu,elapsed_seconds=time.monotonic()-start_wall,
        versions=versions,platform=platform.platform(),
        github={name:os.environ.get(name) for name in
                ("GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT")},
        cost_scope="CPU includes imports, oracle calls, candidate/reference solves and checks; excludes final JSON encoding and upload.",
        scientific_scope="finite single-cell one-hit numerical refinement; no continuous certificate or owner adoption",
        checks=checks)
    for name,value in (("RESULT.json",result),("OBSERVATIONS.json",observations),("CALLS.json",calls)):
        (output/name).write_text(json.dumps(clean(value),indent=2,allow_nan=False)+"\n")
    manifest = []
    for name in ("RESULT.json","OBSERVATIONS.json","CALLS.json"):
        data = (output/name).read_bytes()
        manifest.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                             git_blob=git_blob(data)))
    (output/"MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    for row in manifest+[dict(path="MANIFEST.json")]:
        data = (output/row["path"]).read_bytes()
        encoded = base64.b64encode(data).decode()
        chunks = [encoded[i:i+6000] for i in range(0,len(encoded),6000)]
        print("HCSN_ARTIFACT_BEGIN "+json.dumps(dict(path=row["path"],bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),git_blob=git_blob(data),chunks=len(chunks))))
        for index,chunk in enumerate(chunks):
            print("HCSN_ARTIFACT_DATA "+json.dumps(dict(path=row["path"],index=index,data=chunk)))
        print("HCSN_ARTIFACT_END "+json.dumps(dict(path=row["path"])))
    print(json.dumps({key:result[key] for key in
                     ("status","checks_total","checks_passed","calls_total","science_cpu_seconds")}),flush=True)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
