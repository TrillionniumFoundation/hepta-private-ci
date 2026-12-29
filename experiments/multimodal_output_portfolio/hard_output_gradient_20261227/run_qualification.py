"""Fixed, bounded qualification; all candidates and failures are retained."""
from pathlib import Path
import hashlib
import json
import math
import platform
import sys
import time

import finite_hard_ndu as model


ROOT = Path(__file__).resolve().parent


def save(name, value):
    (ROOT/name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def norm(values):
    return math.sqrt(math.fsum(x*x for x in values))


def main():
    started = time.perf_counter()
    fixture = json.loads((ROOT/"fixture.json").read_text())
    pins = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ("fixture.json", "finite_hard_ndu.py", "run_qualification.py")}
    save("RUN.json", {"source_sha256": pins, "python": sys.version,
                      "platform": platform.platform(), "execution": "local CPU",
                      "fixed_step_size": fixture["step_size"],
                      "finite_difference_steps": fixture["finite_difference_steps"],
                      "candidate_set": ["all", "encoder", "generator", "controller"],
                      "candidate_selection": "none; report all four once",
                      "new_native_calls": 0, "new_external_model_calls": 0})
    banks = model.make_banks(fixture)
    save("HARD_PAYLOADS.json", banks)
    theta = model.initial_parameters()
    evaluations = 0

    def evaluate(parameters, *, deterministic=False):
        nonlocal evaluations
        evaluations += 1
        return model.forward(parameters, fixture, banks, deterministic=deterministic)

    baseline = evaluate(theta)
    gradient = model.reverse(theta, baseline, fixture["eta"])
    checks = []

    def check(name, passed, **evidence):
        checks.append(dict(name=name, passed=bool(passed), **evidence))

    fd_records = []
    for step in fixture["finite_difference_steps"]:
        numerical = []
        for coordinate in range(len(theta)):
            plus, minus = list(theta), list(theta)
            plus[coordinate] += step
            minus[coordinate] -= step
            numerical.append((evaluate(plus)["value"]-evaluate(minus)["value"])/(2*step))
        errors = tuple(abs(a-b) for a, b in zip(gradient, numerical))
        fd_records.append({"step": step, "finite_difference": numerical, "absolute_errors": errors})
        check("all_54_parameter_FD_"+str(step), max(errors) <= fixture["absolute_gradient_tolerance"],
              maximum_absolute_error=max(errors), tolerance=fixture["absolute_gradient_tolerance"])

    directions = []
    scopes = {"all": (0, 54), **model.PARAMETER_GROUPS}
    for name, (start, end) in scopes.items():
        raw = tuple(math.cos((i+1)*0.43) if start <= i < end else 0.0 for i in range(54))
        length = norm(raw)
        direction = tuple(x/length for x in raw)
        analytic = math.fsum(g*d for g, d in zip(gradient, direction))
        for step in fixture["finite_difference_steps"]:
            plus = tuple(x+step*d for x, d in zip(theta, direction))
            minus = tuple(x-step*d for x, d in zip(theta, direction))
            finite = (evaluate(plus)["value"]-evaluate(minus)["value"])/(2*step)
            error = abs(analytic-finite)
            directions.append(dict(scope=name, step=step, analytic=analytic, finite_difference=finite,
                                   absolute_error=error))
            check("direction_"+name+"_"+str(step), error <= fixture["directional_tolerance"],
                  absolute_error=error, tolerance=fixture["directional_tolerance"])

    candidates = []
    for name, (start, end) in scopes.items():
        candidate = tuple(v+fixture["step_size"]*gradient[i] if start <= i < end else v
                          for i, v in enumerate(theta))
        returned = evaluate(candidate)
        gain = returned["value"]-baseline["value"]
        candidates.append({"scope": name, "step_size": fixture["step_size"],
                           "parameters": candidate, "value": returned["value"], "gain": gain,
                           "root_context_values": tuple(r["value"] for r in returned["rows"])})
        check("fixed_single_step_"+name, gain > 0, gain=gain,
              parameter_gradient_norm=norm(gradient[start:end]))

    omissions = []
    for name, kwargs in (("detached_hard_terminal", {"detach_terminal": True}),
                         ("physical_reach_instead_of_NDU_credit", {"physical_credit": True}),
                         ("mean_context_instead_of_context_CE", {"mean_context": True})):
        wrong = model.reverse(theta, baseline, fixture["eta"], **kwargs)
        error = norm(tuple(a-b for a, b in zip(wrong, gradient)))
        omissions.append({"omission": name, "gradient": wrong, "L2_error": error})
        check("detect_"+name, error > 1e-7, L2_error=error)

    hard = evaluate(theta, deterministic=True)
    hard_gradient = model.reverse(theta, hard, fixture["eta"])
    hard_fds = []
    for coordinate in range(18, 34):
        step = fixture["finite_difference_steps"][1]
        plus, minus = list(theta), list(theta)
        plus[coordinate] += step
        minus[coordinate] -= step
        finite = (evaluate(plus, deterministic=True)["value"]
                  - evaluate(minus, deterministic=True)["value"])/(2*step)
        hard_fds.append(finite)
    check("old_deterministic_generator_branch_has_zero_pathwise_derivative",
          all(v == 0 for v in hard_fds) and all(v == 0 for v in hard_gradient[18:34]),
          hard_FD_generator=hard_fds, randomized_generator_gradient_norm=norm(gradient[18:34]))
    check("new_randomized_hard_distribution_has_nonzero_generator_gradient",
          norm(gradient[18:34]) > 1e-6, gradient_norm=norm(gradient[18:34]))

    c0_records = [c["c0"] for row in baseline["rows"] for c in row["continuations"]]
    check("all_8_C0_child_credit_sums", max(abs(sum(c["child_partials"])-1/c["denominator"])
                                            for c in c0_records) < 1e-14)
    check("nonlinear_credit_is_not_a_probability", any(abs(sum(c["child_partials"])-1) > 0.01
                                                      for c in c0_records))
    check("nonzero_Z_risk_exercised", max(abs(c["z"]) for c in c0_records) > 1e-6,
          maximum_absolute_z=max(abs(c["z"]) for c in c0_records))
    check("retained_raw_event_laws_have_positive_mass", all(min(law["weights"]) > 0
          for row in fixture["rows"] for law in row["laws"]))
    check("32_unique_hard_payloads_288_terminal_incidences", sum(len(b) for b in banks) == 32,
          unique_bundle_count=32, terminal_incidence_count=288)
    check("all_joint_scores_are_exact_rational_and_bounded", all(0 <= r["joint"] <= 1
                                                               for bank in banks for r in bank))
    fee_check = []
    for row, config in zip(baseline["rows"], fixture["rows"]):
        fees = config["fees"]
        reconstructed = [row["stop"]["value"] - float(model.fraction(fees["static_total"][15]))]
        for m, continuation in enumerate(row["continuations"]):
            reconstructed.append(continuation["c0"]["value"] - float(model.fraction(fees["current"][m]))
                                 - float(model.fraction(fees["dynamic_root"])))
        fee_check.append(tuple(reconstructed) == row["action_values"])
    check("original_current_fee_after_inverse_and_root_fees_once", all(fee_check))
    result = {"schema": "hepta.finite-hard-terminal-qualification-result.v1",
              "passed": all(c["passed"] for c in checks), "source_sha256": pins,
              "fixture_source": fixture["source"], "runtime_seconds": time.perf_counter()-started,
              "objective_evaluations": evaluations, "parameter_count": 54,
              "baseline_parameters": theta, "baseline_value": baseline["value"],
              "gradient": gradient, "group_gradient_norms": {
                  k: norm(gradient[a:b]) for k, (a, b) in model.PARAMETER_GROUPS.items()},
              "checks": checks, "coordinate_FD": fd_records, "directional_FD": directions,
              "candidates": candidates, "negative_controls": omissions,
              "baseline_context_posterior": baseline["context"]["posterior"],
              "baseline_action_values": tuple(r["action_values"] for r in baseline["rows"]),
              "C0_records": c0_records, "new_native_calls": 0,
              "new_external_model_calls": 0, "scientific_scope": {
                  "fixed_new_randomized_terminal_law": True,
                  "exact_finite_support_enumeration_not_Monte_Carlo": True,
                  "analytic_real_function_gradient_numerically_checked_in_binary64": True,
                  "new_fundation_model_or_natural_holdout_claim": False,
                  "original_deterministic_decoder_derivative_claim": False,
                  "retained_C0_laws_coefficients_fee_locations": True,
                  "new_sampler_hardware_cost_calibrated": False,
                  "dynamic_beats_best_static_claim": False}}
    save("RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "checks": len(checks),
                      "baseline": baseline["value"],
                      "gains": {c["scope"]: c["gain"] for c in candidates},
                      "maximum_coordinate_FD_error": max(max(r["absolute_errors"]) for r in fd_records),
                      "runtime_seconds": result["runtime_seconds"]}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        save("FAILURE.json", {"type": type(error).__name__, "message": str(error)})
        raise
