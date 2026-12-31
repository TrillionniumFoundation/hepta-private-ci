"""Frozen, single-build qualification; do not run before source review."""
import argparse
import copy
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import mpmath as mp

from .interval_core import (
    Budget, Gaussian, DEGREE, TOLERANCE, bounds, hull, interval_json,
    iv_fraction, magnitude,
)
from .model import BASE, CompiledField, FieldCompiler, FixedHX, patch_bound
from ..feature_identifiability_20261230_r2.model import ClosedHX

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE_PATHS = (
    "tools/hcsn/financial_feedback_field_20261230_r4/interval_core.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/model.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/qualify.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/THEOREM_ZH.md",
    "tools/hcsn/financial_feedback_field_20261230_r4/PROTOCOL_ZH.md",
    "tools/hcsn/feature_identifiability_20261230_r2/model.py",
)
FIELD_POINTS = (0., 2.**-40, 2.**-20, 1./128, 1./16, .25, .5, 1., 2., 4., 8., 12., 16.)
GAUSSIAN_POINTS = (-71., -20., -8., -4. - 2.**-20, -4., -4. + 2.**-20,
                   -.45, 0., .45, 1., 4.)


def dump(path, payload):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                         encoding="utf-8")
    os.replace(temporary, path)


def check(result, name, condition, details=None):
    entry = {"name": name, "passed": bool(condition)}
    if details is not None:
        entry["details"] = details
    result["checks"].append(entry)
    if not condition:
        raise AssertionError("Frozen qualification check failed: " + name)


def mp_fraction(value):
    value = Fraction(value)
    return mp.mpf(value.numerator) / value.denominator


