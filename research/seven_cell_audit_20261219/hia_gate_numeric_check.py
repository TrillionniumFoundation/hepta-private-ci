#!/usr/bin/env python3
"""Exact research checks for the frozen MEM Q12 arithmetic and paired margins."""

import argparse
import ctypes
from datetime import datetime, timezone
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

Q = 4096
OFFSET = 1 << 40
DOT_MAX = 512 * Q * 32768
INVALID = 0xFFFFFFFF
PINS = {
    "dot": (
        "1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d",
        "b10d1608e63ac6239e90aa35b16a4563a290617e59f132764db9075857f35d49",
    ),
    "clip": (
        "4923702d72e85bbe6e4a3f1e17efc37da0700180c94058eb5b23b3863f69693a",
        "7293b989207aacc712c049c420d164a5db0775abbdd28097ef51d93fa671d1bb",
    ),
    "logits": (
        "2473fd69206e41c010d6659589e9f98067936a42937cbd5e9917be198a1ff53f",
        "b9abca2acb232b7a238c2a6a680b326ae1ea7c56e80e5292115dbd9c8f82c431",
    ),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def clamp(value, bound):
    return max(-bound, min(bound, value))


def words(values):
    return struct.pack("<" + "Q" * len(values), *[v & ((1 << 64) - 1) for v in values])


def shorts(values):
    return struct.pack("<" + "h" * len(values), *values)


def unpack(data, kind="Q"):
    return struct.unpack("<" + kind * (len(data) // 8), data)


class Native:
    def __init__(self, sources, libraries):
        self.handles, self.functions = [], {}
        self.calls = dict.fromkeys(PINS, 0)
        self.rejected = 0
        for phase, (source_sha, library_sha) in PINS.items():
            name = "memory_cell_q12_" + phase
            require(
                sha(sources / "hia" / (name + ".hepta")) == source_sha, name + " source"
            )
            library = libraries / ("libcodex_hia_" + name + ".so")
            require(sha(library) == library_sha, name + " binary")
            handle = ctypes.CDLL(str(library.resolve()))
            self.handles.append(handle)
            fn = getattr(handle, "codex_hia_" + name)
            fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
            fn.restype = ctypes.c_uint64
            self.functions[phase] = fn

    def call(self, phase, source, output, workspace, reject=False):
        original = (source, output, workspace)
        buffers = [
            ctypes.create_string_buffer(b"\xa7" * 16 + v + b"\xa7" * 16)
            for v in original
        ]
        args = [
            item
            for buf, raw in zip(buffers, original)
            for item in (ctypes.addressof(buf) + 16, len(raw))
        ]
        status = self.functions[phase](*args)
        self.calls[phase] += 1
        after = []
        for buf, raw in zip(buffers, original):
            data = bytes(buf)
            require(
                data[:16] == b"\xa7" * 16
                and data[16 + len(raw) : 32 + len(raw)] == b"\xa7" * 16,
                "buffer guard",
            )
            after.append(data[16 : 16 + len(raw)])
        require(after[0] == source, "source changed")
        if reject:
            require(
                status == INVALID and tuple(after) == original,
                "rejection changed state",
            )
            self.rejected += 1
        else:
            require(status == len(output), "phase return length")
        return after[1], after[2]

    def scalar(self, feature, weight, bias, tails, tail_biases):
        hidden, retained = self.call(
            "dot", shorts([weight]), bytes(16), shorts([feature])
        )
        require(retained == shorts([feature]), "dot changed input")
        hidden, _ = self.call("clip", shorts([bias]), hidden, b"")
        logits, after = self.call(
            "logits", shorts(tails + tail_biases), bytes(8 * len(tails)), hidden
        )
        require(after[:8] == hidden[:8], "logits changed hidden")
        values = unpack(logits, "q")
        require(
            unpack(after)[1] == sum((z >= 0) << k for k, z in enumerate(values)),
            "bitset",
        )
        return values


def exact_bounds(native):
    product = Q * 32768
    first, last = 513 * product, 1025 * product
    require(
        OFFSET - last > 0 and OFFSET + last + 2048 < (1 << 64), "unsigned intermediate"
    )
    require(max(first + 2048, last) < (1 << 63), "signed intermediate")
    require(2 * 512 * 1024 == 1048576, "dot buffer cap")
    for feature in (-Q, Q):
        source = shorts([-32768]) * (512 * 1024)
        inputs = shorts([feature]) * 512
        hidden, kept = native.call("dot", source, bytes(8200), inputs)
        require(
            kept == inputs
            and unpack(hidden) == (OFFSET - 512 * feature * 32768,) * 1024 + (0,),
            "maximum dot",
        )
        hidden, _ = native.call("clip", shorts([-32768]) * 1024, hidden, b"")
        expected = clamp((-512 * feature * 32768 - Q * 32768 + Q // 2) // Q, Q)
        require(unpack(hidden) == (expected & 65535,) * 1024 + (Q,), "maximum hidden")
        logits, after = native.call("logits", shorts([-32768]) * 1025, bytes(8), hidden)
        require(
            unpack(logits, "q") == (-32768 * (1024 * expected + Q),), "maximum logit"
        )
        require(after[:-8] == hidden[:-8], "maximum hidden preserved")
    return {
        "dot_abs": DOT_MAX,
        "first_with_bias_abs": first,
        "logit_abs": last,
        "biased_u64_max_plus_half": OFFSET + last + 2048,
        "uniform_error_upper_q12_input_reference": "1",
        "uniform_error_upper_q24_input_reference": "4097",
        "uniform_error_upper_same_clip_reference": "16",
    }


def rounding(native):
    accumulators = [k * Q + r for k in (-Q - 1, -Q, -1, 0, Q - 1, Q) for r in range(Q)]
    worst = F(0)
    for start in range(0, len(accumulators), 1024):
        batch = accumulators[start : start + 1024]
        output, _ = native.call(
            "clip",
            shorts([0] * len(batch)),
            words([OFFSET + a for a in batch] + [0]),
            b"",
        )
        for a, actual in zip(batch, unpack(output)[:-1]):
            expected = clamp((a + Q // 2) // Q, Q)
            require(actual == (expected & 65535), "native half-up/clipping")
            error = abs(F(expected, Q) - clamp(F(a, Q * Q), 1))
            require(error <= F(1, 2 * Q), "hidden half-ULP")
            worst = max(worst, error)
        require(unpack(output)[-1] == Q, "clip phase tail")
    inputs = [k * Q + r for k in (-Q, -1, 0, Q - 1) for r in range(Q)] + [Q * Q]
    for value in inputs:
        rounded = (value + Q // 2) // Q
        require(-Q <= rounded <= Q and abs(rounded * Q - value) <= Q // 2, "Q24 to Q12")
    require(
        (-2049 + 2048) // Q == -1 and int(F(-2049 + 2048, Q)) == 0,
        "truncation counterexample",
    )
    require(
        (2048 + 2048) // Q == 1 and round(F(2048, Q)) == 0, "ties-even counterexample"
    )
    return {
        "hidden_residue_cases": len(accumulators),
        "input_residue_cases": len(inputs),
        "worst_hidden_error": str(worst),
    }


def signed_weights(native):
    count = 0
    for feature in (-Q, 0, Q):
        for start in range(-32768, 32768, 1024):
            weights = list(range(start, start + 1024))
            output, kept = native.call(
                "dot", shorts(weights), bytes(8200), shorts([feature])
            )
            require(
                kept == shorts([feature])
                and unpack(output)
                == tuple(OFFSET + feature * w for w in weights) + (0,),
                "int16 dot sign",
            )
        for start in range(-32768, 32768, 32):
            weights = list(range(start, start + 32))
            hidden = words([feature & 65535, Q])
            output, after = native.call(
                "logits", shorts(weights + [0] * 32), bytes(256), hidden
            )
            require(
                unpack(output, "q") == tuple(feature * w for w in weights),
                "int16 logits sign",
            )
            require(
                after[:8] == hidden[:8]
                and unpack(after)[1]
                == sum((feature * w >= 0) << k for k, w in enumerate(weights)),
                "32-bit sign output",
            )
            count += 32
    return {
        "int16_weights_per_feature": 65536,
        "feature_extremes_and_zero": 3,
        "dot_products": count,
        "logit_products": count,
    }


def propagated(native):
    inputs = (-Q * Q, -Q * Q + Q // 2, -Q // 2, -1, 0, 1, Q // 2, Q * Q - Q // 2, Q * Q)
    weights = (-32768, -Q, -Q // 2, -1, 0, 1, Q // 2, Q, 32767)
    tails = [-32768, 0, 32767]
    count, worst = 0, F(0)
    for x in inputs:
        feature = (x + Q // 2) // Q
        for weight in weights:
            for bias in (-32768, -Q, 0, Q, 32767):
                values = native.scalar(feature, weight, bias, tails, [0, 0, 0])
                real_hidden = clamp(F(x * weight, Q**3) + F(bias, Q), 1)
                q12_hidden = clamp(F(feature * weight, Q**2) + F(bias, Q), 1)
                hidden_bound = min(F(2), (1 + F(abs(weight), Q)) / (2 * Q))
                for tail, value in zip(tails, values):
                    actual, reference = F(value, Q**2), F(tail, Q) * real_hidden
                    error = abs(actual - reference)
                    bound = F(abs(tail), Q) * hidden_bound
                    require(error <= bound, "propagated Q24 error")
                    require(
                        abs(actual - F(tail, Q) * q12_hidden) <= F(abs(tail), 2 * Q**2),
                        "propagated Q12 error",
                    )
                    require(
                        abs(clamp(actual, 8) - clamp(reference, 8))
                        <= min(F(16), bound),
                        "same-clip error",
                    )
                    worst = max(worst, error)
                    count += 1
    return {
        "exact_scalar_logit_comparisons": count,
        "worst_observed_q24_error": str(worst),
    }


def rejections(native):
    for feature in (-4097, 4097):
        native.call("dot", shorts([1]), bytes(16), shorts([feature]), reject=True)
    for accumulator in (OFFSET - DOT_MAX - 1, OFFSET + DOT_MAX + 1):
        native.call("clip", shorts([0]), words([accumulator, 0]), b"", reject=True)
    native.call("clip", shorts([0]), words([OFFSET, 1]), b"", reject=True)
    for hidden in (4097, 61439, 65536):
        native.call("logits", shorts([1, 0]), bytes(8), words([hidden, Q]), reject=True)
    return {"range_or_phase_rejections_without_mutation": native.rejected}


def log1p_interval(value):
    # Positive atanh series; a geometric upper bound includes every omitted term.
    w = value / (2 + value)
    power, total = w, F(0)
    for k in range(24):
        total += power / (2 * k + 1)
        power *= w * w
    return 2 * total, 2 * total + 2 * power / (49 * (1 - w * w))


def binary_nll_interval(logit, label):
    require(
        isinstance(logit, (int, F)) and label in (0, 1) and abs(logit) <= 16,
        "interval evaluation domain",
    )
    logit = F(logit)
    value, term, total = abs(logit), F(1), F(1)
    for k in range(1, 49):
        term *= value / k
        total += term
    tail = term * value / 49 / (1 - value / 50)
    low, high = 1 / (total + tail), 1 / total
    shift = max(F(0), logit) - label * logit
    return shift + log1p_interval(low)[0], shift + log1p_interval(high)[1]


def display_interval(interval):
    values = []
    for value, direction in zip(interval, (ROUND_FLOOR, ROUND_CEILING)):
        with localcontext() as ctx:
            ctx.prec, ctx.rounding = 24, direction
            values.append(str(Decimal(value.numerator) / Decimal(value.denominator)))
    return values


def paired_counterexamples(native):
    source = F(native.scalar(1, -Q // 2, 0, [-Q], [-32768])[0], Q**2)
    candidate = F(native.scalar(1, Q // 2, 0, [Q], [-32768])[0], Q**2)
    reference, endpoint = -8 + F(1, 2 * Q), F(1, 2 * Q)
    require(source == -8 and candidate == -8 + F(1, Q), "two endpoint example")
    require(
        abs(source - reference) == abs(candidate - reference) == endpoint,
        "both endpoint errors",
    )
    old, new = binary_nll_interval(source, 1), binary_nll_interval(candidate, 1)
    delta = (new[0] - old[1], new[1] - old[0])
    require(
        delta[1] + endpoint < 0 and delta[0] + 2 * endpoint > 0,
        "one endpoint unsafe; both hold",
    )
    low, high = binary_nll_interval(F(14), 0), binary_nll_interval(14 + F(2, Q), 0)
    softmax_delta = (high[0] - low[1], high[1] - low[0])
    require(
        softmax_delta[0] > F(1, Q) and softmax_delta[1] <= F(2, Q),
        "softmax needs vector bound",
    )
    raw = F(native.scalar(0, 0, -Q, [-32768], [32767])[0], Q**2)
    require(
        raw == 16 - F(1, Q) and raw - clamp(raw, 8) > 1, "unmatched output clipping"
    )
    flipped = native.scalar(1, -Q // 2, 0, [Q], [0])[0]
    require(flipped == 0 and -F(1, 2 * Q) < 0, "threshold needs a strict logit margin")
    require(F(8) - F(32767, Q) > F(1, 2 * Q), "uncertified float weight range")
    return {
        "equal_reference_logit": str(reference),
        "source_candidate_fixed_logits": [str(source), str(candidate)],
        "each_endpoint_bound": str(endpoint),
        "fixed_binary_nll_delta_interval": display_interval(delta),
        "candidate_only_margin_false_accepts": True,
        "both_endpoint_margin_holds": True,
        "softmax_delta_interval": display_interval(softmax_delta),
        "softmax_coordinate_bound": str(F(1, Q)),
        "unmatched_clip_logit_gap": str(raw - 8),
        "threshold_reference_negative_actual_zero": True,
    }


def gate_transfers():
    checked, accepted = 0, 0
    bound, margin = F(1, 8), F(1, 16)
    for old in (F(k, 4) for k in range(5)):
        for new in (F(k, 4) for k in range(5)):
            for old_error in (F(k, 16) for k in range(-2, 3)):
                for new_error in (F(k, 16) for k in range(-2, 3)):
                    measured_old, measured_new = old + old_error, new + new_error
                    if not (0 <= measured_old <= 1 and 0 <= measured_new <= 1):
                        continue
                    for radius in (F(0), F(1, 32)):
                        for cost in (-F(1, 16), F(0), F(1, 16)):
                            upper = (
                                measured_new - measured_old + 2 * bound + radius + cost
                            )
                            require(
                                new - old + cost <= upper, "two endpoint upper bound"
                            )
                            if upper <= -margin:
                                require(
                                    new - old + cost <= -margin,
                                    "false numerical acceptance",
                                )
                                accepted += 1
                            checked += 1
    require(accepted > 0, "nonvacuous gate checks")
    return {
        "exact_bounded_transfer_cases": checked,
        "accepted_cases": accepted,
        "false_numerical_acceptances": 0,
        "probability_simulation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--libraries", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    require(
        not args.result.exists(), "retain the previous attempt; use a new result name"
    )
    started, wall, cpu = (
        datetime.now(timezone.utc).isoformat(),
        time.perf_counter(),
        time.process_time(),
    )
    result = {
        "schema": "hepta.hia-gate-numeric.v1",
        "started_utc": started,
        "passed": False,
        "failures": [],
        "research_only": True,
        "production_gate_integrated": False,
        "new_full_rust_gate_run": False,
        "confirmation_data_read": False,
        "models_trained": 0,
        "checker_sha256": sha(__file__),
        "freeze_sha256": sha(args.freeze),
    }
    try:
        frozen = json.loads(args.freeze.read_text())
        for name, expected in frozen["files"].items():
            require(
                sha(Path(frozen["workspace"]) / name) == expected,
                "frozen input drift: " + name,
            )
        native = Native(args.sources, args.libraries)
        result["bounds"] = exact_bounds(native)
        result["rounding"] = rounding(native)
        result["signed_weights"] = signed_weights(native)
        result["propagation"] = propagated(native)
        result["rejections"] = rejections(native)
        result["counterexamples"] = paired_counterexamples(native)
        result["gate_transfers"] = gate_transfers()
        result["native_phase_calls"] = native.calls
        for name, expected in frozen["files"].items():
            require(
                sha(Path(frozen["workspace"]) / name) == expected,
                "post-run drift: " + name,
            )
        result["passed"] = True
    except Exception:
        result["failures"].append(traceback.format_exc())
    result["finished_utc"] = datetime.now(timezone.utc).isoformat()
    result["wall_seconds"] = time.perf_counter() - wall
    result["process_cpu_seconds"] = time.process_time() - cpu
    with args.result.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, allow_nan=False), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
