"""One frozen numerical qualification of the finite renewal readout."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import time

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()
import mpmath
import numpy as np
import scipy
import torch

from . import boundary_controls, cases, high_precision, operator, reference, rejections

HERE = Path(__file__).resolve().parent
P = json.loads((HERE / "PROTOCOL.json").read_text())
OUTPUTS = ("expected_count", "event_rate", "first_spike_probability")
REF_OUTPUTS = ("M", "j", "F1")
REF_GRADS = ("gradient", "j_gradient", "F1_gradient")
REF_ORDER = ("x", "mu", "sigma", "r", "T")


def safe(value):
    if isinstance(value, np.ndarray):
        return safe(value.tolist())
    if isinstance(value, np.generic):
        return safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_diagnostic": str(value)}
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    return value


def scaled_error(left, right):
    return abs(left-right) / max(1., abs(left), abs(right))


def instrument(counts):
    bindings = ((operator, "renewal", "torch_renewal"),
                (operator, "boundary_renewal", "boundary_renewal"),
                (operator, "invert_drift", "inverse"),
                (reference, "renewal", "reference_renewal"),
                (reference, "first_passage", "reference_first_passage"),
                (high_precision, "values", "mpmath_values"),
                (torch.autograd, "grad", "autograd"),
                (torch.special, "log_ndtr", "torch_log_ndtr"))
    originals = []
    def wrap(function, label):
        def counted(*args, **kwargs):
            counts[label+"_calls"] += 1
            answer = function(*args, **kwargs)
            counts[label+"_completed"] += 1
            return answer
        return counted
    for namespace, name, label in bindings:
        counts[label+"_calls"], counts[label+"_completed"] = 0, 0
        function = getattr(namespace, name)
        originals.append((namespace, name, function))
        setattr(namespace, name, wrap(function, label))
    def restore():
        for namespace, name, function in reversed(originals):
            setattr(namespace, name, function)
    return restore


def run_case(name, parameters, check):
    tensor = torch.tensor(parameters, dtype=torch.float64, requires_grad=True)
    output = operator.renewal(tensor)
    observed = {key: float(output[key].detach()) for key in OUTPUTS}
    gradients = {key: torch.autograd.grad(output[key], tensor, retain_graph=True)[0].tolist()
                 for key in OUTPUTS}
    ref = reference.renewal(*parameters)
    values = {key: ref[ref_key] for key, ref_key in zip(OUTPUTS, REF_OUTPUTS)}
    expected_gradients = {key: [ref[grad_key][p] for p in REF_ORDER]
                          for key, grad_key in zip(OUTPUTS, REF_GRADS)}
    probabilities = output["tail_count_probabilities"].detach().tolist()
    densities = output["arrival_densities"].detach().tolist()
    active = output["active_terms"].tolist()
    value_errors = {key: scaled_error(observed[key], values[key]) for key in OUTPUTS}
    gradient_errors = {key: max(scaled_error(a,b) for a,b in zip(gradients[key], expected_gradients[key]))
                       for key in OUTPUTS}
    tol = P["value_scaled_tolerance"]
    check("finite_forward", all(math.isfinite(x) for x in observed.values()), name)
    check("finite_BP", all(math.isfinite(x) for row in gradients.values() for x in row), name)
    cap = math.ceil(Fraction(parameters[4]) / Fraction(parameters[3]))
    check("expected_count_range", -tol <= observed["expected_count"] <= cap+tol, name)
    check("tail_probabilities_nonincreasing", all(a+tol >= b for a,b in zip(probabilities, probabilities[1:])), name)
    check("nonnegative_probability_and_flux_terms", min(probabilities+densities) >= -tol
          and max(probabilities) <= 1+tol, name)
    check("inactive_terms_zero", all(a or (p == 0 and f == 0) for a,p,f in zip(active, probabilities, densities)), name)
    check("last_term_identically_zero", probabilities[-1] == densities[-1] == 0., name)
    for key in OUTPUTS:
        check("independent_forward", value_errors[key] <= tol, name+":"+key)
        check("independent_BP", gradient_errors[key] <= P["derivative_scaled_tolerance"], name+":"+key)
    check("count_time_derivative_is_flux", scaled_error(gradients["expected_count"][4], observed["event_rate"]) <= P["derivative_scaled_tolerance"], name)
    check("count_drift_derivative_nonpositive", gradients["expected_count"][1] <= P["derivative_scaled_tolerance"], name)
    check("count_refractory_derivative_nonpositive", gradients["expected_count"][3] <= P["derivative_scaled_tolerance"], name)
    check("first_spike_has_no_refractory_derivative", gradients["first_spike_probability"][3] == 0., name)
    check("count_is_sum_of_tail_probabilities", scaled_error(observed["expected_count"], math.fsum(probabilities)) <= tol, name)
    return {"name": name, "parameters": parameters, "values": observed, "BP_gradients": gradients,
            "reference_values": values, "reference_gradients": expected_gradients,
            "value_scaled_errors": value_errors, "derivative_scaled_errors": gradient_errors,
            "tail_count_probabilities": probabilities, "arrival_densities": densities,
            "active_terms": sum(active), "reference_active_terms": ref["active_terms"],
            "residual_times": output["residual_times"].tolist(),
            "reference_tail_probabilities": [x["F"] for x in ref["terms"]],
            "reference_arrival_densities": [x["f"] for x in ref["terms"]],
            "count_upper_bound": cap}


def run_inverse(name, template_values, known_mu, check, counts):
    desired = list(template_values)
    desired[1] = known_mu
    target = float(reference.renewal(*desired)["M"])
    tensor = torch.tensor(template_values, dtype=torch.float64)
    original = tensor.clone()
    before_forward, before_backward = counts["torch_renewal_calls"], counts["autograd_calls"]
    result = operator.invert_drift(tensor, target, iterations=P["inverse_iterations"])
    forward_delta = counts["torch_renewal_calls"]-before_forward
    backward_delta = counts["autograd_calls"]-before_backward
    selected = list(template_values)
    selected[1] = result["mu"]
    independent_count = reference.renewal(*selected)["M"]
    check("inverse_known_drift", abs(result["mu"]-known_mu) <= P["inverse_drift_tolerance"], name)
    check("inverse_stored_count", scaled_error(result["achieved_count"], target) <= P["value_scaled_tolerance"], name)
    check("inverse_independent_count", scaled_error(independent_count, target) <= P["value_scaled_tolerance"], name)
    check("inverse_forward_budget", result["forward_evaluations"] <= P["inverse_iterations"]+3, name)
    check("inverse_actual_forward_accounting", forward_delta == result["forward_evaluations"] == len(result["evaluations"]), name)
    check("inverse_no_backward", backward_delta == 0, name)
    check("inverse_template_unchanged", bool(torch.equal(tensor, original)), name)
    return {"name": name, "template": template_values, "known_mu": known_mu,
            "independent_target": target, "independent_selected_count": independent_count,
            "actual_backward_delta": backward_delta, "result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("exclusive new output path required")
    torch.set_num_threads(1)
    names = ("operator.py", "reference.py", "cases.py", "high_precision.py",
             "boundary_controls.py", "rejections.py", "qualify.py", "README.md", "PROTOCOL.json")
    source = {name: (HERE/name).read_bytes() for name in names}
    counts = {"model_training_calls": 0, "optimizer_updates": 0,
              "checkpoint_reads": 0, "training_sample_reads": 0}
    checks, failures, rows, precision_rows, inverses, refused = [], [], [], [], [], []
    boundary_result = None
    current, restore = "source_identity", None
    def check(name, condition, detail=None):
        record = {"name": name, "passed": bool(condition), "detail": detail}
        checks.append(record)
        if not condition:
            failures.append(record)
    try:
        identity = all(hashlib.sha256(source[name]).hexdigest() == digest
                       for name,digest in P["source_sha256"].items())
        check("frozen_source_identity", identity)
        check("predeclared_protocol_frozen", P["frozen"] is True)
        if not identity or P["frozen"] is not True:
            raise ValueError("source/protocol not frozen; no numerical evaluation")
        check("predeclared_case_names", [x[0] for x in cases.CASES] == P["case_names"])
        check("predeclared_high_precision_names", list(cases.HIGH_PRECISION_CASES) == P["high_precision_cases"])
        check("predeclared_inverse_names", [x[0] for x in cases.INVERSE_CASES] == P["inverse_names"])
        restore = instrument(counts)
        for name, parameters in cases.CASES:
            current = name
            rows.append(run_case(name, parameters, check))
        current = "static_boundary_controls"
        boundary_result = boundary_controls.run(check, counts, P)
        by_name = {row["name"]: row for row in rows}
        for name in cases.HIGH_PRECISION_CASES:
            current = "high_precision:"+name
            row = by_name[name]
            low, high = [high_precision.values(row["parameters"], digits)
                         for digits in P["high_precision_digits"]]
            errors = {key: scaled_error(row["values"][key], high[key]) for key in OUTPUTS}
            for key in OUTPUTS:
                check("high_precision_forward", errors[key] <= P["value_scaled_tolerance"], name+":"+key)
            with localcontext() as context:
                context.prec = 120
                stability = max(abs(Decimal(low["decimal_values"][key])-Decimal(high["decimal_values"][key]))
                                /max(Decimal(1), abs(Decimal(high["decimal_values"][key])))
                                for key in OUTPUTS)
            check("high_precision_two_level_stability", stability <= Decimal(P["high_precision_stability_tolerance"]), name)
            precision_rows.append({"name": name, "levels": [low,high],
                                   "value_scaled_errors": errors, "stability_scaled": str(stability)})
        for name, template_values, known_mu in cases.INVERSE_CASES:
            current = name
            inverses.append(run_inverse(name, template_values, known_mu, check, counts))
        bad = rejections.controls()
        check("predeclared_rejection_names", [x[0] for x in bad] == P["rejection_names"])
        for name, callback in bad:
            current = "reject:"+name
            try:
                callback()
            except ValueError as error:
                refused.append({"name": name, "reason": str(error)})
                check("reject_invalid_input", True, name)
            else:
                check("reject_invalid_input", False, name)
        for name, expected in P["expected_execution_counts"].items():
            check("actual_predeclared_entry_count", counts[name] == expected, name)
        inverse_evaluations = sum(row["result"]["forward_evaluations"] for row in inverses)
        check("total_forward_attempts", counts["torch_renewal_calls"] == 50+inverse_evaluations)
        check("total_forward_completions", counts["torch_renewal_completed"] == 27+inverse_evaluations)
        check("normal_tail_entry_attempts", counts["torch_log_ndtr_calls"] == counts["torch_renewal_completed"])
        check("normal_tail_entry_completions", counts["torch_log_ndtr_completed"] == counts["torch_renewal_completed"])
    except Exception as error:
        check("qualification_exception", False, {"stage": current,
              "type": type(error).__name__, "message": str(error)})
    finally:
        if restore is not None:
            restore()
    check("source_bytes_unchanged", all((HERE/name).read_bytes() == data for name,data in source.items()))
    check("predeclared_check_count", len(checks)+1 == P["expected_total_checks"])
    result = {"schema": "hepta.hcsn.renewal-boundary-result.v1", "all_passed": not failures,
              "checks": len(checks), "failures": failures, "check_records": checks,
              "cases": rows, "high_precision": precision_rows,
              "boundary_controls": boundary_result,
              "inverse_controls": inverses, "rejections": refused,
              "execution_counts": counts, "protocol": P,
              "source_sha256": {name: hashlib.sha256(raw).hexdigest() for name,raw in source.items()},
              "environment": {"python": platform.python_version(), "platform": platform.platform(),
                              "numpy": np.__version__, "scipy": scipy.__version__,
                              "mpmath": mpmath.__version__, "torch": torch.__version__,
                              "device": "cpu", "dtype": "float64", "torch_threads": torch.get_num_threads()},
              "cost": {"wall_seconds_before_result_write": time.perf_counter()-BOOT_WALL,
                       "cpu_seconds_before_result_write": time.process_time()-BOOT_CPU,
                       "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                       "native_internal_kernels_and_scalar_operations_not_separately_instrumented": True},
              "scope": P["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(safe(result), handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_passed": not failures, "checks": len(checks),
                      "failure_count": len(failures), "execution_counts": counts}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
