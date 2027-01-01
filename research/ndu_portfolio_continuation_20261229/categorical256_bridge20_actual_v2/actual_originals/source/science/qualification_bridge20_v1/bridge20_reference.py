"""Independent exact diagnostic; uses binary64 unpack/as_integer_ratio, never the bridge."""
import struct
from fractions import Fraction

B = 1 << 24
ALPHA = Fraction(1, 16)
FLOOR = Fraction(1, 4096)


def ratio(x):
    return [str(x.numerator), str(x.denominator)]


def verify_success(record, check):
    check()
    source = record["input"]["words"]
    exact = []
    for word in source:
        check()
        value = struct.unpack(">d", bytes.fromhex(word))[0]
        exact.append(Fraction(*value.as_integer_ratio()))
    total = sum(exact, Fraction(0))
    targets = tuple((1 - ALPHA) * value / total + FLOOR for value in exact)
    scaled = tuple(B * p for p in targets)
    lower = [x.numerator // x.denominator for x in scaled]
    residual = tuple(x - n for x, n in zip(scaled, lower))
    order = sorted(range(256), key=lambda i: (-residual[i], i))
    count = B - sum(lower)
    expected = list(lower)
    for i in order[:count]:
        expected[i] += 1
    result, work = record["result"], record["work"]
    checks = []
    def require(name, value):
        checks.append(dict(name=name, passed=bool(value)))
        if not value:
            raise AssertionError(name)
    require("returned_without_error", record["error"] is None and result is not None)
    require("exact_reference_counts", result["counts"] == expected)
    require("complete_ordered_source", result["source_binary64_words"] == source)
    require("normalization_sum", result["exact_source_sum"] == ratio(total))
    require("denominator_and_floor", result["denominator"] == B
        and sum(expected) == B and min(expected) >= 4096)
    require("declared_alpha_floor", result["uniform_alpha"] == ["1", "16"]
        and result["probability_floor"] == ["1", "4096"])
    require("declared_output_identity", result["schema"] == "categorical256-probability-bridge.v1"
        and result["label_axis"] == "byte-index-0-through-255"
        and result["remainder_tie_rule"] == "descending exact remainder; lower label index first"
        and result["error_comparison"] == "exactly normalized and uniform-mixed source words")
    errors = tuple(abs(Fraction(n, B) - p) for n, p in zip(expected, targets))
    require("exact_inf_error", max(errors) <= Fraction(1, B))
    require("exact_l1_error", sum(errors, Fraction(0)) <= Fraction(1, 65536))
    require("fixed_iteration_counts", work["words_validated"] == 256
        and work["exact_divisions"] == 256 and work["sort_passes"] == 8
        and work["sort_assignments"] == 2048 and work["sort_comparisons"] <= 1793)
    require("checkpoints_and_remainder", work["checkpoint_entries"] == 289
        and record["callback_entries"] == 289 and work["increments"] == count
        and result["remainder_increments"] == count and 0 <= count < 256)
    require("bounded_integer_operations", work["maximum_integer_bits"] <= 1100)
    require("completed_data_only", work["arithmetic_complete"] is True
        and result["work"] == work and result["owner_execution_permission"] == "DENY_ALL"
        and result["natural_calibration_error_bound"] is None
        and result["model_real_arithmetic_error_bound"] is None)
    require("declared_comparison_bounds",
        result["probability_error_inf_bound"] == ["1", str(B)]
        and result["probability_error_l1_bound"] == ["1", "65536"]
        and result["mixture_log_error_bound"] == ["1", "4096"])
    if record["case_id"] == "P06_seven_tied_remainders":
        require("lower_label_tie_rule", count == 4 and order[:4] == [0, 3, 63, 64])
    check()
    return dict(case_id=record["case_id"], checks=checks,
        exact_expected_counts=expected, exact_source_sum=ratio(total),
        exact_inf_error=ratio(max(errors)), exact_l1_error=ratio(sum(errors, Fraction(0))),
        reference_method="struct binary64 as_integer_ratio; Fraction; library stable sort",
        natural_samples=0, candidate_calls_added=0)
