"""One bounded fixed-case roundtrip of the original controlled-belief Cell.

Prepared source only. No automatic retries, simulation, old suites or model
weights. The original forward source, gates and tolerances remain unchanged.
"""
from dataclasses import asdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import traceback

PINS = {
    "forward_model.py": (7297, "d2830e4b21420b3f432e9ecfe3baa4715f9458d6619b33c1c87b5802ea91cdab"),
    "inverse.py": (3968, "c92ef97966bf83d099e194b4f5ae1820fd05c93c3c7bc19a012a9da362b3be73"),
}
TOLERANCE = 1e-9
MAX_STDOUT_BYTES = 262144
HERE = Path(__file__).resolve().parent
REPORT = {
    "schema": "hepta.controlled-belief.fixed-roundtrip.v1",
    "status": "started", "cases": [], "cross_case_errors": [],
    "checks_attempted": 0, "checks_passed": 0,
    "calls": {name: {"attempted": 0, "returned": 0}
              for name in ("compile", "Parameters", "solve", "evaluate")},
    "original_forward_pipelines_started": 0,
    "original_forward_pipelines_completed": 0,
    "unexpected_errors": [], "roundtrip_tolerance": TOLERANCE,
    "stochastic_paths": 0, "weight_or_checkpoint_reads": 0,
    "old_suite_calls": 0, "automatic_retries": 0,
}


def check(condition, label):
    REPORT["checks_attempted"] += 1
    if not condition:
        raise AssertionError(label)
    REPORT["checks_passed"] += 1


def error_record(error):
    return dict(type=type(error).__name__, message=str(error),
                traceback=traceback.format_exc())