def run(output, execution_id, source_commit):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {
        "schema": "hcsn.ideal_hx_uniform_field.qualification.v1",
        "execution_id": execution_id, "source_commit": source_commit,
        "execution_provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU execution"),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
                          for path in SOURCE_PATHS},
        "status": "started", "accepted": False, "checks": [],
        "scientific_scope": "one fixed-BASE whole-domain financial field build; no Green solve or training",
        "field_points": list(FIELD_POINTS), "gaussian_points": list(GAUSSIAN_POINTS),
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "mpmath": mp.__version__, "float_info": str(sys.float_info)},
    }
    dump(output / "RESULTS.json", result)
    budget, model, compiler, data = Budget(seconds=300.), None, None, None
    stage = "boundary"
    try:
        model = FixedHX(budget)
        check(result, "exact_BASE_financial_admission", model.admission["accepted"], model.admission)

        def record_attempt(row):
            with (output / "ATTEMPTS.ndjson").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"attempt": row, "counts": dict(budget.counts),
                                         "elapsed_seconds": time.perf_counter() - started},
                                        ensure_ascii=False, allow_nan=False) + "\n")
                handle.flush()

        stage = "full_domain_build"
        compiler = FieldCompiler(model, record_attempt=record_attempt)
        data = compiler.build()
        dump(output / "FIELD.json", data)
        compiled = CompiledField(data, budget)
        maximum_error = max(patch_bound(row)["total"] for row in data["patches"])
        check(result, "complete_continuous_cover_and_uniform_error",
              maximum_error <= TOLERANCE,
              {"leaves": len(data["patches"]), "attempts": len(data["attempts"]),
               "failed_coarser_attempts": sum(row["status"] != "accepted" for row in data["attempts"]),
               "maximum_error": str(maximum_error)})

        stage = "gaussian_reference"
        result["gaussian_reference"] = []
        with mp.workdps(140):
            for value in GAUSSIAN_POINTS:
                budget.tick("reference_calls")
                argument = Fraction.from_float(value)
                inclusion = model.gaussian.cdf(iv_fraction(argument))
                reference = mp.erfc(-mp_fraction(argument) / mp.sqrt(2)) / 2
                lo, hi = bounds(inclusion)
                passed = mp_fraction(lo) - abs(reference) * mp.mpf("1e-130") <= reference <= mp_fraction(hi) + abs(reference) * mp.mpf("1e-130")
                result["gaussian_reference"].append({
                    "argument": str(argument), "inclusion": interval_json(inclusion),
                    "reference_140dps": mp.nstr(reference, 145), "passed": bool(passed)})
        check(result, "independent_Gaussian_point_diagnostics",
              all(row["passed"] for row in result["gaussian_reference"]))

        stage = "field_reference"
        result["field_reference"] = []
        with mp.workdps(140):
            budget.tick("reference_initializations")
            reference_model = ClosedHX([mp_fraction(value) for value in model.base_ratios])
            for value in FIELD_POINTS:
                budget.tick("reference_calls")
                x = mp_fraction(Fraction.from_float(value))
                if value == 0:
                    reference = mp.mpf(-1)
                else:
                    equity = reference_model.equity(x)
                    risk = reference_model.first_hit(x)[1]
                    reference = equity / (equity + reference_model.b) - risk
                observed = compiled.evaluate(value)
                difference = abs(mp.mpf(observed["value"]) - reference)
                allowed = mp_fraction(observed["uniform_absolute_error_bound"])
                passed = difference <= allowed + mp.mpf("1e-100")
                result["field_reference"].append({
                    "x_hex": value.hex(), "x": value, "observed": observed,
                    "reference_140dps": mp.nstr(reference, 145),
                    "absolute_difference": mp.nstr(difference, 80), "passed": bool(passed)})
        check(result, "independent_original_HX_point_diagnostics",
              all(row["passed"] for row in result["field_reference"]))

        stage = "near_zero"
        model.jet(Fraction(0), order=3)
        origin = copy.deepcopy(model.last_jet)
        before = model.near_zero_intersections
        model.jet(Fraction(0), Fraction(1, 128), order=3)
        near_cell = copy.deepcopy(model.last_jet)
        x = Fraction(1, 2**40)
        model.jet(x, order=3)
        tiny_point = copy.deepcopy(model.last_jet)
        e0 = list(map(Fraction, origin["E"][0]))
        e1 = list(map(Fraction, origin["E"][1]))
        e2 = list(map(Fraction, origin["E"][2]))
        ep = list(map(Fraction, tiny_point["E"][0]))
        m3 = max(map(abs, map(Fraction, near_cell["E"][3])))
        residual = [ep[0] - e2[1] * x**2, ep[1] - e2[0] * x**2]
        result["near_zero"] = {
            "origin": origin, "cell": near_cell, "point": tiny_point,
            "second_order_residual": list(map(str, residual)),
            "third_order_bound": str(m3 * x**3),
            "volterra_intersections_added": model.near_zero_intersections - before,
        }
        check(result, "smooth_pasting_and_third_order_containment",
              e0 == [0, 0] and e1 == [0, 0]
              and max(map(abs, residual)) <= m3 * x**3
              and model.near_zero_intersections > before)

        stage = "saturation"
        endpoint = compiled.evaluate(16.)
        extensions = [compiled.evaluate(value, saturated=True) for value in (17., 1e6)]
        result["saturation"] = {"endpoint": endpoint, "extensions": extensions}
        check(result, "fixed_constant_extension",
              all(value["value"].hex() == endpoint["value"].hex() for value in extensions))

        stage = "negative_controls"
        result["invalid_inputs"] = []
        counts_before = dict(budget.counts)
        for value in (True, complex(.5, 0), complex(.5, 1), float("nan"),
                      float("inf"), -1., 17., [.5]):
            try:
                compiled.evaluate(value)
            except ValueError as error:
                result["invalid_inputs"].append({"input": repr(value), "rejected": True,
                                                 "exception": str(error)})
            else:
                result["invalid_inputs"].append({"input": repr(value), "rejected": False})
        check(result, "invalid_inputs_rejected_without_new_calls",
              all(row["rejected"] for row in result["invalid_inputs"])
              and budget.counts == counts_before)

        result["artifact_negative_controls"] = []
        for change in ("unaccepted_status", "missing_coverage", "changed_stored_q"):
            changed = copy.deepcopy(data)
            if change == "unaccepted_status":
                changed["status"] = "building"
            elif change == "missing_coverage":
                changed["patches"] = changed["patches"][:-1]
            else:
                changed["patches"][0]["q_coefficients"][0] += .001
            try:
                CompiledField(changed)
            except (ValueError, ArithmeticError) as error:
                result["artifact_negative_controls"].append({
                    "change": change, "rejected": True, "exception": str(error)})
            else:
                result["artifact_negative_controls"].append({"change": change, "rejected": False})
        check(result, "stored_representation_negative_controls",
              all(row["rejected"] for row in result["artifact_negative_controls"]))

        # Representation-only checks: no financial/CDF/jet oracle is invoked.
        oracle_before = {key: value for key, value in budget.counts.items()
                         if key != "float_evaluations"}
        supplied = copy.deepcopy(data)
        isolated = CompiledField(supplied, budget)
        probe = (float(Fraction(supplied["patches"][0]["left"]))
                 + float(Fraction(supplied["patches"][0]["right"]))) / 2
        stable = isolated.evaluate(probe)
        supplied["patches"][0]["q_coefficients"][0] += 1.
        after_q = isolated.evaluate(probe)
        supplied["patches"][0]["left_node"]["value"] += 1.
        after_node = isolated.evaluate(probe)
        supplied["patches"].clear()
        after_clear = isolated.evaluate(probe)

        class ArithmeticTrapFloat(float):
            def _trap(self, other):
                raise AssertionError("Caller numeric object reached runtime arithmetic")
            __add__ = __radd__ = __sub__ = __rsub__ = _trap
            __mul__ = __rmul__ = __truediv__ = __rtruediv__ = _trap

        typed_data = copy.deepcopy(data)
        for row in typed_data["patches"]:
            row["q_coefficients"] = [ArithmeticTrapFloat(value) for value in row["q_coefficients"]]
            row["taylor_coefficients"] = [ArithmeticTrapFloat(value) for value in row["taylor_coefficients"]]
            for side in ("left_node", "right_node"):
                row[side]["value"] = ArithmeticTrapFloat(row[side]["value"])
        typed = CompiledField(typed_data, budget)
        typed_result = typed.evaluate(probe)
        runtime_types = (type(typed._runtime) is tuple and type(typed._ends) is tuple
                         and all(type(row) is tuple and all(type(v) is float for v in row[:4])
                                 and type(row[4]) is tuple and all(type(v) is float for v in row[4])
                                 and type(row[5]) is Fraction for row in typed._runtime))
        try:
            typed._runtime = ()
        except AttributeError:
            assignment_rejected = True
        else:
            assignment_rejected = False
        oracle_after = {key: value for key, value in budget.counts.items()
                        if key != "float_evaluations"}
        result["representation_ownership"] = {
            "probe": probe, "before": stable, "after_q_mutation": after_q,
            "after_node_mutation": after_node, "after_input_clear": after_clear,
            "arithmetic_trap_numeric_result": typed_result,
            "native_immutable_runtime": runtime_types,
            "runtime_assignment_rejected": assignment_rejected,
            "financial_and_interval_counts_unchanged": oracle_before == oracle_after,
            "pure_binary64_queries": 5,
        }
        check(result, "representation_alias_and_numeric_type_isolation",
              runtime_types and assignment_rejected and oracle_before == oracle_after
              and all(value["value"].hex() == stable["value"].hex()
                      and value["uniform_absolute_error_bound"] == stable["uniform_absolute_error_bound"]
                      for value in (after_q, after_node, after_clear, typed_result)))

        shallow = Gaussian(budget, depth=1).cdf(iv_fraction(Fraction(-4)))
        width = bounds(shallow)[1] - bounds(shallow)[0]
        result["insufficient_tail_precision"] = {"depth": 1, "argument": "-4",
                                               "inclusion": interval_json(shallow),
                                               "width": str(width)}
        check(result, "insufficient_Mills_precision_rejected", width > 2 * TOLERANCE)

        stage = "stored_replay"
        restored_data = json.loads((output / "FIELD.json").read_text(encoding="utf-8"))
        restored = CompiledField(restored_data, budget)
        replay = [restored.evaluate(value) for value in FIELD_POINTS]
        result["stored_replay"] = replay
        check(result, "actual_saved_coefficients_replay",
              all(before["observed"]["value"].hex() == after["value"].hex()
                  and before["observed"]["uniform_absolute_error_bound"] == after["uniform_absolute_error_bound"]
                  for before, after in zip(result["field_reference"], replay)))
        budget.checkpoint()
        check(result, "declared_budgets", all(budget.counts[key] <= limit
                                             for key, limit in budget.LIMITS.items()))
        result["accepted"] = all(item["passed"] for item in result["checks"])
        result["status"] = "accepted" if result["accepted"] else "rejected"
    except Exception as error:
        result["status"] = "failed"
        result["accepted"] = False
        result["failure"] = {"stage": stage, "type": type(error).__name__,
                             "message": str(error), "traceback": traceback.format_exc()}
    finally:
        result["elapsed_seconds"] = time.perf_counter() - started
        result["counts"] = dict(budget.counts)
        result["operation_count_semantics"] = "admitted/attempted calls; primitive loop work reserved before execution"
        result["limits"] = dict(budget.LIMITS)
        result["seconds_limit"] = budget.seconds
        result["events"] = budget.events
        result["primitive_ranges"] = {key: None if value is None else str(value)
                                      for key, value in budget.primitive_ranges.items()}
        if compiler is not None and compiler.last_result is not None:
            dump(output / "BUILD.json", compiler.last_result)
        if model is not None and model.last_jet is not None:
            dump(output / "LAST_JET.json", model.last_jet)
        result["reference_scope"] = (
            "140-digit point diagnostics have explicit numerical slack; the uniform proof uses "
            "interval jets, Taylor remainders and exact rational stored-coefficient checks, not these points.")
        result["limitations"] = [
            "fixed exact binary64 BASE only",
            "mpmath.iv outward semantics and stable IEEE round-to-nearest environment assumed",
            "no financial-parameter derivative accuracy claim",
            "no Green solver, inverse Laplace, first-passage/reset panel, simulation or training",
        ]
        dump(output / "RESULTS.json", result)
        artifacts = {}
        for path in sorted(output.iterdir()):
            if path.is_file() and path.name != "RUN_METADATA.json":
                payload = path.read_bytes()
                artifacts[path.name] = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        dump(output / "RUN_METADATA.json", {
            "execution_id": execution_id, "source_commit": source_commit,
            "status": result["status"], "artifacts": artifacts,
            "scientific_elapsed_seconds": result["elapsed_seconds"],
        })
    print(json.dumps({"execution_id": execution_id, "status": result["status"],
                      "checks_passed": sum(row["passed"] for row in result["checks"]),
                      "checks_total": len(result["checks"]), "seconds": result["elapsed_seconds"],
                      "counts": result["counts"]}, ensure_ascii=False))
    return result["accepted"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        parser.error("--source-commit must be the full frozen Git SHA")
    return 0 if run(Path(args.output).resolve(), args.execution_id, args.source_commit) else 1


if __name__ == "__main__":
    raise SystemExit(main())
