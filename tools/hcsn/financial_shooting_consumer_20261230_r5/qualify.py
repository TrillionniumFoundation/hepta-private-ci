"""One controlled fixed FIELD solve, two exact queries and one admitted reset."""
import argparse
import hashlib
import json
import math
import numbers
import os
import resource
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path

from . import financial_consumer as consumer
from ..continuous_feedback_shooting_20261230_r5 import core

REQUEST_ID = "hcsn-financial-shooting-reset-20261230-v1"
DIRECTORY = "tools/hcsn/financial_shooting_consumer_20261230_r5"
CORE_PATH = "tools/hcsn/continuous_feedback_shooting_20261230_r5/core.py"
INPUT_FIELD = "inputs/FIELD.json"
INPUT_RESULTS = "inputs/FINANCIAL_RESULTS.json"
CONTROL_COUNT = 22
TOTAL_CHECKS = 10


def serial(value):
    if type(value) is F:
        return str(value)
    if hasattr(value, "items"):
        return {str(k): serial(v) for k, v in value.items() if k != "budget"}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def save(path, data):
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(serial(data), handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    temporary.replace(path)


def failed_consumer_locals(error):
    """Retain selected actual partial arithmetic on a failed main call."""
    def safe(value):
        if type(value) is float:
            return {"binary64_hex": value.hex(), "finite": math.isfinite(value)}
        if type(value) is F:
            return str(value)
        if value is None or type(value) in (str, int, bool):
            return value
        if hasattr(value, "items"):
            return {str(k): safe(v) for k, v in value.items() if k != "budget"}
        if type(value) in (tuple, list):
            return [safe(v) for v in value]
        return {"type": type(value).__name__}
    selected = {"result", "initial", "reset", "probability", "derivatives", "discount",
                "arithmetic", "finite", "half", "errors", "enclosure", "output",
                "trace", "exact_output", "A", "B", "DA", "DB", "r", "R", "delta",
                "squared", "rB", "rA", "a_numerator", "h_numerator", "actual",
                "actual_error", "term", "total", "upper", "stored_h"}
    rows, frame = [], error.__traceback__
    while frame is not None:
        code = frame.tb_frame.f_code
        if Path(code.co_filename).resolve() == Path(consumer.__file__).resolve():
            rows.append({"function": code.co_name, "line": frame.tb_lineno,
                         "locals": {k: safe(v) for k, v in frame.tb_frame.f_locals.items()
                                    if k in selected}})
        frame = frame.tb_next
    return rows


def limits():
    if sys.platform != "linux":
        raise RuntimeError("Linux resource accounting required")
    cpus = sorted(os.sched_getaffinity(0))
    if not cpus:
        raise RuntimeError("No available CPU")
    os.sched_setaffinity(0, {cpus[0]})
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (200, 210))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*1024**2, 64*1024**2))
    consumer.binary64_environment()
    return {"affinity": sorted(os.sched_getaffinity(0)),
            "RLIMIT_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "RLIMIT_FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        parser.error("Complete source commit required")
    root, output = args.root.resolve(), Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"schema": "hepta.hcsn.fixed-financial-shooting-reset.v1",
              "request_id": REQUEST_ID, "execution_id": str(uuid.uuid4()),
              "utc": datetime.now(timezone.utc).isoformat(),
              "source_commit": args.source_commit,
              "execution_provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
              "status": "started", "accepted": False, "checks": [], "controls": [],
              "query_provenance": "same controlled solve; invalid controls are explicitly synthetic",
              "scientific_financial_calls": 0, "reference_calls": 0,
              "training_calls": 0, "monte_carlo_paths": 0,
              "field_lift_attempts": 0, "field_lifts_completed": 0,
              "solve_attempts": 0, "solves_completed": 0,
              "query_attempts": 0, "queries_completed": 0,
              "main_reset_attempts": 0, "main_resets_completed": 0,
              "synthetic_reset_rejection_attempts": 0,
              "exp_attempts": 0, "exp_completed": 0}
    budget, solution, field = None, None, None
    original_exp = math.exp
    def event(kind, data):
        with (output/"CALLS.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"kind": kind, "data": serial(data)}, allow_nan=False)+"\n")
    def step(kind, data):
        if kind in ("step_started", "step_completed", "run_failed"):
            with (output/"STEPS.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"kind": kind, "data": serial(data)}, allow_nan=False)+"\n")
        save(output/"CURRENT_STEP.json", {"kind": kind, "data": data})
    def recorded_exp(value):
        result["exp_attempts"] += 1
        identity = {"index": result["exp_attempts"], "argument": value, "hex": value.hex()}
        event("exp_started", identity)
        if result["exp_attempts"] != 1:
            raise RuntimeError("Only one actual exponential is admitted")
        try:
            answer = original_exp(value)
        except BaseException as error:
            event("exp_failed", {**identity, "error": type(error).__name__, "message": str(error)})
            raise
        result["exp_completed"] += 1
        event("exp_completed", {**identity, "value": answer, "hex": answer.hex()})
        return answer
    def control(name, operation, expected, descriptor):
        entry = {"name": name, "status": "started", "synthetic": True,
                 "not_a_core_query": True, "input_change": descriptor, "passed": False}
        result["controls"].append(entry)
        before = {"solve": result["solve_attempts"], "query": result["query_attempts"],
                  "exp": result["exp_attempts"], "budget": dict(budget.counts)}
        event("control_started", entry)
        try:
            answer = operation()
        except (ValueError, TypeError, AttributeError, OverflowError) as error:
            entry.update(status="rejected_exception", exception=type(error).__name__,
                         message=str(error), passed=expected == "exception")
        except BaseException as error:
            entry.update(status="unexpected_exception", exception=type(error).__name__,
                         message=str(error), passed=False)
            event("control_failed", entry)
            raise
        else:
            if expected == "rejected_record":
                entry.update(status="returned", returned=answer,
                             passed=answer["accepted"] is False
                             and answer["status"] == "rejected"
                             and answer["discount_exp_calls"] == 0
                             and "binary64" not in answer)
            else:
                entry.update(status="unexpected_return", passed=False)
        after = {"solve": result["solve_attempts"], "query": result["query_attempts"],
                 "exp": result["exp_attempts"], "budget": dict(budget.counts)}
        entry.update(before=before, after=after, no_extra_science=before == after)
        entry["passed"] = entry["passed"] and entry["no_extra_science"]
        event("control_completed", entry)

    try:
        result["resource_limits"] = limits()
        result["versions"] = {"python": sys.version, "numeric_dependencies": "standard library only"}
        math.exp = recorded_exp
        budget = core.Budget(seconds=180, record_hook=step)
        raw_field = (root/INPUT_FIELD).read_bytes()
        raw_results = (root/INPUT_RESULTS).read_bytes()
        raw_core = (root/CORE_PATH).read_bytes()
        input_identity = {"field": {"bytes": len(raw_field), "sha256": hashlib.sha256(raw_field).hexdigest()},
                          "financial_results": {"bytes": len(raw_results), "sha256": hashlib.sha256(raw_results).hexdigest()},
                          "core": {"bytes": len(raw_core), "sha256": hashlib.sha256(raw_core).hexdigest()}}
        result["input_identity"] = input_identity
        save(output/"INPUT_IDENTITY.json", input_identity)
        result["field_lift_attempts"] += 1
        event("field_lift_started", input_identity)
        field = consumer.FixedField(raw_field, raw_results, raw_core)
        result["field_lifts_completed"] += 1
        result["field"] = {"identity": field.identity, "counts": field.counts,
                           "substeps": field.substeps, "field_error": field.field_error,
                           "real_polynomial_error": field.real_polynomial_error}
        save(output/"LIFTED_FIELD.json", {**result["field"], "pieces": field.pieces,
                                        "patch_errors": field.patch_errors})
        event("field_lift_completed", result["field"])
        result["solve_attempts"] += 1
        event("solve_started", {"field_identity": field.identity, "substeps": field.substeps,
                                "field_error": field.field_error})
        solution = core.solve(field.pieces, field.field_error, budget)
        result["solution"] = solution
        result["solves_completed"] += 1
        event("solve_completed", {"counts": budget.counts, "normalization": solution["denominator"],
                                 "endpoint_error": solution["endpoint_error"]})
        queries = []
        result["queries"] = queries
        for location in (consumer.X0, consumer.RESET_A):
            result["query_attempts"] += 1
            identity = {"index": result["query_attempts"], "location": location,
                        "solve_index": 1, "field_sha256": consumer.FIELD_SHA}
            event("query_started", identity)
            row = core.query(solution, location)
            queries.append(row)
            result["queries_completed"] += 1
            event("query_completed", {**identity, "query": row})
            save(output/"MAIN_QUERIES.json", queries)
        result["main_reset_attempts"] += 1
        event("main_reset_started", {"solve_index": 1, "query_indices": [1, 2],
                                    "h": consumer.REFRACTORY})
        try:
            reset = consumer.reset_enclosure(field, queries[0], queries[1])
        except BaseException as error:
            result["failed_main_reset_locals"] = failed_consumer_locals(error)
            save(output/"FAILED_MAIN_RESET_LOCALS.json", result["failed_main_reset_locals"])
            raise
        result["reset"] = reset
        result["main_resets_completed"] += 1
        save(output/"RESET_RESULT.json", reset)
        event("main_reset_completed", {"status": reset["status"], "checks": reset["checks"]})
        # All following records are deliberate corruption/representation controls.
        # They are not additional scientific inputs or alleged core outputs.
        def rejected_field(values):
            result["field_lift_attempts"] += 1
            return consumer.FixedField(*values)
        sources = (raw_field, raw_results, raw_core)
        for index, name in enumerate(("field", "financial_results", "core")):
            values = list(sources)
            original_byte = values[index][0]
            values[index] = bytes([original_byte ^ 1])+values[index][1:]
            control("changed_"+name+"_identity", lambda values=values: rejected_field(values),
                    "exception", {"artifact": name, "offset": 0,
                                  "old_byte": original_byte, "new_byte": original_byte ^ 1})
        control("mutable_field_input", lambda: rejected_field((bytearray(raw_field), raw_results, raw_core)),
                "exception", {"artifact": "field", "replacement_type": "bytearray"})
        control("immutable_field_attribute", lambda: setattr(field, "pieces", ()),
                "exception", {"attribute": "pieces"})
        control("immutable_piece_mapping", lambda: field.pieces[0].__setitem__("left", F(1)),
                "exception", {"piece": 0, "key": "left"})
        control("immutable_coefficient_tuple", lambda: field.pieces[0]["coefficients"].__setitem__(0, F(7)),
                "exception", {"piece": 0, "coefficient": 0})
        def rejected_query(initial, reset_query):
            result["synthetic_reset_rejection_attempts"] += 1
            return consumer.reset_enclosure(field, initial, reset_query)
        for key in ("value", "derivative"):
            for label, bad in (("bool", True), ("complex", complex(1, 0)),
                               ("nan", float("nan")), ("infinity", float("inf"))):
                changed = dict(queries[0], **{key: bad})
                control(key+"_"+label, lambda changed=changed: rejected_query(changed, queries[1]),
                        "exception", {"query": 1, "key": key, "replacement_type": label})
        trap_calls = []
        class Trap:
            def __float__(self):
                trap_calls.append("float_called")
                raise AssertionError("Custom Real must never be converted")
        numbers.Real.register(Trap)
        changed = dict(queries[0], value=Trap())
        control("custom_Real_without_conversion",
                lambda: rejected_query(changed, queries[1]), "exception",
                {"query": 1, "key": "value", "replacement_type": "registered custom Real"})
        result["custom_real_conversion_calls"] = len(trap_calls)
        changed_location = dict(queries[1], x=.85)
        control("binary64_coordinate_not_rational",
                lambda: rejected_query(queries[0], changed_location), "exception",
                {"query": 2, "x_hex": (.85).hex(), "required_exact": "17/20"})
        changed_scope = dict(queries[0], scope="unbound external numbers")
        control("changed_scope", lambda: rejected_query(changed_scope, queries[1]),
                "exception", {"query": 1, "key": "scope"})
        changed_error = dict(queries[0], ideal_value_error=queries[0]["ideal_value_error"]+1)
        control("changed_error_identity", lambda: rejected_query(changed_error, queries[1]),
                "exception", {"query": 1, "key": "ideal_value_error", "delta": "1"})
        changed_negative = dict(queries[0], numeric_value_error=F(-1))
        control("negative_numeric_error", lambda: rejected_query(changed_negative, queries[1]),
                "exception", {"query": 1, "key": "numeric_value_error", "replacement": "-1"})
        for which, bad in ((0, 1.5), (1, -.25)):
            corrupted = dict(queries[which], value=bad, real_value=F.from_float(bad))
            pair = [queries[0], queries[1]]
            pair[which] = corrupted
            control("raw_probability_outside_"+str(which+1),
                    lambda pair=pair: rejected_query(*pair), "rejected_record",
                    {"query": which+1, "value": bad, "real_value": str(F.from_float(bad)),
                     "note": "Explicit synthetic corrupted return; never treated as a core query"})
        save(output/"CONTROLS.json", result["controls"])
        steps = solution["steps"]
        connected = all(a["x_left"] == b["x_right"] and a["r_end"] == b["r"][0]
                        and a["s_end"] == b["s"][0] for a, b in zip(steps, steps[1:]))
        exact_integrals = all((j+1)*row["r"][j+1]
                              == (row["x_right"]-row["x_left"])*row["s"][j]
                              for row in steps for j in range(49))
        expected = {"steps": field.substeps, "field_transform_terms": 231*field.substeps,
                    "rounded_s_coefficients": 48*field.substeps,
                    "integrated_r_coefficients": 49*field.substeps,
                    "recurrence_convolution_terms": 798*field.substeps,
                    "residual_convolution_terms": 1029*field.substeps, "queries": 2}
        result["expected_counts"] = expected
        reset_checks = {row["name"]: row["passed"] for row in reset["checks"]}
        no_controls = len(result["controls"]) == CONTROL_COUNT and all(c["passed"] for c in result["controls"])
        field_controls = all(c["passed"] for c in result["controls"][:7])
        counts_ok = (budget.counts == expected and result["field_lift_attempts"] == 5
                     and result["field_lifts_completed"] == 1
                     and result["solve_attempts"] == result["solves_completed"] == 1
                     and result["query_attempts"] == result["queries_completed"] == 2
                     and result["main_reset_attempts"] == result["main_resets_completed"] == 1
                     and result["synthetic_reset_rejection_attempts"] == 15
                     and result["exp_attempts"] == result["exp_completed"] == 1
                     and len(budget.runs) == 1 and not budget.rejections
                     and time.perf_counter()-budget.started <= 180)
        result["checks"] = [
            {"name": "fixed_FIELD_full_domain_lift", "passed": field.counts["patches"] == 157 and field.field_error < F(2, 10**13)},
            {"name": "one_solve_two_exact_queries", "passed": result["solves_completed"] == 1 and [q["x"] for q in queries] == [F(1, 2), F(17, 20)]},
            {"name": "exact_integral_C1_connections", "passed": connected and exact_integrals},
            {"name": "core_value_and_derivative_gates", "passed": all(q[k] <= F(1, 10**13) for q in queries for k in ("numeric_value_error", "numeric_derivative_error"))},
            {"name": "finite_reset_value_three_gradients", "passed": reset_checks.get("finite_domain_value_and_three_gradient_gates", False)},
            {"name": "half_line_reset_value_three_gradients", "passed": reset_checks.get("half_line_value_and_three_gradient_gates", False)},
            {"name": "independent_discount_and_arithmetic", "passed": reset_checks.get("independent_rational_discount", False) and reset_checks.get("separate_binary64_arithmetic", False)},
            {"name": "fixed_identity_and_immutable_field", "passed": field_controls},
            {"name": "twenty_two_controls_no_extra_science", "passed": no_controls and result["custom_real_conversion_calls"] == 0},
            {"name": "fixed_all_counts_and_budget", "passed": counts_ok and reset["accepted"]}]
        result["accepted"] = all(c["passed"] for c in result["checks"])
        result["status"] = "accepted" if result["accepted"] else "rejected"
    except BaseException as error:
        result["status"] = "failed"
        result["accepted"] = False
        result["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
        try:
            event("qualification_failed", result["failure"])
        except BaseException as log_error:
            result["failure_recording_error"] = str(log_error)
    finally:
        math.exp = original_exp
        result["seconds_before_final_artifacts"] = time.perf_counter()-started
        result["peak_child_rss_before_artifacts_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["counts"] = dict(budget.counts) if budget is not None else {}
        result["counter_semantics"] = "attempts logged before operation; core reserves admitted arithmetic before work"
        result["source_sha256"] = {name: sha(root/path) for name, path in (
            ("core.py", CORE_PATH), ("financial_consumer.py", DIRECTORY+"/financial_consumer.py"),
            ("qualify.py", DIRECTORY+"/qualify.py"))}
        result["limitations"] = ["One fixed ideal HX field; one q; no financial parameter gradients",
                                "No finite-time CDF/current or inverse Laplace qualification",
                                "No semantic learning, training advantage or pathwise smooth-reset claim",
                                "Synthetic rejection records are not scientific core queries"]
        if budget is not None:
            save(output/"RUN_PROGRESS.json", {"runs": budget.runs, "rejections": budget.rejections})
        save(output/"RESULTS.json", result)
        summary = {key: value for key, value in result.items() if key != "solution"}
        save(output/"SUMMARY.json", summary)
        receipt = {"request_id": REQUEST_ID, "execution_id": result["execution_id"],
                   "source_commit": args.source_commit, "accepted": result["accepted"],
                   "child_seconds_through_artifacts": time.perf_counter()-started,
                   "files": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
                             for p in sorted(output.iterdir()) if p.is_file()}}
        save(output/"FINAL_RECEIPT.json", receipt)
    print(json.dumps({"request_id": REQUEST_ID, "execution_id": result["execution_id"],
                      "status": result["status"], "accepted": result["accepted"],
                      "seconds_before_final_artifacts": result["seconds_before_final_artifacts"],
                      "counts": result["counts"]}, allow_nan=False))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
