"""Independent integer and floating-point qualification of real HIA outputs.

Run explicitly with --hepta-source and a fresh --output directory. No native
availability skip, numerical fallback, optimizer or GPU training is used.
"""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import time

import numpy as np

from .native import COEFFICIENT_NAMES, NativeHCSN, Q24


def _trunc(numerator):
    return (abs(numerator) // Q24) * (-1 if numerator < 0 else 1)


def _nearest(value):
    return int(round(float(value) * Q24))


def _renewal_oracle(boundary, ready, coefficients):
    """Python arbitrary-precision arithmetic, independently packed by channel."""
    result = []
    for index, (b, a) in enumerate(zip(boundary, ready)):
        b, a = _nearest(b), _nearest(a)
        db, g, rb, da, ra = [math.floor(float(coefficients[k][index]) * Q24)
                             for k in COEFFICIENT_NAMES]
        result.append(((db * b + g * a + rb * Q24) // Q24,
                       (da * a + ra * Q24) // Q24))
    return np.array(result, dtype=np.int64)


def _upstream_coefficients(drives, times):
    """Scalar math transcription of the pinned original Erlang channel formula."""
    d1, s = Fraction(5, 9), Fraction(2, 3)
    d2 = (1 + 4 * d1) / 9
    r = (3 * d2 - s * d1) / (3 - s)
    j, k = 2 * (d2 - r), 1 + 2 * (1 - d2)
    w = 3 * j / 5
    u = (j + 6 * w) / 5
    b = (k / 2 + u - w) / 3
    a = k / 4 - b - u
    ca, cu, cw = float(a / b), float(u / b), float(w / b)
    rows = []
    for drive, time_pre in zip(drives, times):
        x, dt = 0.825 - drive, 0.05 + 0.95 / (1 + math.exp(-time_pre))
        y = max(0, x)
        z, gap = math.exp(-y), -math.expm1(-y)
        call = gap * gap * (ca * (2 + z) + cu * (3 + 2 * z + z * z))
        call += cw * (y * z ** 4 - gap)
        call = min(1, max(0, call))
        put = (1 + 3 * y) * math.exp(-3 * y)
        hit = (0.625 + 0.5 * y) * z * z if x >= 0 else 1 - 0.375 * math.exp(2 * x)
        lam = 0.5 + hit
        equilibrium = 0.5 / lam
        steady = (3 * call + 9 * put + 4 * equilibrium * hit) / 16
        db, da = math.exp(-0.75 * dt), math.exp(-lam * dt)
        rate_gap = (lam - 0.75) * dt
        blend = (1 + rate_gap * (-0.5 + rate_gap * (1 / 6 - rate_gap / 24))
                 if abs(rate_gap) < 1e-4 else -math.expm1(-rate_gap) / rate_gap)
        g = 0.75 * 0.25 * hit * dt * db * blend
        rb = -math.expm1(-0.75 * dt) * steady - g * equilibrium
        ra = -math.expm1(-lam * dt) * equilibrium
        rows.append((db, g, rb, da, ra))
    return {name: np.array([row[i] for row in rows]) for i, name in enumerate(COEFFICIENT_NAMES)}


def qualify(output, hepta_source):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    protocol = {"schema": "hepta.hcsn.stem-cell.native-test.v1", "seed": 20261229,
                "renewal_widths": [1, 7, 64, 4096], "trajectory_steps": 512,
                "trajectory_width": 7, "head_shapes": [[3, 1], [7, 7], [11, 64], [3, 511], [1, 512]],
                "lowpass_values": 257, "bitwise_integer_parity_required": True,
                "trajectory_error_budget": "propagate |A| error + [4,3]/2^24",
                "readout_error_budget": "sum (|w|+|x|)/(2Q)+D/(4Q^2)+3/(2Q)",
                "lowpass_error_budget": "10/2^24 for inputs in [-8,8]",
                "GPU_training": False, "optimizer_steps": 0}
    (root / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    report = {"schema": "hepta.hcsn.stem-cell.native-result.v1", "status": "running", "checks": []}
    native = None
    start = time.monotonic()

    def require(condition, label, **values):
        if not bool(condition):
            raise AssertionError(label + ": " + repr(values))
        report["checks"].append({"name": label, "passed": True, **values})

    try:
        native = NativeHCSN(root / "native", hepta_source=hepta_source)
        random = np.random.default_rng(protocol["seed"])
        cases, max_state_error = 0, 0.0
        for width in protocol["renewal_widths"]:
            before_b, before_a = random.random(width), random.random(width)
            parts_b, parts_a = random.dirichlet(np.ones(4), width), random.dirichlet(np.ones(3), width)
            coefficients = dict(db=parts_b[:, 0], g=parts_b[:, 1], rb=parts_b[:, 2],
                                da=parts_a[:, 0], ra=parts_a[:, 1])
            expected = _renewal_oracle(before_b, before_a, coefficients)
            b, a = native.step(before_b, before_a, coefficients)
            actual = np.rint(np.column_stack((b, a)) * Q24).astype(np.int64)
            require(np.array_equal(actual, expected), "renewal_integer_parity", width=width)
            float_b = coefficients["db"] * before_b + coefficients["g"] * before_a + coefficients["rb"]
            float_a = coefficients["da"] * before_a + coefficients["ra"]
            error = float(max(np.max(np.abs(b - float_b)), np.max(np.abs(a - float_a))))
            require(error <= 4.5 / Q24, "renewal_float64_bound", width=width,
                    error=error, bound=4.5 / Q24)
            cases += 2 * width
            max_state_error = max(max_state_error, error)

        width = protocol["trajectory_width"]
        b = np.full(width, 0.375)
        a = np.full(width, 0.5)
        float_b, float_a = b.copy(), a.copy()
        bound_b, bound_a = np.zeros(width), np.zeros(width)
        peak_error, peak_bound = 0.0, 0.0
        for tick in range(protocol["trajectory_steps"]):
            drives = np.linspace(-1.4, 2.1, width) + 0.7 * math.sin(tick / 17)
            times = np.linspace(-5, 5, width) + 0.4 * math.cos(tick / 13)
            coefficients = _upstream_coefficients(drives, times)
            expected = _renewal_oracle(b, a, coefficients)
            b, a = native.step(b, a, coefficients)
            actual = np.rint(np.column_stack((b, a)) * Q24).astype(np.int64)
            if not np.array_equal(actual, expected):
                raise AssertionError("upstream trajectory integer mismatch at " + str(tick))
            db, g, rb, da, ra = [coefficients[k] for k in COEFFICIENT_NAMES]
            float_b, float_a = db * float_b + g * float_a + rb, da * float_a + ra
            bound_b, bound_a = db * bound_b + g * bound_a + 4 / Q24, da * bound_a + 3 / Q24
            errors = np.maximum(np.abs(b - float_b), np.abs(a - float_a))
            if np.any(np.abs(b - float_b) > bound_b) or np.any(np.abs(a - float_a) > bound_a):
                raise AssertionError("upstream trajectory error exceeded propagated bound")
            peak_error = max(peak_error, float(errors.max()))
            peak_bound = max(peak_bound, float(np.maximum(bound_b, bound_a).max()))
        require(True, "upstream_renewal_512_step_trajectory", steps=512, channels=width,
                max_abs_error=peak_error, propagated_bound=peak_bound, bitwise_integer_parity=True)

        max_head_error = 0.0
        for rows, columns in protocol["head_shapes"]:
            features = random.uniform(-2, 2, columns)
            weights = random.uniform(-1, 1, (rows, columns))
            bias = random.uniform(-0.5, 0.5, rows)
            originals = (features.tobytes(), weights.tobytes(), bias.tobytes())
            expected = [_trunc(_nearest(offset) * Q24 + sum(_nearest(w) * _nearest(x)
                         for w, x in zip(row, features))) for row, offset in zip(weights, bias)]
            actual = native.readout(features, weights, bias)
            require(np.array_equal(np.rint(actual * Q24).astype(np.int64), expected),
                    "signed_dense_readout_integer_parity", rows=rows, columns=columns)
            error = np.abs(actual - (weights @ features + bias))
            bound = (np.sum(np.abs(weights) + np.abs(features), axis=1) / (2 * Q24)
                     + columns / (4 * Q24 ** 2) + 1.5 / Q24)
            require(np.all(error <= bound), "dense_readout_float64_bound",
                    max_abs_error=float(error.max()), max_bound=float(bound.max()))
            require(originals == (features.tobytes(), weights.tobytes(), bias.tobytes()),
                    "native_readout_preserves_supplied_parameters")
            edited = weights.copy()
            edited[0, 0] += 0.375
            changed = native.readout(features, edited, bias)
            require(abs((changed[0] - actual[0]) - 0.375 * features[0]) <= 3 / Q24,
                    "actual_edited_weight_reaches_native_output")
            max_head_error = max(max_head_error, float(error.max()))

        previous = random.uniform(-8, 8, protocol["lowpass_values"])
        source = random.uniform(-8, 8, previous.size)
        decay = np.linspace(0, 1, previous.size)
        expected = [_trunc(_nearest(d) * _nearest(a) + (Q24 - _nearest(d)) * _nearest(b))
                    for a, d, b in zip(previous, decay, source)]
        actual = native.lowpass(previous, decay, source)
        require(np.array_equal(np.rint(actual * Q24).astype(np.int64), expected),
                "signed_lowpass_integer_parity", values=previous.size)
        lowpass_error = float(np.max(np.abs(actual - (decay * previous + (1 - decay) * source))))
        require(lowpass_error <= 10 / Q24, "lowpass_float64_bound",
                max_abs_error=lowpass_error, bound=10 / Q24)

        valid = {key: np.array([0.0]) for key in COEFFICIENT_NAMES}
        invalid_calls = [lambda: native.step(np.array([-1 / Q24]), np.array([0.0]), valid),
                         lambda: native.step(np.array([0.0]), np.array([0.0]), {**valid, "db": np.array([float("nan")])}),
                         lambda: native.step(np.array([0.0]), np.array([0.0]), {**valid, "db": np.array([1.0]), "g": np.array([1.0])}),
                         lambda: native.readout(np.array([1.0]), np.ones((1, 2)), np.zeros(1)),
                         lambda: native.readout(np.full(512, 8.0), np.full((1, 512), 8.0), np.zeros(1)),
                         lambda: native.lowpass(np.array([0.0]), np.array([-1e-20]), np.array([0.0])),
                         lambda: native.lowpass(np.array([0.0]), np.array([1.01]), np.array([0.0]))]
        for call in invalid_calls:
            before = dict(native.native_calls)
            try:
                call()
            except ValueError:
                pass
            else:
                raise AssertionError("invalid input entered a native call")
            require(before == native.native_calls, "invalid_request_rejected_before_native_dispatch")
        report.update(status="passed", native_calls=dict(native.native_calls),
                      integer_state_components=cases + 512 * width * 2,
                      max_one_step_state_error=max_state_error, max_head_error=max_head_error,
                      max_trajectory_error=peak_error, max_lowpass_error=lowpass_error)
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        if native is not None:
            native.write_observations()
            report["identity"] = native.identity
        report["elapsed_seconds"] = time.monotonic() - start
        (root / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hepta-source", required=True)
    options = parser.parse_args()
    result = qualify(options.output, options.hepta_source)
    print(json.dumps({key: value for key, value in result.items() if key not in ("checks", "identity")}, indent=2))
