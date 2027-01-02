"""Deterministic qualification of the new count-frame numerical consumer.

Existing native tests are not executed. The eight old byte fixtures remain
reference fixtures, even where an earlier report records equal native outputs.
"""

import argparse
import base64
from collections import Counter
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
import sys
import time

from tools.hcsn.count_posterior_consumer_20270102.readout import read_count_frame
from tools.hcsn.continuous_prior_reference_20261231.continuous_count import ContinuousCountBayes
from tools.hcsn.continuous_prior_reference_20261231 import path_oracle


ROOT = Path(__file__).resolve().parents[3]
# The frozen long-pattern oracle uses its original local import convention.
sys.path.insert(0, str(ROOT / "tools/hcsn/continuous_prior_reference_20261231"))
from tools.hcsn.continuous_prior_reference_20261231 import long_pattern_oracle


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frame_from_paths(history):
    """Exhaust all hidden paths, without propagating a previous count table."""
    t = len(history)
    counts = Counter()
    if t == 0:
        counts[(0, 0, 0)] = counts[(1, 0, 0)] = 1
    else:
        for hidden in product((0, 1), repeat=t):
            flips = sum(a != b for a, b in zip(hidden, hidden[1:]))
            correct = sum(a == b for a, b in zip(hidden, history, strict=True))
            counts[(hidden[-1], flips, correct)] += 1
    raw = bytearray(66688)
    raw[:4] = b"PCT1"
    struct.pack_into("<7I", raw, 4, 1, 1, t, 66560, 64, 2, 64)
    raw[64:64 + t] = bytes(history)
    for (sign, flips, correct), count in counts.items():
        struct.pack_into("<Q", raw, 128 + 8 * ((sign * 64 + flips) * 65 + correct), count)
    return bytes(raw)


def coordinates(t):
    return ([(sign, 0, 0) for sign in (0, 1)] if not t else
            [(sign, flips, correct) for sign in (0, 1)
             for flips in range(t) for correct in range(t + 1)])


def read(raw, history, shapes, horizon):
    return read_count_frame(
        raw, expected_history=history, expected_frame_sha256=sha(raw), horizon=horizon,
        **dict(zip(("p_alpha", "p_beta", "h_alpha", "h_beta"), shapes, strict=True)),
    )


def long_reference(history, case, shapes):
    """Independent run-count formula and signed polynomial integration."""
    t = len(history)
    counts = long_pattern_oracle.counts(t, case["pattern"], case["first"], last=case["symbol"])
    pa, pb, ha, hb = shapes
    moment = path_oracle.moment
    scale = 2 * moment(pa, pb, 0, 0, True) * moment(ha, hb, 0, 0, False)
    trial = t - 1
    raw_joint, next_plus = {}, Fraction()
    for (sign, flips, correct), count in counts.items():
        hp = moment(ha, hb, flips, trial - flips, False)
        pp = moment(pa, pb, correct, t - correct, True)
        raw_joint[(sign, flips, correct)] = count * hp * pp / scale
        stay = moment(ha, hb, flips, trial - flips + 1, False)
        flip = moment(ha, hb, flips + 1, trial - flips, False)
        same = moment(pa, pb, correct + 1, t - correct, True)
        other = moment(pa, pb, correct, t - correct + 1, True)
        next_plus += count * (stay * (same if sign else other)
                              + flip * (other if sign else same)) / scale
    evidence = sum(raw_joint.values(), Fraction())
    return dict(joint={key: value / evidence for key, value in raw_joint.items()},
                evidence=evidence, forecast_plus=next_plus / evidence)


