#!/usr/bin/env python3
"""Finite epoch/Q24 controls. No native owner, source authority or admission API."""

import argparse
import hashlib
import json
import platform
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

Q = 1 << 24


def solve(a, b):
    """Tiny exact Gaussian solve for control fixtures only."""
    n, k = len(a), len(b[0])
    rows = [list(map(F, x)) + list(map(F, y)) for x, y in zip(a, b)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        divisor = rows[j][j]
        rows[j] = [v / divisor for v in rows[j]]
        for i in range(n):
            if i != j:
                factor = rows[i][j]
                rows[i] = [u - factor * v for u, v in zip(rows[i], rows[j])]
    return [row[n:n + k] for row in rows]


def matmul(a, b):
    return [[sum(x * y for x, y in zip(row, column)) for column in zip(*b)] for row in a]


def add(a, b):
    return [[u + v for u, v in zip(x, y)] for x, y in zip(a, b)]


def sub(a, b):
    return [[u - v for u, v in zip(x, y)] for x, y in zip(a, b)]


def scale(a, value):
    return [[value * v for v in row] for row in a]


def zeros(rows, columns):
    return [[0] * columns for _ in range(rows)]


def round_away(value):
    """Nearest integer, exact half ties away from zero, as Rust f64::round."""
    sign = -1 if value < 0 else 1
    positive = abs(F(value))
    return sign * ((2 * positive.numerator + positive.denominator) // (2 * positive.denominator))


def trunc(value):
    value = F(value)
    return (-1 if value < 0 else 1) * (abs(value.numerator) // value.denominator)


def quantize(a):
    return [[round_away(value) for value in row] for row in a]


def moments(events, width, outputs):
    gram, rhs = zeros(width, width), zeros(width, outputs)
    for _, x, y in events:
        gram = add(gram, [[u * v for v in x] for u in x])
        rhs = add(rhs, [[u * v for v in y] for u in x])
    return gram, rhs


class SyntheticEpochState:
    """Explicitly a finite reference. Retains all fixture events for replay.

    No private production batches, remote witnesses, permissions, or event
    authenticity are constructed. A change of semantics requires a new state.
    """

    def __init__(self, semantics, prior_raw, ridge_raw, max_events=1024):
        self.semantics = semantics
        self.prior_raw = [list(row) for row in prior_raw]
        self.width, self.outputs = len(prior_raw), len(prior_raw[0])
        self.ridge_raw, self.max_events = ridge_raw, max_events
        self.a = [[ridge_raw * Q * int(i == j) for j in range(self.width)] for i in range(self.width)]
        self.b = scale(prior_raw, ridge_raw)
        self.deployed = [list(row) for row in prior_raw]
        self.residual = zeros(self.width, self.outputs)
        self.events = []

    def append(self, semantics, events):
        if semantics != self.semantics or not 1 <= len(events) <= 256:
            raise ValueError("fixture semantics or bounded batch")
        ids = {row[0] for row in self.events}
        incoming = set()
        if len(self.events) + len(events) > self.max_events:
            raise ValueError("fixture event capacity")
        for event_id, x, y in events:
            if event_id in ids or event_id in incoming:
                raise ValueError("fixture duplicate event")
            if len(x) != self.width or len(y) != self.outputs:
                raise ValueError("fixture shape")
            if any(type(v) is not int or abs(v) > 8 * Q for v in x):
                raise ValueError("fixture input domain")
            if y.count(Q) != 1 or any(v not in (0, Q) for v in y):
                raise ValueError("fixture one-hot target")
            incoming.add(event_id)
        gram, rhs = moments(events, self.width, self.outputs)
        new_a, new_b = add(self.a, gram), add(self.b, rhs)
        # R = Q B - A W_raw. Preserve this residual across every Q24 emission.
        corrected_rhs = sub(add(self.residual, scale(rhs, Q)), matmul(gram, self.deployed))
        correction = solve(new_a, corrected_rhs)
        exact_raw = add(self.deployed, correction)
        direct_raw = solve(new_a, scale(new_b, Q))
        assert exact_raw == direct_raw
        # Quantize the final absolute coefficient, not the signed correction.
        new_deployed = quantize(exact_raw)
        new_residual = sub(scale(new_b, Q), matmul(new_a, new_deployed))
        self.a, self.b = new_a, new_b
        self.deployed, self.residual = new_deployed, new_residual
        self.events.extend(events)
        return exact_raw

    def fingerprint(self):
        payload = (self.semantics, self.prior_raw, self.ridge_raw, self.max_events,
                   self.a, self.b, self.deployed, self.residual, self.events)
        return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def inference_loss(events, parameters):
    """Exact emulation of complete i128 dot then signed division by Q.

    Affine bias is an explicit feature Q. Python integers are not a validation
    of Rust i128 bounds, private batches, output identity, or execution owner.
    """
    affine_loss = native_rule_loss = F(0)
    for _, x, y in events:
        accumulators = matmul([x], parameters)[0]
        for accumulator, target in zip(accumulators, y):
            rounded_output = trunc(F(accumulator, Q))
            if abs(rounded_output) > 8 * Q:
                raise ValueError("fixture output domain")
            affine_loss += (F(accumulator, Q * Q) - F(target, Q)) ** 2
            native_rule_loss += F((rounded_output - target) ** 2, Q * Q)
    return affine_loss, native_rule_loss


def finite_controls():
    rng = random.Random(481203)
    prior = [[Q // 8, -Q // 16], [-Q // 4, Q // 8], [0, 0]]
    state = SyntheticEpochState("frozen-3x2-onehot-with-bias-v1", prior, 3 * Q // 8)
    rounded_precision = [row[:] for row in prior]
    max_raw_drift = 0
    differing_epochs = 0
    max_tail = F(0)
    max_native_gap = F(0)
    all_events = []
    epoch_records = []
    for epoch in range(64):
        events = []
        for j in range(8):
            x = [rng.randrange(-7, 8) * Q // 8, rng.randrange(-7, 8) * Q // 8, Q]
            label = int((x[0] + 2 * x[1] > 0) != (rng.randrange(11) == 0))
            events.append((f"synthetic-{epoch}-{j}", x, [Q * (label == 0), Q * (label == 1)]))
        gram, rhs = moments(events, 3, 2)
        rounded_b = add(matmul(state.a, rounded_precision), scale(rhs, Q))
        rounded_precision = quantize(solve(add(state.a, gram), rounded_b))
        optimum = state.append(state.semantics, events)
        all_events.extend(events)
        data_gram, data_rhs = moments(all_events, 3, 2)
        direct_a = add([[state.ridge_raw * Q * int(i == j) for j in range(3)] for i in range(3)], data_gram)
        direct_b = add(scale(prior, state.ridge_raw), data_rhs)
        assert (state.a, state.b) == (direct_a, direct_b)
        assert quantize(solve(direct_a, scale(direct_b, Q))) == state.deployed
        drift = max(abs(x - y) for xrow, yrow in zip(state.deployed, rounded_precision) for x, y in zip(xrow, yrow))
        max_raw_drift = max(max_raw_drift, drift)
        differing_epochs += int(drift != 0)
        error = sub(state.deployed, optimum)
        affine_gap = sum(u * v for row1, row2 in zip(error, matmul(state.a, error)) for u, v in zip(row1, row2)) / Q**4
        affine_loss, native_rule_loss = inference_loss(all_events, state.deployed)
        tail = abs(native_rule_loss - affine_loss)
        # For one-hot targets and successful raw output in [-8Q,8Q], the
        # native residual magnitude is <=9. This bound is uniform over the
        # declared successful-head comparison set, not arbitrary parameters.
        uniform_tail = len(all_events) * 2 * (F(18, Q) + F(1, Q**2))
        assert tail <= uniform_tail
        native_gap_bound = affine_gap + tail + uniform_tail
        assert native_gap_bound >= 0
        max_tail = max(max_tail, tail)
        max_native_gap = max(max_native_gap, native_gap_bound)
        epoch_records.append({"epoch": epoch + 1, "events": len(all_events),
                              "discard_residual_raw_drift": drift,
                              "affine_gap": str(affine_gap),
                              "actual_tail_magnitude": str(tail),
                              "successful_head_native_gap_bound": str(native_gap_bound)})
    assert differing_epochs > 0 and max_raw_drift > 0
    rejected = 0
    before = state.fingerprint()
    for semantic, events in (("different-feature-v2", [all_events[0]]),
                             (state.semantics, [all_events[0]]),
                             (state.semantics, all_events[:257]),
                             (state.semantics, [("new-invalid", [Q, Q, Q], [0, 0])])):
        try:
            state.append(semantic, events)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("invalid fixture append was accepted")
        assert state.fingerprint() == before
    # Nearest-away rounding is not invariant under integer translation when
    # the unrounded value crosses zero at a half tie.
    absolute, incremental = round_away(F(1, 2)), 1 + round_away(F(-1, 2))
    assert (absolute, incremental) == (1, 0)
    return {"epochs": 64, "events": len(all_events), "width_including_bias": 3,
            "outputs": 2, "exact_residual_matches_recomputed_batch_every_epoch": True,
            "discard_residual_differing_epochs": differing_epochs,
            "discard_residual_max_parameter_drift_raw_Q24": max_raw_drift,
            "max_actual_affine_native_tail": str(max_tail),
            "max_successful_head_native_gap_bound": str(max_native_gap),
            "transactional_invalid_fixture_appends": rejected,
            "signed_half_tie": {"round_absolute": absolute, "old_plus_round_delta": incremental},
            "epoch_records": epoch_records}


def run():
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    result = finite_controls()
    return {"status": "finite controls passed", "controls": result,
            "elapsed_ns": time.perf_counter_ns() - started,
            "process_cpu_ns": time.process_time_ns() - cpu_started,
            "timing_scope": "controls including full replay checks; excludes imports and serialization",
            "python": sys.version, "platform": platform.platform(),
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "repository_base": "28ab14068e9510ecf18d7275f820d7d50d94d1c0",
            "prior_proof_commit": "fe857308613be1b29d3c215c8ec4803477a7f65f",
            "q24_rule_source_commit": "577634d402e8bed8c7e67c8d07b99b80752bb16f",
            "q24_rule_source_path": "codex-rs/hepta-neuron/src/cell_head.rs",
            "native_rust_executed": False, "gpu_used": False,
            "external_models_called": False, "production_authority": False,
            "scope": "Synthetic fixed-feature finite algebra and Q24-rule emulation. No actual teacher, cross-user transfer, independent task utility, speedup, runtime admission, or PoUW evidence."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = run()
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "controls"}, indent=2))
    print(json.dumps({k: v for k, v in receipt["controls"].items() if k != "epoch_records"}, indent=2))
