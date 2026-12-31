"""Frozen cloud qualification. This module imports no science before preflight."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import time
import traceback
from fractions import Fraction as F

OUTPUT_LIMIT = 8*1024*1024
MOMENTS = ("mean", "second", "variance", "F")


def packed(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if hasattr(value, "lo") and hasattr(value, "hi"):
        return {"lo": packed(value.lo), "hi": packed(value.hi)}
    if hasattr(value, "__dataclass_fields__"):
        return {name: packed(getattr(value, name)) for name in value.__dataclass_fields__}
    if isinstance(value, dict):
        return {str(key): packed(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [packed(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def preflight():
    root = Path(__file__).resolve().parents[3]
    directory = Path(__file__).resolve().parent
    manifest_path = directory/"SOURCE_FREEZE.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("frozen") is not True or not manifest.get("review_id"):
        raise RuntimeError("source and protocol must be independently reviewed and frozen")
    for name, expected in manifest["files"].items():
        candidate = (root/name).resolve()
        if not candidate.is_relative_to(root):
            raise ValueError("freeze path escapes repository")
        raw = candidate.read_bytes()
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise RuntimeError("source freeze mismatch: "+name)
    protocol = json.loads((directory/"PROTOCOL.json").read_text())
    if protocol["scientific_execution"] != "requires_SOURCE_FREEZE_and_provider_execution_receipt":
        raise RuntimeError("invalid execution contract")
    return {"manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "review_id": manifest["review_id"], "files_verified": len(manifest["files"])}


class BudgetExpired(RuntimeError):
    pass


class Recorder:
    def __init__(self, directory, context, binding):
        directory.mkdir(parents=True, exist_ok=False)
        self.directory = directory
        self.started_wall, self.started_cpu = time.monotonic(), time.process_time()
        self.counters, self.gates, self.cases = {}, [], []
        self.report = {"schema": "hcsn_joint9_qualification_v1", "status": "running",
                       "declared_execution_context": context, "source_binding": binding,
                       "native_hia_executed": False, "counters": self.counters,
                       "gates": self.gates, "cases": self.cases,
                       "scope": "new nine-state H=0 constant-input CTMC; no checkpoint gain"}
        self.journal = (directory/"events.jsonl").open("x", encoding="utf-8")
        self.event("started", {"binding": binding})

    def event(self, name, data=None):
        row = {"event": name, "wall_seconds": time.monotonic()-self.started_wall,
               "cpu_seconds": time.process_time()-self.started_cpu, "counters": dict(self.counters),
               "data": data}
        text = json.dumps(packed(row), sort_keys=True, allow_nan=False)+"\n"
        self.journal.write(text)
        self.journal.flush()
        os.fsync(self.journal.fileno())

    def check(self, name, condition, detail=None):
        self.gates.append({"name": name, "passed": bool(condition), "detail": detail})

    def save(self):
        self.report["wall_seconds"] = time.monotonic()-self.started_wall
        self.report["cpu_seconds"] = time.process_time()-self.started_cpu
        self.report["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        data = json.dumps(packed(self.report), indent=2, sort_keys=True, allow_nan=False).encode()
        if len(data)+(self.directory/"events.jsonl").stat().st_size > OUTPUT_LIMIT:
            raise RuntimeError("predeclared 8 MiB output budget exceeded")
        temporary = self.directory/"report.pending.json"
        with temporary.open("wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(self.directory/"report.json")


def contains(interval, value):
    value = F(value)
    return interval.lo <= value <= interval.hi


def absolute_lower(interval):
    return F() if interval.lo <= 0 <= interval.hi else min(abs(interval.lo), abs(interval.hi))


def compare_references(recorder, case, distribution, values, scipy, high):
    name = case["name"]
    tolerance = F(1, 50_000_000_000)
    width_limit = F(1, 10**40)
    recorder.check(name+".probability_mass", contains(sum(distribution.p), 1))
    recorder.check(name+".probability_bounds", all(0 <= x.lo <= x.hi <= 1 for x in distribution.p))
    recorder.check(name+".probability_width", max(x.width for x in distribution.p) <= width_limit)
    recorder.check(name+".response_width", max(x.width for row in distribution.dp for x in row) <= width_limit)
    recorder.check(name+".scipy_probability", max(abs(x.midpoint-F(y)) for x, y in zip(distribution.p, scipy["p"])) <= tolerance)
    recorder.check(name+".mp_probability_containment", all(contains(x, y) for x, y in zip(distribution.p, high["p"])))
    for coordinate, row in enumerate(distribution.dp):
        recorder.check(name+f".response_mass.{coordinate}", contains(sum(row), 0))
        recorder.check(name+f".scipy_response.{coordinate}",
                       max(abs(x.midpoint-F(y)) for x, y in zip(row, scipy["dp"][coordinate])) <= tolerance)
    for coordinate, row in high["dp"].items():
        recorder.check(name+f".mp_response_containment.{coordinate}",
                       all(contains(x, y) for x, y in zip(distribution.dp[coordinate], row)))
    for payoff_name, response in values.items():
        numeric, precise = scipy["moments"][payoff_name], high["moments"][payoff_name]
        for quantity in MOMENTS:
            prefix = name+"."+payoff_name+"."+quantity
            recorder.check(prefix+".scipy", abs(response[quantity].midpoint-F(numeric[quantity])) <= tolerance)
            recorder.check(prefix+".mp_containment", contains(response[quantity], precise[quantity]))
            for coordinate, derivative in enumerate(response["derivatives"]):
                recorder.check(prefix+f".scipy_derivative.{coordinate}",
                               abs(derivative[quantity].midpoint-F(numeric["derivatives"][coordinate][quantity])) <= tolerance)
            for coordinate, derivative in precise["derivatives"].items():
                recorder.check(prefix+f".mp_derivative_containment.{coordinate}",
                               contains(response["derivatives"][coordinate][quantity], derivative[quantity]))


def qualify_case(recorder, case, payoffs):
    from .model import build
    from .solver import propagate, moments, product_of_marginals, product_distance
    from .reference import scipy_reference, mpmath_reference
    from .editing import propose

    counters = recorder.counters
    recorder.event("case_started", {"name": case["name"]})
    generator = build(case["weights"], counters=counters)
    distribution = propagate(generator, case["initial"], case["time"], counters=counters)
    responses = {name: moments(distribution, y, counters=counters) for name, y in payoffs.items()}
    recorder.event("strict_case_complete", {"name": case["name"]})
    scipy = scipy_reference(case, payoffs, counters=counters)
    high = mpmath_reference(case, payoffs, counters=counters)
    compare_references(recorder, case, distribution, responses, scipy, high)
    name = case["name"]
    product = product_of_marginals(distribution)
    product_values = {key: moments(product, y, counters=counters) for key, y in payoffs.items()}
    distance = product_distance(distribution)
    recorder.check(name+".generator_mass", all(contains(sum(row), 0) for row in generator.q))
    recorder.check(name+".generator_nonnegative_offdiagonal",
                   all(x.lo >= 0 for i, row in enumerate(generator.q) for j, x in enumerate(row) if i != j))
    if name == "independent_product":
        recorder.check(name+".factorization", distance.hi <= F(1, 10**40))
    else:
        recorder.check(name+".nonfactorization", distance.lo > F(1, 10**12))
    mean_delta = responses["call_average"]["mean"]-product_values["call_average"]["mean"]
    recorder.check(name+".additive_mean_identity", contains(mean_delta, 0) and mean_delta.width < F(1, 10**40))
    deltas = {key: {quantity: responses[key][quantity]-product_values[key][quantity]
                    for quantity in MOMENTS} for key in payoffs}
    if name == "correlated_initial_independent_rates":
        for quantity in ("variance", "F"):
            recorder.check(name+".correlation_changes_"+quantity,
                           absolute_lower(deltas["call_average"][quantity]) > F(1, 10**12))
    for constant in ("zero", "one"):
        response = responses[constant]
        value = F(constant == "one")
        recorder.check(name+"."+constant+".constant_moments",
                       response["mean"].lo == response["mean"].hi == value
                       and response["variance"].lo == response["variance"].hi == 0)
        recorder.check(name+"."+constant+".zero_responses",
                       all(x.lo == x.hi == 0 for d in response["derivatives"] for x in d.values()))
        proposal = propose(generator, case["time"], response, counters=counters)
        recorder.check(name+"."+constant+".no_change", proposal["status"] == "no_change")
    recorder.cases.append({"specification": case, "distribution": distribution,
                           "moments": responses, "product_moments": product_values,
                           "joint_minus_product": deltas, "total_variation_from_product": distance,
                           "scipy": scipy, "mpmath": high})
    recorder.event("case_completed", {"name": name})
    recorder.save()
    return generator, distribution, responses


def qualify_edit(recorder, case, generator, responses, values):
    from .model import build
    from .solver import propagate, moments
    from .reference import scipy_reference, mpmath_reference
    from .editing import propose

    base = responses["call_average"]
    proposal = propose(generator, case["time"], base, counters=recorder.counters)
    recorder.report["finite_edit"] = {"proposal": proposal}
    recorder.check("edit.accepted_on_predeclared_case", proposal["status"] == "accepted")
    if proposal["status"] != "accepted":
        return
    selected = proposal["selected"]
    edited_case = dict(case, name="edited_inherited_coupling", weights=selected["weights"])
    changed_generator = build(selected["weights"], counters=recorder.counters)
    distribution = propagate(changed_generator, case["initial"], case["time"], counters=recorder.counters)
    changed = moments(distribution, values["call_average"], counters=recorder.counters)
    delta = changed["F"]-base["F"]
    scipy = scipy_reference(edited_case, {"call_average": values["call_average"]}, coordinates=(), counters=recorder.counters)
    high = mpmath_reference(edited_case, {"call_average": values["call_average"]}, coordinates=(), counters=recorder.counters)
    previous_high = next(row["mpmath"] for row in recorder.cases if row["specification"]["name"] == case["name"])
    high_gain = F(high["moments"]["call_average"]["F"])-F(previous_high["moments"]["call_average"]["F"])
    recorder.check("edit.positive_theorem_bound", selected["F_gain_lower"] > 0)
    recorder.check("edit.positive_independent_endpoint_enclosure", delta.lo > 0)
    recorder.check("edit.endpoint_compatible_with_theorem", delta.hi >= selected["F_gain_lower"])
    recorder.check("edit.mp_gain_above_bound_diagnostic", high_gain >= selected["F_gain_lower"])
    recorder.check("edit.mp_gain_containment", contains(delta, high_gain))
    recorder.check("edit.scipy_endpoint", abs(changed["F"].midpoint-F(scipy["moments"]["call_average"]["F"])) < F(1, 50_000_000_000))
    recorder.report["finite_edit"].update({"changed": changed, "delta_F": delta,
                                          "mpmath_gain_diagnostic": high_gain,
                                          "scipy": scipy, "mpmath": high})
    recorder.event("finite_edit_completed", {"coordinate": selected["coordinate"]})


def qualify_integer_control(recorder, case, generator, strict_distribution, strict, values):
    from .fixed_point import flow, bounded_moments, python_step, python_dot

    result = flow(generator, case["initial"], case["time"], python_step, counters=recorder.counters)
    recorder.check("integer_control.distribution.contains_strict_intervals",
                   all(x.lo <= y.lo <= y.hi <= x.hi for x, y in zip(result["distribution"].p, strict_distribution.p)))
    responses = {name: bounded_moments(result, y, python_dot, counters=recorder.counters)
                 for name, y in values.items()}
    for name, response in responses.items():
        for quantity in MOMENTS:
            reference = strict[name][quantity]
            recorder.check("integer_control."+name+"."+quantity+".contains_strict_interval",
                           response[quantity].lo <= reference.lo <= reference.hi <= response[quantity].hi)
    recorder.report["integer_control"] = {
        "backend": "Python arbitrary-precision integers; not native HIA",
        "distribution": result["distribution"], "moments": responses,
        "kernel": result["kernel"], "initial_l1_error": result["initial_l1_error"],
        "finite_flow_l1_error": result["finite_flow_l1_error"], "tail": result["tail"],
        "retained_history_vectors": len(result["history"])}
    recorder.event("integer_control_completed")


def qualify_rejections(recorder, case, generator, distribution, responses):
    from .solver import moments, product_of_marginals
    from .editing import propose, candidate_weights
    from .fixed_point import flow, python_step

    def rejects(name, callback, exception):
        try:
            callback()
        except exception:
            recorder.check(name, True)
        else:
            recorder.check(name, False)
    values = responses["call_average"]["origin"]["payoff"]
    product_response = moments(product_of_marginals(distribution), values, counters=recorder.counters)
    rejects("negative_control.reject_product_response", lambda: propose(
        generator, case["time"], product_response, counters=recorder.counters), ValueError)
    rejects("negative_control.reject_wrong_duration", lambda: propose(
        generator, case["time"]/2, responses["call_average"], counters=recorder.counters), ValueError)
    boundary = (F(1, 2**127+1),)*8
    domain_rejections = [candidate_weights(boundary, k, F(1, 2**31), counters=recorder.counters) for k in range(8)]
    recorder.check("negative_control.reject_rational_profile_escape",
                   all(row["status"] == "profile_rejected" for row in domain_rejections))
    recorder.report["rational_profile_negative_control"] = domain_rejections
    def damaged_step(probability, matrix):
        result = python_step(probability, matrix)
        rounded = list(result["rounded"])
        rounded[0] += 1
        return dict(result, rounded=tuple(rounded))
    rejects("negative_control.reject_wrong_integer_backend", lambda: flow(
        generator, case["initial"], case["time"], damaged_step, counters=recorder.counters), ArithmeticError)
    recorder.event("negative_controls_completed")


def execute(recorder):
    import importlib.metadata
    from .cases import specifications, payoffs

    recorder.report["environment"] = {"python": platform.python_version(), "platform": platform.platform(),
                                       "thread_environment": {name: os.environ.get(name) for name in
                                                              ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
                                       "packages": {name: importlib.metadata.version(name)
                                                    for name in ("numpy", "scipy", "mpmath")}}
    cases, values = specifications(), payoffs()
    canonical = None
    for case in cases:
        outcome = qualify_case(recorder, case, values)
        if case["name"] == "inherited_instantaneous_coupling":
            canonical = (case,)+outcome
    case, generator, distribution, responses = canonical
    qualify_edit(recorder, case, generator, responses, values)
    qualify_integer_control(recorder, case, generator, distribution, responses, values)
    qualify_rejections(recorder, case, generator, distribution, responses)
    recorder.report["status"] = "passed" if all(row["passed"] for row in recorder.gates) else "failed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execution-context", choices=("heptaruntime-colab", "heptaruntime-kaggle", "github-actions-fallback"), required=True)
    arguments = parser.parse_args()
    started = time.monotonic()
    binding = preflight()
    binding["preflight_wall_seconds"] = time.monotonic()-started
    recorder = Recorder(arguments.output, arguments.execution_context, binding)
    def expired(_number, _frame):
        raise BudgetExpired("predeclared 540 s qualification wall budget exhausted")
    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 540)
    try:
        execute(recorder)
    except Exception as exception:
        recorder.report["status"] = "error"
        recorder.report["error"] = {"type": type(exception).__name__, "message": str(exception),
                                     "traceback": traceback.format_exc()}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        recorder.event("finished", {"status": recorder.report["status"]})
        recorder.save()
        recorder.journal.close()
    passed = sum(row["passed"] for row in recorder.gates)
    print(json.dumps({"status": recorder.report["status"], "gates_passed": passed,
                      "gates_total": len(recorder.gates), "native_hia_executed": False}))
    return 0 if recorder.report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
