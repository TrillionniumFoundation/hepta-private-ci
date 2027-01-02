"""Exact rational controls for source-grounded range/error lemmas.

This does not execute, emulate, compile or formally verify the HIA program.
RNE correctness of its existing arithmetic helpers is an explicit premise.
No model weights, trajectories, candidate state or live owner are evaluated.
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
OUT = ROOT / "gaussian_range_control_r0"
CORE_SHA = "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"


def gamma(n):
    u = Q(1, 1 << 53)
    return n * u / (1 - n * u)


def encoded(value):
    if isinstance(value, Q):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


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
    low_likelihood = Q(1, 1 << 11)
    mass_lo = (1 - eps) / (1 + gamma(12))
    mass_hi = (1 + eps) / (1 - gamma(12))
    c_lo = mass_lo * (1 - gamma(2)) * (1 - delta) * low_likelihood * (1 - u) * (1 - gamma(12))
    c_hi = mass_hi * (1 + gamma(2)) * (1 + delta) * (1 - low_likelihood) * (1 + u) * (1 + gamma(12))
    assert Q(1, 1 << 12) < c_lo <= c_hi < 1
    seed_lo = Q(1, (1 << 40) * 1089) * (1 - u) / 2
    assert seed_lo > Q(1, 1 << 52)
    edit_sum_hi = 4 * mass_hi * (1 + u) * (1 + gamma(12))
    assert edit_sum_hi < 8
    normalized_sum_lo = (1 - u) * (1 - gamma(12)) / (1 + gamma(12))
    normalized_sum_hi = (1 + u) * (1 + gamma(12)) / (1 - gamma(12))
    assert 1 - eps < normalized_sum_lo <= normalized_sum_hi < 1 + eps
    # These exponent checks instantiate the inductive bounds proved in the note.
    # They do not simulate a step or prove RNE helper correctness.
    horizons = []
    for t in range(65):
        original_exponent = 52 + 11 * t
        one_edit_exponent = original_exponent + 5
        codec_exponent = 64 + 14 * t
        assert one_edit_exponent <= codec_exponent
        assert one_edit_exponent + 13 < 1022
        horizons.append({"cursor": t, "authentic_mass_min_power_of_two": -original_exponent,
                         "one_edit_mass_min_power_of_two": -one_edit_exponent,
                         "codec_min_power_of_two": -codec_exponent})
    relative = {}
    # tau=RN(mu*r), M=pairwise(tau), D=pairwise(RN(tau/Ly)),
    # J=pairwise(RN(RN(tau*L1)/Ly)); each tree has depth <=12.
    # r is an already fixed exact binary64 input in [1/4,4].
    for name, numerator_rounds in (("conditional", 13), ("pre_observation_predictive", 15)):
        lower = (1 - u) * (1 - gamma(numerator_rounds)) / (1 + gamma(14))
        upper = (1 + u) * (1 + gamma(numerator_rounds)) / (1 - gamma(14))
        raw_lower, raw_upper = lower / (1 + delta), upper / (1 - delta)
        error = max(1 - raw_lower, raw_upper - 1)
        assert 0 < error < Q(1, 1 << 48)
        relative[name] = {"normalized_lower": lower, "normalized_upper": upper,
                          "exact_lift_raw_lower": raw_lower, "exact_lift_raw_upper": raw_upper,
                          "relative_error_upper": error, "strictly_below_2_to_minus48": True}
    assert sha256((ROOT / "GAUSSIAN_CORE_SOURCE_R0.hepta").read_bytes()).hexdigest() == CORE_SHA
    result = {"schema": "hepta.gaussian.source-range-rational-controls.r0", "status": "passed",
              "scope": "Exact rational constant inequalities for a conditional source-level proof; not a numerical trajectory experiment.",
              "source": {"git_blob": "4c21386b491a3f01dbed257f515b604cd71a163c", "bytes": len(core), "sha256": CORE_SHA},
              "premise": "Existing add64, mul64 and gp_div_normal implement correct normal binary64 RNE, including monotonicity and power-of-two scaling.",
              "u": u, "transition_column_sum_error": delta, "codec_pairwise_tolerance": eps,
              "mass_sum_bounds": [mass_lo, mass_hi], "step_normalizer_bounds": [c_lo, c_hi],
              "seed_lower_bound_before_dyadic_relaxation": seed_lo,
              "one_edit_ratio_bounds": [Q(1, 4), Q(4)], "edited_pairwise_sum_upper": edit_sum_hi,
              "normalized_pairwise_sum_bounds": [normalized_sum_lo, normalized_sum_hi],
              "horizons": horizons, "metadata_relative_bounds": relative,
              "new_model_calls": 0, "new_native_calls": 0, "new_HIA_compile_calls": 0,
              "new_trajectory_samples": 0, "new_owner_calls": 0,
              "fresh_native_history_bit_equivalence": False,
              "unbounded_repeated_edit_qualification": False,
              "CPU_seconds_before_publication": time.process_time(),
              "wall_seconds_before_publication": time.monotonic() - START}
    raw = (json.dumps(result, default=encoded, sort_keys=True, indent=2) + "\n").encode()
    assert len(raw) < 1 << 20
    with (OUT / "RESULT_R0.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert time.monotonic() - START < 10
    print(json.dumps({"status": "passed", "result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest(),
                      "horizons": len(horizons), "new_model_calls": 0, "new_native_calls": 0}), flush=True)
    signal.alarm(0)


if __name__ == "__main__":
    main()