def run():
    start = time.monotonic()
    counts = Counter()
    max_error = Fraction()
    rows = []

    def check(condition, label):
        counts["assertions"] += 1
        if not condition:
            raise AssertionError(label)

    def compare(got, want, label, signed):
        nonlocal max_error
        t = len(got.history)
        for key, value, stored in zip(coordinates(t), got.joint, got.reference_state.masses, strict=True):
            oracle_key = (2 * key[0] - 1, key[1], key[2]) if signed else key
            check(value == want["joint"].get(oracle_key, Fraction()), label + " joint")
            error = abs(Fraction.from_float(stored) - value)
            max_error = max(max_error, error)
            check(error <= value * Fraction(1, 1 << 53), label + " RNE state bound")
            if value:
                check(value >= Fraction(1, 1 << 317) and stored > 0, label + " positive normal state")
        for name in ("evidence", "forecast_plus", "posterior_plus", "posterior_p_mean",
                     "posterior_h_mean", "covariance_p_sign", "covariance_h_sign", "covariance_p_h"):
            if name in want:
                check(getattr(got, name) == want[name], label + " " + name)
        check(got.reference_state.cursor == t, label + " unchanged cursor")
        check(abs(sum(map(Fraction.from_float, got.reference_state.masses)) - 1)
              <= Fraction(1, 1 << 53), label + " total stored mass")

    profiles = ((1, 1, 1, 1), (2, 3, 4, 5), (8, 1, 1, 8))
    for shapes in profiles:
        model = ContinuousCountBayes(6, *shapes)
        for t in range(6):
            for history in product((0, 1), repeat=t):
                raw = frame_from_paths(history)
                got = read(raw, history, shapes, 6)
                want = path_oracle.snapshot(tuple(2 * y - 1 for y in history), shapes)
                compare(got, want, "short", True)
                counts["short_frame_reads"] += 1
                counts["oracle_hidden_paths"] += want["enumerated_paths"]
                for symbol in (0, 1):
                    step = model.step(2 * symbol - 1, got.reference_state)
                    following = path_oracle.snapshot(tuple(2 * y - 1 for y in history + (symbol,)), shapes)
                    check(abs(Fraction.from_float(step.forecast_plus) - got.forecast_plus)
                          <= Fraction(1, 10 ** 12), "real reference forecast consumption")
                    for key, mass in zip(coordinates(t + 1), step.state.masses, strict=True):
                        value = following["joint"].get((2 * key[0] - 1, key[1], key[2]), Fraction())
                        check(abs(Fraction.from_float(mass) - value) <= Fraction(1, 10 ** 12),
                              "real reference next-state consumption")
                    counts["original_reference_step_calls"] += 1
                    counts["oracle_hidden_paths"] += following["enumerated_paths"]

    fixture_path = ROOT / "research/cell_system_review_20261231/pred_count_kernel/REFERENCE_FIXTURES_R0.json"
    fixture_raw = fixture_path.read_bytes()
    check(sha(fixture_raw) == "d8b06772203664aaf6139de22466b9b4112c2e6257f46d749f50e17b9bd00207",
          "original frozen fixture bytes")
    fixtures = json.loads(fixture_raw)
    for case in fixtures["cases"]:
        entry = case["expected"]
        raw = base64.b64decode(entry["content"], validate=True)
        check(len(raw) == entry["bytes"] and sha(raw) == entry["sha256"], "original frame pin")
        t = struct.unpack_from("<I", raw, 12)[0]
        history = tuple(raw[64:64 + t])
        for shapes in profiles:
            got = read(raw, history, shapes, 64)
            want = long_reference(history, case, shapes)
            compare(got, want, case["id"], False)
            counts["frozen_reference_frame_reads"] += 1
            rows.append(dict(case=case["id"], cursor=t, shapes=list(shapes), frame_sha256=sha(raw),
                             evidence=str(got.evidence), forecast_plus=str(got.forecast_plus),
                             posterior_plus=str(got.posterior_plus), model_id=got.model_id))
            if t == 64:
                try:
                    ContinuousCountBayes(64, *shapes).step(1, got.reference_state)
                except ValueError:
                    counts["original_horizon_rejections"] += 1
                else:
                    raise AssertionError("readout must not extend original horizon")

    history = (0, 1, 1)
    original = frame_from_paths(history)
    guards = []
    for offset, value, width, label in (
        (0, 0, 4, "magic"), (4, 2, 4, "ABI"), (8, 0, 4, "commit"),
        (12, 2, 4, "cursor"), (16, 1, 4, "payload"), (20, 65, 4, "horizon"),
        (24, 3, 4, "planes"), (28, 32, 4, "counter_bits"), (32, 1, 4, "reserved"),
        (64, 1, 1, "history"), (67, 1, 1, "unused_history"),
        (66680, 1, 8, "inactive_count"), (128, 1 << 63, 8, "plane_overflow"),
    ):
        raw = bytearray(original)
        raw[offset:offset + width] = value.to_bytes(width, "little")
        guards.append((label, bytes(raw), history, sha(bytes(raw)), {}))
    # Preserve legal domain and both plane totals while lying about reachability.
    counterfeit = bytearray(original)
    nonzero = next(i for i in range(4160) if struct.unpack_from("<Q", counterfeit, 128 + 8 * i)[0])
    target = next(i for i in range(3 * 65) if i % 65 <= 3 and
                  struct.unpack_from("<Q", counterfeit, 128 + 8 * i)[0] == 0)
    n = struct.unpack_from("<Q", counterfeit, 128 + 8 * nonzero)[0]
    struct.pack_into("<Q", counterfeit, 128 + 8 * nonzero, n - 1)
    struct.pack_into("<Q", counterfeit, 128 + 8 * target, 1)
    guards.extend([
        ("unreachable_conserving_table", bytes(counterfeit), history, sha(bytes(counterfeit)), {}),
        ("truncated", original[:-1], history, sha(original[:-1]), {}),
        ("oversized", original + b"\0", history, sha(original + b"\0"), {}),
        ("mutable_buffer", bytearray(original), history, sha(original), {}),
        ("wrong_pin", original, history, "0" * 64, {}),
        ("uppercase_pin", original, history, sha(original).upper(), {}),
        ("boolean_history", original, (False, 1, 1), sha(original), {}),
        ("mutable_history", original, list(history), sha(original), {}),
        ("exhausted_config", original, history, sha(original), {"horizon": 2}),
        ("shape_zero", original, history, sha(original), {"p_alpha": 0}),
        ("shape_bool", original, history, sha(original), {"h_beta": True}),
    ])
    rejected = []
    for label, raw, prefix, pin, kwargs in guards:
        before = bytes(raw)
        try:
            read_count_frame(raw, expected_history=prefix, expected_frame_sha256=pin, **kwargs)
        except (ValueError, ArithmeticError) as error:
            rejected.append(dict(case=label, error_type=type(error).__name__, reason=str(error)))
            check(bytes(raw) == before, "rejection is read-only")
        else:
            raise AssertionError("missing rejection: " + label)
    changed = read(original, history, profiles[1], 64)
    parent = read(original, history, profiles[0], 64)
    check(changed.model_id != parent.model_id and changed.joint != parent.joint,
          "new prior retains frame but changes normalized posterior and model")
    try:
        ContinuousCountBayes().step(1, changed.reference_state)
    except ValueError:
        counts["model_mismatch_rejections"] += 1
    else:
        raise AssertionError("new prior state accepted by old model")
    plugin = ((1 - parent.posterior_h_mean) * parent.posterior_p_mean
              + parent.posterior_h_mean * (1 - parent.posterior_p_mean))
    plugin = parent.posterior_plus * plugin + (1 - parent.posterior_plus) * (1 - plugin)
    check(plugin != parent.forecast_plus, "joint correlations cannot be replaced by three means")
    return dict(schema="hepta.count-posterior-consumer.qualification.v1", status="passed",
                counts=dict(counts), guard_rejections=rejected, frozen_reference_rows=rows,
                maximum_reference_state_absolute_rounding_error=str(max_error),
                joint_correlation_counterexample=dict(history=list(history),
                    exact_forecast=str(parent.forecast_plus), plug_in_three_means=str(plugin)),
                prior_native_panel_reexecuted=False, new_native_calls=0, business_owner_writes=0,
                data_scope="synthetic enumerated frames and frozen reference bytes; no restored native buffers",
                elapsed_seconds_before_result_serialization=time.monotonic() - start)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "output_bytes": args.output.stat().st_size}, sort_keys=True))


if __name__ == "__main__":
    main()
