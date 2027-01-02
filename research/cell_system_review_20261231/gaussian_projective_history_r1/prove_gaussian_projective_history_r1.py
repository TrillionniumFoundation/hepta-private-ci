"""Exact constants for a conditional, source-level projective error proof.

No HIA, native program, learned model, trajectory, or owner is executed.
The arithmetic-helper semantics and the mathematical proof are explicit inputs;
this program checks their finite rational constants, not those premises.
"""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import os
import resource
import signal
import time

START = time.monotonic()
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "gaussian_projective_control_r1"
CORE_SHA = "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"


def encoded(value):
    if isinstance(value, Q):
        return {"numerator_hex": hex(value.numerator),
                "denominator_hex": hex(value.denominator)}
    raise TypeError(type(value).__name__)


def gamma(k, u):
    return k * u / (1 - k * u)


def history_rounds(t):
    return 1 if t == 0 else 4 * t - 1


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.alarm(10)
    OUT.mkdir(exist_ok=False)
    core = (ROOT / "GAUSSIAN_CORE_SOURCE_R0.hepta").read_bytes()
    assert len(core) == 68108 and sha256(core).hexdigest() == CORE_SHA
    u, delta, eps = Q(1, 1 << 53), Q(1, 1 << 54), Q(1, 1 << 40)
    rho = (1 + u) / (1 - u)
    g12 = gamma(12, u)
    a_low, a_high = (1 - u) / (1 + g12), (1 + u) / (1 - g12)
    assert 0 < a_low < 1 < a_high
    # The full pairwise normalization guard is distinct from the exact sum.
    norm_low, norm_high = a_low * (1 - g12), a_high * (1 + g12)
    assert 1 - eps < norm_low <= norm_high < 1 + eps
    guard_sum_high = (1 + eps) / (1 - g12)
    edited_sum_high = 4 * guard_sum_high * (1 + u) * (1 + g12)
    assert edited_sum_high < 8
    rows, allowed_pairs = [], 0
    max_exact = max_fresh = max_floor = 0
    for t in range(65):
        b = history_rounds(t)
        if t == 1:
            assert b - history_rounds(0) == 2
        elif t >= 2:
            assert b - history_rounds(t - 1) == 4
        edit_max = (12 + 3 * t) // 5
        assert 5 * edit_max <= 12 + 3 * t < 5 * (edit_max + 1)
        for edits in range(edit_max + 1):
            floor_exponent = 52 + 11 * t + 5 * edits
            assert floor_exponent <= 64 + 14 * t
            assert floor_exponent + 13 < 1022
            if t < 64:
                assert 5 * edits <= 12 + 3 * (t + 1)
                assert floor_exponent + 11 <= 64 + 14 * (t + 1)
            if edits < edit_max:
                assert floor_exponent + 5 <= 64 + 14 * t
            max_exact = max(max_exact, b + 3 * edits)
            max_fresh = max(max_fresh, 2 * b + 3 * edits)
            max_floor = max(max_floor, floor_exponent)
            allowed_pairs += 1
        rows.append({"cursor": t, "max_edits_at_this_prefix": edit_max,
                     "history_rounds": b,
                     "exact_target_exponent_at_max_edits": b + 3 * edit_max,
                     "fresh_comparison_exponent_at_max_edits": 2 * b + 3 * edit_max,
                     "mass_floor_power_at_max_edits": -(52 + 11 * t + 5 * edit_max),
                     "codec_floor_power": -(64 + 14 * t)})
    assert (allowed_pairs, max_exact, max_fresh, max_floor) == (1443, 375, 630, 956)
    assert rows[0]["max_edits_at_this_prefix"] == 2
    assert rows[-1]["max_edits_at_this_prefix"] == 40
    exact_r = rho ** max_exact
    fresh_r = rho ** max_fresh
    scale_r = a_high / a_low
    normalized_relative = fresh_r - 1
    raw_relative = fresh_r * scale_r - 1
    tv_upper = normalized_relative / 4
    raw_l1_upper = 2 * a_high * tv_upper + (a_high - a_low)
    assert 0 < raw_relative < Q(1, 1 << 42)
    assert 0 < tv_upper < Q(1, 1 << 44)
    assert 0 < raw_l1_upper < Q(1, 1 << 43)
    single_edit_exponent = max(2 * history_rounds(t) + 3 for t in range(65))
    assert single_edit_exponent == 513
    single_edit_r = rho ** single_edit_exponent
    # Comparing against T/S_h changes the exact reference, not the same-source
    # actual-vs-fresh comparison. This is a separate, explicitly named bound.
    markov_correction = ((1 + delta) / (1 - delta)) ** 63
    exact_markov_r = exact_r * markov_correction
    assert exact_markov_r > exact_r > 1
    assert exact_markov_r - 1 < Q(1, 1 << 43)
    assert sha256((ROOT / "GAUSSIAN_CORE_SOURCE_R0.hepta").read_bytes()).hexdigest() == CORE_SHA
    result = {
        "schema": "hepta.gaussian.projective-history.rational-controls.r1",
        "status": "passed",
        "scope": "Exact rational constants and finite prefix budgets for a conditional source-level proof.",
        "source": {"git_blob": "4c21386b491a3f01dbed257f515b604cd71a163c",
                   "bytes": len(core), "sha256": CORE_SHA},
        "reference_seed": "Exact normalization of the actual rounded products RN(wp_i*wh_j), with one half per sign.",
        "premises": ["Correct normal binary64 RNE helpers; no subnormal or overflow arithmetic.",
                     "Authentic seed lineage, identical ordered nodes and transition/emission words.",
                     "Each edit uses RN(new_rounded_product/old_rounded_product), shared by both signs.",
                     "Every final actual multiplier is in [1/4,4].",
                     "Every lineage prefix satisfies 5*actual_edit_count <= 12+3*cursor."],
        "u": u, "rho": rho, "transition_column_error": delta,
        "exact_normalized_mass_sum_bounds": [a_low, a_high],
        "actual_pairwise_normalization_bounds": [norm_low, norm_high],
        "edited_pairwise_sum_upper": edited_sum_high,
        "prefix_rows": rows, "allowed_cursor_edit_pairs_checked": allowed_pairs,
        "max_exact_target_projective_exponent": max_exact,
        "max_fresh_comparison_projective_exponent": max_fresh,
        "max_single_edit_fresh_projective_exponent": single_edit_exponent,
        "maximum_mass_floor_exponent": max_floor,
        "exact_target_ratio_range_upper": exact_r,
        "fresh_normalized_ratio_range_upper": fresh_r,
        "single_edit_fresh_ratio_range_upper": single_edit_r,
        "raw_sum_ratio_upper": scale_r,
        "fresh_normalized_relative_error_upper": normalized_relative,
        "fresh_raw_relative_error_upper": raw_relative,
        "fresh_normalized_TV_upper": tv_upper,
        "fresh_raw_L1_upper": raw_l1_upper,
        "different_Markov_reference_extra_ratio_range": markov_correction,
        "different_Markov_reference_exact_target_relative_error_upper": exact_markov_r - 1,
        "decimal_display_only": {
            "fresh_normalized_relative_error_upper": float(normalized_relative),
            "fresh_raw_relative_error_upper": float(raw_relative),
            "fresh_normalized_TV_upper": float(tv_upper),
            "fresh_raw_L1_upper": float(raw_l1_upper),
            "single_edit_fresh_normalized_relative_error_upper": float(single_edit_r - 1),
            "different_Markov_reference_exact_target_relative_error_upper": float(exact_markov_r - 1)},
        "arithmetic_helper_formal_verification": False,
        "fresh_native_history_bit_equivalence": False,
        "production_multi_edit_qualification": False,
        "new_native_calls": 0, "new_model_calls": 0, "new_HIA_compile_calls": 0,
        "new_trajectory_samples": 0, "new_owner_calls": 0,
        "CPU_seconds_before_publication": time.process_time(),
        "wall_seconds_before_publication": time.monotonic() - START}
    raw = (json.dumps(result, default=encoded, sort_keys=True, indent=2) + "\n").encode()
    assert len(raw) < 1 << 20
    with (OUT / "RESULT_R1.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert time.monotonic() - START < 10
    print(json.dumps({"status": "passed", "result_bytes": len(raw),
                      "result_sha256": sha256(raw).hexdigest(),
                      "cursor_rows": len(rows), "cursor_edit_pairs": allowed_pairs,
                      "new_model_calls": 0, "new_native_calls": 0}), flush=True)
    assert time.monotonic() - START < 10
    signal.alarm(0)


if __name__ == "__main__":
    main()
