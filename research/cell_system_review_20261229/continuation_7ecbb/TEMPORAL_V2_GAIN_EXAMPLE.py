"""Exact bigint Temporal V2 gain witnesses; no Rust or native execution."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hcsn/cell_graph_20261229"))
from gain_bounds import GainBound, GainMode, check_trace


F = 1 << 37
H = 1 << 27
T = 86_400_000_000


def trunc0(numerator, denominator):
    magnitude = abs(numerator) // denominator
    return -magnitude if numerator < 0 else magnitude


def step(state, drive, tau, dt):
    assert abs(state) <= 1 << 64 and abs(drive) <= H
    assert 1 <= tau <= T and 1 <= dt <= (1 << 64) - 2
    return trunc0(tau * state + dt * F * drive, tau + dt)


def rejection(bound, history, events):
    try:
        check_trace(bound, history, events)
    except ValueError as error:
        assert str(error) == "transition exceeds declared error gain"
        return str(error)
    raise AssertionError("expected the invalid comparison bound to be rejected")


def boundary_scan():
    states = [center + offset for center in (-F, 0, F) for offset in range(-2, 3)]
    count = 0
    max_residual_gap = Fraction(0)
    max_positive_distance_excess = Fraction(0)
    for tau in (1, 2, T):
        for dt in (1, 2, 63, T):
            denominator = tau + dt
            for old_a in states:
                for old_b in states:
                    for drive_a in (-1, 0, 1):
                        for drive_b in (-1, 0, 1):
                            a = step(old_a, drive_a, tau, dt)
                            b = step(old_b, drive_b, tau, dt)
                            upper_numerator = (tau * abs(old_a - old_b)
                                               + dt * F * abs(drive_a - drive_b))
                            observed_numerator = abs(a - b) * denominator
                            assert observed_numerator < upper_numerator + denominator
                            exact_a = tau * old_a + dt * F * drive_a
                            exact_b = tau * old_b + dt * F * drive_b
                            residual_gap = abs((a - b) * denominator - (exact_a - exact_b))
                            max_residual_gap = max(max_residual_gap,
                                                   Fraction(residual_gap, denominator))
                            max_positive_distance_excess = max(
                                max_positive_distance_excess,
                                Fraction(observed_numerator - upper_numerator, denominator))
                            count += 1
    assert max_residual_gap > 1
    assert max_positive_distance_excess == Fraction(T, T + 1)
    return {"cases": count, "distance_bound_passed": True,
            "maximum_residual_difference_q61": str(max_residual_gap),
            "maximum_positive_distance_excess_q61": str(max_positive_distance_excess),
            "scope": "finite arithmetic boundary scan, not an all-input or native proof"}


def main():
    q, epsilon = Fraction(T, T + 1), Fraction(1, F)
    # Different legal initial drives, then identical future drive and clocks.
    dt = F - T
    a, b = step(F, 1, T, dt), step(0, 1, T, dt)
    assert (a, b) == (F, F - T)
    fixed_error = Fraction(abs(a - b), F)
    for _ in range(4):
        a, b = step(a, 1, T, 1), step(b, 1, T, 1)
        assert (a, b) == (F, F - T)
    events = [[0, [0], [[0]], [fixed_error]] for _ in range(4)]
    accepted = GainBound([1], [GainMode([[q]], [epsilon])], q,
                         max_delay=0, sweep_steps=1)
    no_roundoff = GainBound([1], [GainMode([[q]], [0])], q,
                            max_delay=0, sweep_steps=1)
    fixed = {"initial_clock": 1, "common_preparation_dt_micros": dt,
             "prepared_clock": 1 + dt, "states_q61": [a, b],
             "projected_q24": [trunc0(a, F), trunc0(b, F)],
             "persistent_error_q24_lsb": str(fixed_error),
             "with_roundoff": check_trace(accepted, [[fixed_error]], events),
             "without_roundoff": rejection(no_roundoff, [[fixed_error]], events)}

    # Allowed feedback d=projection(state) has exact unit DC gain.
    left, right = step(0, 0, T, 1), step(F, 1, T, 1)
    assert (left, right) == (0, F)
    feedback = {"initial_error": "1", "next_error": "1",
                "mismatched_drives": [0, 1],
                "same_input_bound_is_rejected": rejection(
                    accepted, [[1]], [[0, [0], [[0]], [1]]])}

    # Opposite legal histories can hide fractional states behind projection 0.
    positive = negative = 0
    for _ in range(37):
        positive = step(positive, 1, 1, 1)
        negative = step(negative, -1, 1, 1)
    assert (positive, negative) == (F - 1, -F + 1)
    before = [trunc0(positive, F), trunc0(negative, F)]
    positive, negative = step(positive, 2, 1, 1), step(negative, 2, 1, 1)
    after = [trunc0(positive, F), trunc0(negative, F)]
    assert before == [0, 0] and after == [1, 0]
    projection = {"preparation_steps": 37, "projected_before": before,
                  "projected_after_common_drive_2": after,
                  "full_state_after_q61": [positive, negative]}
    zero = step(F, 0, T, 1)
    assert abs(zero) <= q * F and zero < F
    sources = ("codex-rs/hepta-neuron/src/temporal_trace_v2.rs",
               "codex-rs/hepta-neuron/src/cell_owner.rs",
               "codex-rs/hepta-neuron/src/cell_journal.rs",
               "codex-rs/hepta-neuron/src/cell_mixed.rs",
               "tools/hcsn/cell_graph_20261229/gain_bounds.py")
    result = {"schema": "hepta.cell.temporal-v2-incremental-witness.v1",
              "scope": "exact bigint definition and existing comparison checker; no Rust, HIA or production graph execution",
              "q": str(q), "roundoff_q24_lsb": str(epsilon),
              "steady_radius_q24_lsb": str(accepted.steady_radius),
              "boundary_scan": boundary_scan(), "reachable_fixed_points": fixed,
              "unit_feedback": feedback, "hidden_projection": projection,
              "zero_drive": {"old_q61": F, "next_q61": zero,
                             "origin_bound_without_disturbance_holds": True},
              "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                for name in sources},
              "example_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    print(json.dumps(result, indent=2) + "\n", end="")


if __name__ == "__main__":
    main()
