"""Frozen finite-grid qualification; retain failed gates and exact output bytes."""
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    start_cpu, start_wall = time.process_time(), time.monotonic()
    checks, observations, calls, inventory = [], [], [], []
    errors = []
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    freeze_bytes = (root/"SOURCE_FREEZE.json").read_bytes()
    freeze = json.loads(freeze_bytes)
    process_limit = protocol["budgets"]["process_cpu_hard_seconds"]
    resource.setrlimit(resource.RLIMIT_CPU, (process_limit, process_limit))
    def check(name, passed, **details):
        checks.append(dict(name=name, passed=bool(passed), details=details))
    try:
        check("process_cpu_hard_cap", resource.getrlimit(resource.RLIMIT_CPU) == (process_limit, process_limit),
              actual_limits=resource.getrlimit(resource.RLIMIT_CPU), declared_hard_seconds=process_limit)
        for item in freeze["files"]:
            path = root/item["path"]
            if path.parent != root or path.suffix not in (".py", ".json"):
                raise ValueError("unexpected frozen source path")
            data = path.read_bytes()
            observed = git_blob(data)
            inventory.append(dict(path=item["path"], bytes=len(data), git_blob=observed,
                                  sha256=hashlib.sha256(data).hexdigest()))
            if observed != item["git_blob"]:
                raise ValueError("frozen input mismatch: "+item["path"])
        import numpy as np
        import scipy
        import mpmath
        import bounded_feedback as candidate
        import independent_reference as reference
        original_solve = candidate.solve
        def tracked(problem, grid, dual, policy_kind="optimal"):
            if time.process_time()-start_cpu > protocol["budgets"]["science_cpu_seconds"]:
                raise RuntimeError("scientific CPU budget exhausted")
            record = dict(index=len(calls)+1, dual=dual if math.isfinite(dual) else repr(dual), policy=policy_kind,
                          grid=grid.__dict__, status="started")
            calls.append(record)
            tick = time.process_time()
            try:
                result = original_solve(problem, grid, dual, policy_kind)
                record.update(status="completed", risk=result["risk"],
                              original_value=result["original_value"],
                              penalized_value=result["penalized_value"])
                return result
            except Exception as error:
                record.update(status="rejected_or_failed", error=type(error).__name__, message=str(error))
                raise
            finally:
                record["cpu_seconds"] = time.process_time()-tick
        candidate.solve = tracked
        def summarize(result):
            return {key:value for key,value in result.items() if not isinstance(value, np.ndarray)}
        def assess(label, problem, grid, result):
            forward = candidate.forward_check(problem, grid, result)
            observations.append(dict(label=label, result=summarize(result), forward=forward))
            gate = protocol["thresholds"]
            check(label+":actions", result["action_min"] >= -problem.bound-1e-12
                  and result["action_max"] <= problem.bound+1e-12)
            check(label+":adjoint", max(abs(forward[key]) for key in
                  ("risk_difference", "energy_difference", "objective_difference"))
                  <= gate["forward_objective_abs"], **forward)
            check(label+":mass", forward["maximum_mass_error"] <= gate["forward_mass_abs"])
            check(label+":decomposition", result["maximum_value_decomposition_error"]
                  <= gate["value_decomposition_abs"])
            if result["policy_kind"] == "optimal":
                check(label+":iteration", result["maximum_hjb_residual"]
                      <= 2e-8*(1+problem.hit_cost+result["dual"]+problem.temperature))
        problem = candidate.Problem(**protocol["main"])
        gate = protocol["thresholds"]
        refs = {}
        for kind, action in (("passive", 0.), ("maximum", problem.bound)):
            refs[kind] = reference.constant_reference(problem.beta, problem.diffusion,
                problem.horizon, problem.start, action, problem.temperature,
                problem.hit_cost, protocol["comparison_dual"])
        check("analytic_floor", abs(candidate.risk_floor(problem)-refs["maximum"]["probability"])
              <= gate["cdf_reference_abs"], reference=refs["maximum"])
        constant_errors = {kind:[] for kind in refs}
        for steps in protocol["main_grid_steps"]:
            grid = candidate.Grid(protocol["extent"], steps, steps)
            by_policy = {}
            for kind in ("passive", "maximum", "clipped_free", "optimal", "clipped_limit"):
                result = candidate.solve(problem, grid, protocol["comparison_dual"], kind)
                assess("main_"+str(steps)+"_"+kind, problem, grid, result)
                by_policy[kind] = summarize(result)
                if kind in refs:
                    constant_errors[kind].append(dict(steps=steps,
                        risk=abs(result["risk"]-refs[kind]["probability"]),
                        energy=abs(result["energy"]-refs[kind]["energy"])))
            check("dominance_"+str(steps), by_policy["optimal"]["penalized_value"]
                  <= by_policy["clipped_free"]["penalized_value"]+gate["grid_dominance_abs"])
            check("limit_risk_order_"+str(steps), by_policy["maximum"]["risk"]
                  <= by_policy["clipped_limit"]["risk"]+1e-9
                  and by_policy["clipped_limit"]["risk"] <= by_policy["clipped_free"]["risk"]+1e-9)
        for kind, series in constant_errors.items():
            check(kind+":fine_reference", series[-1]["risk"] <= gate["constant_risk_fine_abs"]
                  and series[-1]["energy"] <= gate["constant_energy_fine_abs"], errors=series)
            check(kind+":risk_refinement", series[-1]["risk"]
                  <= gate["constant_refinement_ratio"]*series[-2]["risk"]+5e-6)
        for panel in protocol["other_panels"]:
            model = candidate.Problem(**panel["problem"])
            n = protocol["other_grid_steps"]
            grid = candidate.Grid(protocol["extent"], n, n)
            rows = {}
            for kind in ("clipped_free", "optimal"):
                result = candidate.solve(model, grid, panel["dual"], kind)
                assess(panel["id"]+"_"+kind, model, grid, result)
                rows[kind] = summarize(result)
            check(panel["id"]+":dominance", rows["optimal"]["penalized_value"]
                  <= rows["clipped_free"]["penalized_value"]+gate["grid_dominance_abs"])
        zero_model = replace(problem, hit_cost=0.)
        small = candidate.Grid(protocol["extent"], 60, 60)
        zero = candidate.solve(zero_model, small, 0.)
        check("zero_objective", zero["action_min"] == zero["action_max"] == 0.
              and zero["original_value"] == zero["penalized_value"] == 0.)
        for beta in (-1.4, -.2, .2, 1.4):
            model = replace(problem, beta=beta, bound=.7)
            values = np.array([1.2, .8, .9, .3, .1])
            dx = .2
            chosen = candidate._policy(model, dx, values)
            dense = np.linspace(-model.bound, model.bound, 20001)
            scores = []
            for index, action in enumerate(chosen, 1):
                def objective(actions):
                    drift = actions-beta
                    return (model.diffusion/dx**2*(values[index-1]-2*values[index]+values[index+1])
                        + np.maximum(drift, 0)*(values[index+1]-values[index])/dx
                        + np.minimum(drift, 0)*(values[index]-values[index-1])/dx
                        + model.temperature/(4*model.diffusion)*actions**2)
                scores.append(float(objective(action)-np.min(objective(dense))))
            check("piecewise_hamiltonian_"+str(beta), max(scores) <= gate["hamiltonian_dense_abs"],
                  chosen=chosen.tolist(), excesses=scores)
        for x, remaining in ((.01, .01), (.6, .75), (2., .2), (5., .75)):
            first = reference.constant_reference(problem.beta, problem.diffusion,
                remaining, x, 0., problem.temperature, problem.hit_cost, 1.2)
            probability, derivative = candidate.first_hit(remaining, x, problem.beta, problem.diffusion)
            free = reference.free_action_reference(problem.beta, problem.diffusion,
                remaining, x, problem.temperature, problem.hit_cost+1.2)
            limit = reference.clip_limit_action(problem.beta, problem.diffusion,
                remaining, x, problem.bound)
            errors_here = [abs(float(probability)-first["probability"]),
                abs(float(derivative)-first["probability_x"]),
                abs(float(candidate.free_feedback(problem, 1.2, remaining, x))-free["action"]),
                abs(float(candidate.clipped_limit_feedback(problem, remaining, x))-limit["action"])]
            check("point_reference_"+str(x), max(errors_here) <= 2e-11,
                  position=x, remaining=remaining, absolute_errors=errors_here)
        fitted = {}
        settings = protocol["same_risk"]
        fit_grid = candidate.Grid(protocol["extent"], settings["grid_steps"], settings["grid_steps"])
        for kind in settings["policies"]:
            fit = candidate.fit_budget(problem, fit_grid, settings["epsilon"], policy_kind=kind,
                risk_tolerance=settings["risk_tolerance"], max_solves=settings["max_solves"])
            result = fit["result"]
            assess("same_risk_"+kind, problem, fit_grid, result)
            fitted[kind] = summarize(result)
            observations.append(dict(label="fit_history_"+kind, history=fit["history"]))
            check("root_fit_"+kind, 0 <= settings["epsilon"]-result["risk"] <= settings["risk_tolerance"],
                  dual=result["dual"], solves=len(fit["history"]))
        allowance = max(row["dual"] for row in fitted.values())*settings["risk_tolerance"]
        check("same_risk_cost_order", fitted["optimal"]["original_value"]
              <= fitted["clipped_free"]["original_value"]+allowance+gate["grid_dominance_abs"],
              observed_cost_difference=fitted["clipped_free"]["original_value"]-fitted["optimal"]["original_value"],
              risk_tolerance_cost_allowance=allowance, excludes_computation_cost=True)
        tight = protocol["tight_budget"]
        tight_grid = candidate.Grid(protocol["extent"], tight["grid_steps"], tight["grid_steps"])
        fit = candidate.fit_budget(problem, tight_grid, tight["epsilon"],
            risk_tolerance=tight["risk_tolerance"], max_solves=tight["max_solves"])
        assess("tight_budget_optimal", problem, tight_grid, fit["result"])
        observations.append(dict(label="tight_budget_fit", history=fit["history"]))
        check("tight_grid_budget", 0 <= tight["epsilon"]-fit["result"]["risk"] <= tight["risk_tolerance"],
              continuous_feasibility_bound=False)
        at_max_dual = candidate.solve(problem, tight_grid, tight["clipped_finite_dual_limit"], "clipped_free")
        at_limit = candidate.solve(problem, tight_grid, 0., "clipped_limit")
        assess("clipped_max_declared_dual", problem, tight_grid, at_max_dual)
        assess("clipped_limit_grid", problem, tight_grid, at_limit)
        check("clipped_family_limit_order", at_max_dual["risk"] >= at_limit["risk"]-1e-9)
        observations.append(dict(label="tight_budget_comparison",
            bounded_grid_risk=fit["result"]["risk"], clipped_limit_grid_risk=at_limit["risk"],
            exact_floor=refs["maximum"]["decimal_strings"]["probability"],
            mathematical_gap_theorem_is_separate=True))
        second = candidate.solve(problem, small, problem.temperature)
        middle = candidate.solve(problem, small, problem.temperature/2)
        for label, target, maximum in (("last_bracket", second["risk"]+5e-6, 2),
                                       ("last_bisection", middle["risk"]+5e-6, 3)):
            before = len(calls)
            fit = candidate.fit_budget(problem, small, target, risk_tolerance=1e-5, max_solves=maximum)
            check(label, len(calls)-before == maximum and len(fit["history"]) == maximum
                  and 0 <= target-fit["result"]["risk"] <= 1e-5,
                  solves=len(calls)-before, history=fit["history"])
        before = len(calls)
        rejected = False
        try:
            candidate.fit_budget(problem, small, middle["risk"]+5e-6, risk_tolerance=1e-5, max_solves=2)
        except ArithmeticError:
            rejected = True
        check("unconverged_budget_rejected", rejected and len(calls)-before == 2)
        before = len(calls)
        rejected = False
        try:
            candidate.fit_budget(problem, small, .2)
        except ValueError:
            rejected = True
        check("below_floor_no_pde", rejected and len(calls) == before)
        bad_calls = [lambda: candidate.solve(replace(problem, refractory=.5), small, 0.),
            lambda: candidate.solve(replace(problem, bound=-1.), small, 0.),
            lambda: candidate.solve(replace(problem, start=float("nan")), small, 0.),
            lambda: candidate.solve(problem, replace(small, time_steps=True), 0.),
            lambda: candidate.solve(problem, small, -1.),
            lambda: candidate.solve(problem, small, float("nan")),
            lambda: candidate.solve(problem, small, 21.),
            lambda: candidate.solve(problem, small, 0., "unknown")]
        for index, call in enumerate(bad_calls):
            rejected = False
            try:
                call()
            except ValueError:
                rejected = True
            check("admission_"+str(index), rejected)
        versions = dict(python=platform.python_version(), numpy=np.__version__,
                        scipy=scipy.__version__, mpmath=mpmath.__version__)
    except Exception as error:
        errors.append(dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
        versions = dict(python=platform.python_version())
    result = dict(schema="hcsn.bounded_actuator.qualification.v1",
        status="passed" if checks and all(row["passed"] for row in checks) and not errors else "failed",
        checks_total=len(checks), checks_passed=sum(row["passed"] for row in checks),
        checks_failed=sum(not row["passed"] for row in checks), errors=errors,
        source_freeze_sha256=hashlib.sha256(freeze_bytes).hexdigest(), inputs=inventory,
        calls_total=len(calls), calls_completed=sum(row["status"] == "completed" for row in calls),
        calls_rejected_or_failed=sum(row["status"] == "rejected_or_failed" for row in calls),
        science_cpu_seconds=time.process_time()-start_cpu, elapsed_seconds=time.monotonic()-start_wall,
        versions=versions, platform=platform.platform(),
        actual_process_cpu_limits=resource.getrlimit(resource.RLIMIT_CPU),
        github={name:os.environ.get(name) for name in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")},
        source_scope="finite single-cell one-hit grid qualification; no owner or application adoption",
        checks=checks)
    for name, value in (("RESULT.json", result), ("OBSERVATIONS.json", observations), ("CALLS.json", calls)):
        (output/name).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    manifest = []
    for name in ("RESULT.json", "OBSERVATIONS.json", "CALLS.json"):
        data = (output/name).read_bytes()
        manifest.append(dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), git_blob=git_blob(data)))
    (output/"MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    for row in manifest+[dict(path="MANIFEST.json")]:
        data = (output/row["path"]).read_bytes()
        encoded = base64.b64encode(data).decode()
        chunks = [encoded[index:index+6000] for index in range(0, len(encoded), 6000)]
        print("HCSN_ARTIFACT_BEGIN "+json.dumps(dict(path=row["path"], bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(), git_blob=git_blob(data), chunks=len(chunks))))
        for index, chunk in enumerate(chunks):
            print("HCSN_ARTIFACT_DATA "+json.dumps(dict(path=row["path"], index=index, data=chunk)))
        print("HCSN_ARTIFACT_END "+json.dumps(dict(path=row["path"])))
    print(json.dumps({key:result[key] for key in ("status", "checks_total", "checks_passed", "calls_total", "science_cpu_seconds")}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
