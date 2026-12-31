"""SOURCE_ONLY fixed scalar menu; execution belongs to a reviewed owner.

Writes one bounded JSON report to stdout, no files. No Torch, NumPy, model,
optimizer, provider, HIA, or floating-point arithmetic. The only float literal
is an input deliberately rejected by the Fraction-only API.
"""
from fractions import Fraction
import json
from pathlib import Path
import sys
import traceback

# A reviewed owner must freeze this exact own directory before launch.
# Keep -I -S -B; add only this fixed module directory, never cwd or an input path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dyadic_interval import Grid, IntervalFailure
from strict_h import (HEngine, HProfile, PROFILE_TARGET, SOURCE_TARGET,
                      binary64_fraction, inverse_interval)
from fraction_reference import ANCHORS, Reference
from saved_law_adapter import normalized_saved_rhs

TARGETS = (PROFILE_TARGET, SOURCE_TARGET)
INVERSES = ((Fraction(0), 16), (Fraction(-1, 1 << 40), 128),
            (Fraction(-1), 80), (Fraction(-4), 80))
ROUNDTRIPS = (Fraction(-3), Fraction(-1, 2))
SAVED = (
    ("equal_binary", ("3fe0000000000000",) * 2,
     ("bff0000000000000", "0000000000000000"), "0000000000000000"),
    ("exact_sum_not_one", ("3fe0000000000000", "3fe0000000000001"),
     ("bff0000000000000", "0000000000000000"), "0000000000000000"),
    ("four_atom_rate", ("3fd0000000000000",) * 4,
     ("bff8000000000000", "bff0000000000000",
      "bfe0000000000000", "0000000000000000"), "bf90000000000000"),
)


