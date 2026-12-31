"""Fixed v2 scalar qualification: unchanged 42 cases plus 18 bit-boundary cases."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from QUALIFY_STRICT_H import Qualification, serializable, out_dyadic, trace_checks
from strict_h import HEngine, HProfile, PROFILE_TARGET, SOURCE_TARGET, inverse_interval
from dyadic_interval import IntervalFailure
from fraction_reference import Reference

TARGETS = (PROFILE_TARGET, SOURCE_TARGET)


class BoundaryQualification:
    def __init__(self):
        self.rows = []
        self.current = None
        self.checks = 0
        self.completed = 0

    def start(self, name, kind):
        self.current = {"id": name, "kind": kind, "status": "STARTED", "checks": []}
        self.rows.append(self.current)
        return self.current

    def require(self, name, condition):
        self.checks += 1
        self.current["checks"].append({"name": name, "passed": condition is True})
        if condition is not True:
            raise AssertionError(name)

    def complete(self):
        self.current["status"] = "COMPLETE"
        self.completed += 1
        self.current = None

    def run(self):
        result = {"schema": "strict-h-v2-bit-boundary-qualification-v1",
                  "status": "STARTED", "rows": self.rows,
                  "external_fraction_bits": 2048, "internal_fraction_bits": 4096,
                  "model_calls": 0, "provider_calls": 0}
        try:
            points = (
                ("near_minus_one", Fraction(-1) + Fraction(1, 1 << 2047), Fraction(-1)),
                ("near_zero", -Fraction(1, 1 << 2047), Fraction(0)),
                ("near_minus_four", Fraction(-4) + Fraction(1, 1 << 2046), Fraction(-4)),
            )
            for target in TARGETS:
                profile = HProfile.fixed(target)
                for name, x, anchor in points:
                    row = self.start("H_" + target + "_" + name, "MAX_EXTERNAL_H")
                    self.require("exact_2048_bit_input",
                                 max(abs(x.numerator).bit_length(), x.denominator.bit_length()) == 2048)
                    engine = HEngine(target, 152)
                    row["x"], row["anchor"] = x, anchor
                    row["candidate"] = engine.grid.endpoints(engine.h(x))
                    row["work"] = engine.metadata()
                    reference = Reference().h(anchor, target)
                    row["anchor_reference_192"] = out_dyadic(reference["interval"], 192)
                    displacement = x - anchor
                    a = profile.slope_low * displacement
                    b = profile.slope_high * displacement
                    lo, hi = row["anchor_reference_192"]
                    exact_low, exact_high = lo + min(a, b), hi + max(a, b)
                    row["slope_bridge_192"] = out_dyadic((exact_low, exact_high), 192)
                    lo, hi = row["slope_bridge_192"]
                    c, d = row["candidate"]
                    self.require("independent_anchor_slope_bridge_inside", c <= lo <= hi <= d)
                    self.require("proved_h_width", d - c <= Fraction(128, 1 << 152))
                    self.require("operation_budget", row["work"]["operations"] <= 1000000)
                    self.complete()
            for target in TARGETS:
                for label, high in (("point", Fraction(-1) + Fraction(1, 1 << 2047)),
                                    ("narrow_interval", Fraction(-1) + Fraction(1, 1 << 2046))):
                    low = Fraction(-1) + Fraction(1, 1 << 2047)
                    row = self.start("I_" + target + "_" + label, "MAX_EXTERNAL_INVERSE")
                    row["input_bits"] = [max(abs(x.numerator).bit_length(), x.denominator.bit_length())
                                         for x in (low, high)]
                    self.require("one_exact_2048_bit_endpoint", max(row["input_bits"]) == 2048)
                    journal = {}
                    row["failure_prefix"] = journal
                    value = inverse_interval(low, high, target, 128, journal)
                    row.pop("failure_prefix")
                    row["inverse"] = value
                    trace_checks(value, self.require)
                    self.require("worst_precision", value["work"]["working_bits"] == 152)
                    self.require("bounded_iterations", value["iterations"] <= 136)
                    self.complete()
            for target in TARGETS:
                oversized = Fraction(-1) + Fraction(1, 1 << 2048)
                old_counterexample = Fraction(-1) + Fraction(1, 1 << 4095)
                cases = (
                    ("h_2049", lambda: HEngine(target, 152).h(oversized)),
                    ("h_v1_4096", lambda: HEngine(target, 152).h(old_counterexample)),
                    ("inverse_low_2049", lambda: inverse_interval(oversized, oversized, target, 128)),
                    ("inverse_high_2049", lambda: inverse_interval(Fraction(-1), oversized, target, 128)),
                )
                for name, call in cases:
                    row = self.start("N_" + target + "_" + name, "EXPECTED_EXTERNAL_REJECTION")
                    try:
                        call()
                    except IntervalFailure as error:
                        row["error_type"], row["error"] = type(error).__name__, str(error)
                        self.require("external_contract_error",
                                     str(error) == "external rational exceeds 2048-bit contract")
                    else:
                        self.require("external_contract_error", False)
                    self.complete()
            if len(self.rows) != 18 or self.completed != 18:
                raise AssertionError("fixed boundary menu cardinality")
            result["status"] = "COMPLETE"
        except Exception as error:
            if self.current is not None:
                self.current["status"] = "FAILED"
            result.update(status="FAILED", error_type=type(error).__name__,
                          error=str(error), traceback=traceback.format_exc()[-32768:])
        result.update(cases_started=len(self.rows), cases_completed=self.completed,
                      predicate_checks=self.checks)
        return result


def main():
    base = Qualification().run()
    boundary = (BoundaryQualification().run() if base["status"] == "COMPLETE"
                else {"status": "NOT_STARTED", "cases_started": 0, "cases_completed": 0,
                      "predicate_checks": 0, "rows": []})
    result = {
        "schema": "strict-h-v2-fixed-60-case-qualification-v1",
        "status": "COMPLETE" if base["status"] == boundary["status"] == "COMPLETE" else "FAILED",
        "regression": base, "boundary": boundary,
        "cases_started": base["cases_started"] + boundary["cases_started"],
        "cases_completed": base["cases_completed"] + boundary["cases_completed"],
        "predicate_checks": base["predicate_checks"] + boundary["predicate_checks"],
        "completed_saved_law_isqrt_calls": base["completed_saved_law_isqrt_calls"],
        "model_calls": 0, "provider_calls": 0, "optimizer_updates": 0,
        "scope": "Finite v2 implementation and admission-boundary qualification; not every 2048-bit input and not a complete generation DAG.",
    }
    payload = json.dumps(serializable(result), ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(payload) > 4 * 1024 * 1024:
        raise IntervalFailure("fixed report exceeds 4 MiB")
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