def safe_json(value):
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite_float": value.hex()}
    if type(value) is dict:
        return {key: safe_json(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [safe_json(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    return {"unsupported_return_type": type(value).__name__}


def all_finite(value):
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is dict:
        return all(all_finite(item) for item in value.values())
    if type(value) in (list, tuple):
        return all(all_finite(item) for item in value)
    return value is None or type(value) in (str, int, bool)


def source_pins():
    records = []
    for name, (size, expected) in PINS.items():
        row = dict(file=name, expected_bytes=size, expected_sha256=expected)
        try:
            with (HERE / name).open("rb") as stream:
                data = stream.read(size + 1)
                row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                           hash_scope="bytes_returned_by_bounded_read")
            row["matched"] = len(data) == size and row["sha256"] == expected
        except BaseException as error:
            row.update(matched=False, error=error_record(error))
        records.append(row)
    return records


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    if spec is None or spec.loader is None:
        raise ImportError("fixed module loader unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def invoke(name, operation, record, convert=None):
    record["current_stage"] = name
    REPORT["calls"][name]["attempted"] += 1
    value = operation()
    REPORT["calls"][name]["returned"] += 1
    record[name] = convert(value) if convert else value
    check(all_finite(record[name]), name + " returned a nonfinite/unsupported field")
    return value


def close(record, label, actual, expected):
    check(type(actual) in (int, float) and type(expected) in (int, float),
          label + " scalar type")
    check(math.isfinite(actual) and math.isfinite(expected), label + " finite")
    difference = abs(actual - expected)
    bound = TOLERANCE * max(1.0, abs(expected))
    record["errors"].append(dict(
        field=label, actual=actual, expected=expected, absolute_error=difference,
        relative_error=None if expected == 0 else difference / abs(expected),
        tolerance=bound, passed=difference <= bound))
    check(difference <= bound, label + " exceeds fixed roundtrip tolerance")


def inputs(**changes):
    result = dict(mu=0.5, sigma=1.0, c=0.0, prior=0.5,
                  target_confidence=0.75, target_expected_seconds=1.0,
                  u_min=0.0, u_max=4.0)
    result.update(changes)
    return result

def positive(name, args, inverse, forward):
    record = dict(name=name, kind="positive", inputs=args, errors=[],
                  status="started")
    REPORT["cases"].append(record)
    try:
        candidate = invoke("compile", lambda: inverse.compile_interior(**args), record)
        params = candidate["parameters"]
        check(set(params) == {"mu", "sigma", "c", "eta", "r", "u_min", "u_max"},
              "complete original Parameters roster")
        check(all(type(value) is float for value in params.values()),
              "compiled parameter types")
        for field in ("mu", "sigma", "c", "u_min", "u_max"):
            check(params[field] == args[field], "fixed input changed: " + field)
        check(params["eta"] > 0 and params["r"] > 0, "positive compiled costs")
        REPORT["original_forward_pipelines_started"] += 1
        parameters = invoke("Parameters", lambda: forward.Parameters(**params),
                            record, asdict)
        check(record["Parameters"] == params, "Parameters changed fields")
        plan = invoke("solve", lambda: forward.BeliefPlan.solve(parameters),
                      record, asdict)
        observed = invoke("evaluate", lambda: plan.evaluate(args["prior"]), record)
        REPORT["original_forward_pipelines_completed"] += 1
        predicted = candidate["predicted"]
        check(observed["action"] == "observe", "must remain in continuation")
        check(observed["qualification"] == "binary64_research",
              "original numeric scope changed")
        check(args["u_min"] < plan.rate < args["u_max"], "non-interior forward rate")
        check(plan.threshold_residual <= 1e-9, "original threshold gate")
        check(record["solve"]["parameters"] == params, "plan parameter identity")
        close(record, "upper_target", plan.upper, args["target_confidence"])
        close(record, "lower_target", plan.lower, 1.0 - args["target_confidence"])
        close(record, "rate", plan.rate, predicted["rate"])
        close(record, "information_cost", plan.information_cost,
              predicted["information_cost"])
        close(record, "k_squared", plan.k_squared, 1.0)
        close(record, "alpha", plan.alpha, 2.0 * plan.information_cost)
        close(record, "success_probability", observed["success_probability"],
              args["target_confidence"])
        close(record, "expected_seconds", observed["expected_time"],
              args["target_expected_seconds"])
        for field in ("expected_effort", "expected_cost", "value"):
            close(record, field, observed[field], predicted[field])
        close(record, "evaluate_rate", observed["rate"], plan.rate)
        effort, elapsed = observed["expected_effort"], observed["expected_time"]
        close(record, "time_cost", observed["time_cost"], params["eta"] * elapsed)
        close(record, "linear_cost", observed["linear_cost"], params["c"] * effort)
        close(record, "quadratic_cost", observed["quadratic_cost"],
              0.5 * params["r"] * plan.rate * effort)
        close(record, "cost_sum", observed["expected_cost"], math.fsum(
            (observed["time_cost"], observed["linear_cost"], observed["quadratic_cost"])))
        close(record, "cost_per_effort", plan.information_cost,
              params["eta"] / plan.rate + params["c"] + 0.5 * params["r"] * plan.rate)
        close(record, "value_identity", observed["value"],
              plan.upper - observed["expected_cost"])
        record["status"] = "passed"
    except Exception as error:
        record.update(status="failed", error=error_record(error))
    return record


def negative(name, args, inverse):
    record = dict(name=name, kind="expected_rejection", inputs=args,
                  expected_error="ValueError", status="started")
    REPORT["cases"].append(record)
    try:
        invoke("compile", lambda: inverse.compile_interior(**args), record)
    except ValueError as error:
        record.update(status="passed", rejection=error_record(error))
    except Exception as error:
        record.update(status="failed", error=error_record(error))
    else:
        record.update(status="failed", error=dict(type="ExpectedRejectionMissing",
                                                  message="compiler returned"))
    return record


def cross_cases(records):
    row = dict(name="predeclared_cross_case_relations", errors=[], status="started")
    REPORT["cross_case_errors"].append(row)
    if any(record["status"] != "passed" for record in records):
        row.update(status="not_checked", reason="a positive case failed")
        return
    try:
        a, b, c, d = records
        close(row, "eta_B_half_A", b["Parameters"]["eta"], a["Parameters"]["eta"] / 2.0)
        close(row, "r_B_twice_A", b["Parameters"]["r"], 2.0 * a["Parameters"]["r"])
        for field in ("eta", "r"):
            close(row, "symmetric_" + field, c["Parameters"][field], d["Parameters"][field])
        for field in ("rate", "expected_time", "expected_effort", "expected_cost", "value"):
            close(row, "symmetric_" + field, c["evaluate"][field], d["evaluate"][field])
        row["status"] = "passed"
    except Exception as error:
        row.update(status="failed", error=error_record(error))

def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    try:
        REPORT["source_before"] = source_pins()
        check(all(row["matched"] for row in REPORT["source_before"]),
              "fixed source identity before import")
        inverse = load_module("fixed_controlled_belief_inverse", "inverse.py")
        forward = load_module("fixed_controlled_belief_forward", "forward_model.py")
        REPORT["runtime"] = dict(
            python=sys.version, platform=sys.platform,
            scipy=getattr(sys.modules.get("scipy"), "__version__", None),
            numpy=getattr(sys.modules.get("numpy"), "__version__", None))
        positives = (
            ("A", inputs()),
            ("B", inputs(target_expected_seconds=2.0)),
            ("C", inputs(c=0.03125, prior=0.375, u_min=0.125, u_max=2.0)),
            ("D", inputs(c=0.03125, prior=0.625, u_min=0.125, u_max=2.0)),
        )
        records = [positive(name, args, inverse, forward) for name, args in positives]
        negatives = (
            ("fixed_cost_exceeds_boundary_cost", inputs(c=1.0)),
            ("duration_requires_excess_rate", inputs(target_expected_seconds=0.0625)),
            ("prior_on_stopping_boundary", inputs(prior=0.75)),
            ("zero_signal_outside_inverse_domain", inputs(mu=0.0)),
        )
        for name, args in negatives:
            negative(name, args, inverse)
        cross_cases(records)
        check(len(REPORT["cases"]) == 8, "exactly eight predeclared cases")
        check(all(row["status"] == "passed" for row in REPORT["cases"]),
              "all positive and expected-rejection cases")
        check(REPORT["cross_case_errors"][0]["status"] == "passed",
              "predeclared cross-case relations")
        for name in ("compile", "Parameters", "solve", "evaluate"):
            check(REPORT["calls"][name]["attempted"] == (8 if name == "compile" else 4),
                  name + " exact attempt count")
            check(REPORT["calls"][name]["returned"] == 4, name + " exact return count")
        check(REPORT["original_forward_pipelines_started"] == 4
              and REPORT["original_forward_pipelines_completed"] == 4,
              "four complete original forward pipelines")
        REPORT["status"] = "passed"
    except BaseException as error:
        REPORT["unexpected_errors"].append(error_record(error))
        REPORT["status"] = "failed"
    finally:
        REPORT["source_after"] = source_pins()
        if not all(row["matched"] for row in REPORT["source_after"]):
            REPORT["status"] = "failed"
        REPORT["wall_to_final_serialization_seconds"] = time.monotonic() - started_wall
        REPORT["cpu_to_final_serialization_seconds"] = time.process_time() - started_cpu
        REPORT["whole_process_resources"] = "provided separately by the caller"
        wire = json.dumps(safe_json(REPORT), sort_keys=True, allow_nan=False) + "\n"
        if len(wire.encode("utf-8")) > MAX_STDOUT_BYTES:
            fallback = dict(schema=REPORT["schema"], status="failed",
                            error_type="OutputLimitExceeded",
                            calls=REPORT["calls"], complete_records_retained=False)
            sys.stdout.write(json.dumps(fallback, sort_keys=True) + "\n")
            sys.stdout.flush()
            return 1
        sys.stdout.write(wire)
        sys.stdout.flush()
    return 0 if REPORT["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