def out_dyadic(pair, bits=160):
    scale = 1 << bits
    low, high = pair
    a, b = low.numerator * scale, high.numerator * scale
    return (Fraction(a // low.denominator, scale),
            Fraction(-((-b) // high.denominator), scale))


def trace_checks(result, require):
    profile = HProfile.fixed(result["target"])
    r, s = result["rhs"]
    p = result["work"]["working_bits"]
    scale = 1 << p
    current = (Fraction(-4), Fraction(0))
    require("domain_lower", result["domain_lower_h_interval"][1] <= r)
    require("domain_upper", s <= 0)
    for index, step in enumerate(result["steps"]):
        require("trace_sequence_" + str(index), step["iteration"] == index)
        require("trace_before_" + str(index), step["before"] == current)
        c = (current[0] + current[1]) / 2
        require("trace_middle_" + str(index), step["middle"] == c)
        low, high = step["h_interval"]
        require("trace_h_order_" + str(index), low <= high)
        scaled = c * scale
        floor_c = Fraction(scaled.numerator // scaled.denominator, scale)
        ceil_c = Fraction(-((-scaled.numerator) // scaled.denominator), scale)
        if step["branch"] == "ROOT_RIGHT":
            require("trace_right_" + str(index), high < r)
            expected = (max(current[0], floor_c), current[1])
        elif step["branch"] == "ROOT_LEFT":
            require("trace_left_" + str(index), low > s)
            expected = (current[0], min(current[1], ceil_c))
        elif step["branch"] == "OVERLAP_SLOPE":
            require("trace_overlap_" + str(index), r <= high and low <= s)
            raw = (c + (r - high) / profile.slope_low,
                   c + (s - low) / profile.slope_low)
            rounded = out_dyadic(raw, p)
            expected = (max(current[0], rounded[0]),
                        min(current[1], rounded[1]))
        else:
            raise AssertionError("unknown recorded branch")
        require("trace_after_" + str(index), step["after"] == expected)
        require("trace_nested_" + str(index),
                current[0] <= expected[0] <= expected[1] <= current[1])
        current = expected
    require("trace_final", current == result["bracket"])
    require("trace_width", current[1] - current[0] == result["width"])
    require("trace_tolerance", result["width"] <= result["tolerance"])
    require("trace_count", len(result["steps"]) == result["iterations"])


class Qualification:
    def __init__(self):
        self.rows = []
        self.checks = 0
        self.completed = 0
        self.current = None
        self.inv_results = {}
        self.isqrt_calls = 0

    def start(self, case_id, kind):
        row = {"id": case_id, "kind": kind, "status": "STARTED", "checks": []}
        self.rows.append(row)
        self.current = row
        return row

    def require(self, name, condition):
        self.checks += 1
        self.current["checks"].append({"name": name, "passed": condition is True})
        if condition is not True:
            raise AssertionError(name)

    def complete(self):
        self.current["status"] = "COMPLETE"
        self.completed += 1
        self.current = None

    def inverse(self, row, low, high, target, bits):
        journal = {}
        row["inverse_failure_prefix"] = journal
        result = inverse_interval(low, high, target, bits, journal)
        row["inverse"] = result
        row.pop("inverse_failure_prefix")
        trace_checks(result, self.require)
        return result

    def positive_cases(self):
        for target in TARGETS:
            for index, x in enumerate(ANCHORS):
                row = self.start("H_" + target + "_" + str(index), "H_ANCHOR")
                engine = HEngine(target, 104)
                row["x"] = x
                candidate = engine.grid.endpoints(engine.h(x))
                row["candidate"] = candidate
                row["candidate_work"] = engine.metadata()
                reference = Reference().h(x, target)
                rounded = out_dyadic(reference["interval"])
                row["reference_160"] = rounded
                row["reference_work"] = {k: v for k, v in reference.items()
                                         if k != "interval"}
                self.require("reference_in_candidate",
                             candidate[0] <= rounded[0] <= rounded[1] <= candidate[1])
                self.require("candidate_width",
                             candidate[1] - candidate[0] <= Fraction(128, 1 << 104))
                self.complete()
        for target in TARGETS:
            for index, (rhs, bits) in enumerate(INVERSES):
                row = self.start("I_" + target + "_" + str(index), "RATIONAL_RHS")
                result = self.inverse(row, rhs, rhs, target, bits)
                self.inv_results[(target, index)] = result
                self.complete()
        for target in TARGETS:
            for index, x in enumerate(ROUNDTRIPS):
                row = self.start("R_" + target + "_" + str(index), "ANCHOR_ROUNDTRIP")
                engine = HEngine(target, 104)
                rhs = engine.grid.endpoints(engine.h(x))
                row["x"], row["rhs_work"] = x, engine.metadata()
                result = self.inverse(row, *rhs, target, 80)
                self.require("exact_anchor_inside",
                             result["bracket"][0] <= x <= result["bracket"][1])
                self.complete()
        for case_id, weights, values, rate in SAVED:
            row = self.start("L_" + case_id, "SYNTHETIC_SAVED_WORD_LAW")
            law = normalized_saved_rhs(weights, values, rate, 104)
            row["law"] = law
            self.isqrt_calls += law["isqrt_calls"]
            self.require("normalized_mass", sum(law["probabilities"]) == 1)
            self.require("positive_variance", law["variance"] >= 0)
            square = 1 + law["variance"] / law["delta"]
            lo, hi = law["psi_interval"]
            self.require("isqrt_lower", lo * lo <= square)
            self.require("isqrt_upper", square <= hi * hi)
            if case_id == "exact_sum_not_one":
                self.require("sum_difference_preserved",
                             law["raw_probability_sum"] == 1 + Fraction(1, 1 << 53))
            self.inverse(row, *law["rhs_interval"], SOURCE_TARGET, 80)
            self.complete()

    def negative_cases(self):
        cases = (
            ("unknown_target", lambda: HEngine("UNKNOWN", 104)),
            ("below_x_domain", lambda: HEngine(SOURCE_TARGET, 104).h(Fraction(-5))),
            ("above_x_domain", lambda: HEngine(SOURCE_TARGET, 104).h(Fraction(1, 1024))),
            ("float_input", lambda: HEngine(SOURCE_TARGET, 104).h(0.0)),
            ("precision_low", lambda: inverse_interval(Fraction(-1), Fraction(-1),
                                                        SOURCE_TARGET, 15)),
            ("rhs_width", lambda: inverse_interval(Fraction(-1),
                Fraction(-1) + Fraction(1, 1 << 20), SOURCE_TARGET, 80)),
            ("positive_rhs", lambda: inverse_interval(Fraction(1), Fraction(1),
                                                       SOURCE_TARGET, 80)),
            ("outside_lower_rhs", lambda: inverse_interval(Fraction(-5), Fraction(-5),
                                                            SOURCE_TARGET, 80)),
            ("reversed_rhs", lambda: inverse_interval(Fraction(-1), Fraction(-2),
                                                       SOURCE_TARGET, 80)),
            ("nonfinite_word", lambda: binary64_fraction("7ff8000000000000")),
            ("operation_cap", lambda: Grid(104, operation_limit=1).point(Fraction(1))),
            ("rational_bit_cap", lambda: Grid(104).point(Fraction(1, 1 << 4097))),
        )
        for name, call in cases:
            row = self.start("N_" + name, "EXPECTED_REJECTION")
            try:
                call()
            except IntervalFailure as error:
                row["rejection_type"] = type(error).__name__
                row["rejection"] = str(error)
                self.require("expected_rejection", True)
            else:
                self.require("expected_rejection", False)
            self.complete()

    def profile_checks(self):
        self.start("P_coefficients", "FIXED_PROFILE_IDENTITY")
        source = HProfile.fixed(SOURCE_TARGET)
        formula = HProfile.fixed(PROFILE_TARGET)
        self.require("coefficient_difference",
                     source.a - formula.a == Fraction(5, 1 << 58))
        self.require("same_b", source.b == formula.b)
        for index in (2, 3):
            a = self.inv_results[(PROFILE_TARGET, index)]
            b = self.inv_results[(SOURCE_TARGET, index)]
            low = b["bracket"][0] - a["bracket"][1]
            high = b["bracket"][1] - a["bracket"][0]
            padding = a["width"] + b["width"]
            radius = Fraction(5, 1 << 56) / formula.slope_low
            self.require("inverse_coefficient_bridge_" + str(index),
                         -padding <= low and high <= radius + padding)
        self.complete()

    def run(self):
        result = {
            "schema": "strict-original-h-scalar-qualification-v1",
            "status": "STARTED",
            "scope": "FINITE_SCALAR_IMPLEMENTATION_QUALIFICATION",
            "model_calls": 0, "torch_imports": 0, "optimizer_updates": 0,
            "provider_calls": 0, "hia_calls": 0,
            "machine_risk_equality_established": False,
            "unrounded_waveform_mse_established": False,
            "full_recursive_value_interval_established": False,
            "failed_current_case_work_unknown": False,
            "rows": self.rows,
        }
        try:
            self.positive_cases()
            self.negative_cases()
            self.profile_checks()
            if len(self.rows) != 42 or self.completed != 42:
                raise AssertionError("fixed case cardinality")
            result["status"] = "COMPLETE"
        except Exception as error:
            if self.current is not None:
                self.current["status"] = "FAILED"
            result.update(status="FAILED", failed_current_case_work_unknown=True,
                          error_type=type(error).__name__,
                          error=str(error), traceback=traceback.format_exc()[-32768:])
        finally:
            result.update(cases_started=len(self.rows), cases_completed=self.completed,
                          predicate_checks=self.checks,
                          completed_saved_law_isqrt_calls=self.isqrt_calls)
        return result


def serializable(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is dict:
        return {str(k): serializable(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [serializable(v) for v in value]
    return value


if __name__ == "__main__":
    report = Qualification().run()
    try:
        payload = json.dumps(serializable(report), ensure_ascii=False,
                             sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(payload) + 1 > 4 * 1024 * 1024:
            raise IntervalFailure("report exceeds 4 MiB; owner retains failure streams")
        sys.stdout.buffer.write(payload + b"\n")
        sys.stdout.buffer.flush()
    except Exception as error:
        fallback = {
            "status": "FINAL_OUTPUT_FAILED",
            "prior_status": report["status"],
            "prior_error": report.get("error"),
            "cases_started": report["cases_started"],
            "cases_completed": report["cases_completed"],
            "predicate_checks": report["predicate_checks"],
            "completed_saved_law_isqrt_calls": report["completed_saved_law_isqrt_calls"],
            "final_error_type": type(error).__name__,
            "final_error": str(error)[:4096],
        }
        sys.stderr.write(json.dumps(fallback, ensure_ascii=False, sort_keys=True) + "\n")
        raise SystemExit(2)
    raise SystemExit(0 if report["status"] == "COMPLETE" else 1)
