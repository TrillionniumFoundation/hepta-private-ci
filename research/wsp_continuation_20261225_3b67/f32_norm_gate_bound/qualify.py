#!/usr/bin/env python3
"""Once-only synthetic qualification; verifies every F64 reference rounding."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import random
import signal
import struct
import sys
import time
import traceback

sys.dont_write_bytecode = True
ROUNDINGS = 0
SQRT_ROUNDINGS = 0


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact64(bits):
    return F.from_float(struct.unpack("<d", struct.pack("<Q", bits))[0])


def rn64(value):
    """Host conversion is only a proposed answer; exact midpoint checks verify it."""
    global ROUNDINGS
    ROUNDINGS += 1
    if value == 0:
        return F()
    sign = -1 if value < 0 else 1
    value = abs(value)
    answer = float(value)
    bits = struct.unpack("<Q", struct.pack("<d", answer))[0]
    assert 0 < bits < 0x7fefffffffffffff
    left, middle, right = exact64(bits - 1), exact64(bits), exact64(bits + 1)
    low, high = (left + middle) / 2, (middle + right) / 2
    assert low <= value <= high
    assert value not in (low, high) or bits % 2 == 0
    return sign * middle


def sqrt64(value):
    """Verify nearest sqrt through squared exact midpoints, including even ties."""
    global SQRT_ROUNDINGS
    SQRT_ROUNDINGS += 1
    if not value:
        return F()
    assert value > 0 and rn64(value) == value
    proposed = math.sqrt(float(value))
    bits = struct.unpack("<Q", struct.pack("<d", proposed))[0]
    assert 0 < bits < 0x7fefffffffffffff
    left, middle, right = exact64(bits - 1), exact64(bits), exact64(bits + 1)
    low, high = (left + middle) / 2, (middle + right) / 2
    assert low * low <= value <= high * high
    assert value not in (low * low, high * high) or bits % 2 == 0
    return middle


def reduce(values, order):
    values = list(values)
    if order == "reverse":
        values.reverse()
    if order in ("sequential", "reverse"):
        total = F()
        for value in values:
            total = rn64(total + value)
        return total
    while len(values) > 1:
        values = [rn64(values[i] + values[i + 1]) if i + 1 < len(values) else values[i]
                  for i in range(0, len(values), 2)]
    return values[0]


def original_values(raw):
    return [F.from_float(x[0]) for x in struct.iter_unpack("<f", raw)]


def bytes32(values):
    return b"".join(struct.pack("<I", x) for x in values)


def fixtures(seed):
    maximum, tiny, one, negone = 0x7f7fffff, 1, 0x3f800000, 0xbf800000
    rows = [
        ("zero_delta", [one], [one]),
        ("tiny_to_max", [maximum], [tiny]),
        ("max_to_tiny", [tiny], [maximum]),
        ("opposite_extreme", [maximum, tiny], [maximum | 0x80000000, tiny]),
        ("signed_zero_and_tiny", [0x80000000, tiny, 0], [0, 0, one]),
        ("wide_exponent_subtraction", [maximum, maximum], [tiny, 0x80000001]),
        ("act_extent_unchanged", [one] * 512, [one] * 512),
        ("act_extent_sparse", [one + 1] + [one] * 511, [one] * 512),
    ]
    rng = random.Random(seed)
    for index, count in enumerate((1, 2, 8, 32, 128, 512, 128, 512)):
        def word():
            return (rng.randrange(2) << 31) | (rng.randrange(255) << 23) | rng.randrange(1 << 23)
        x, w = [word() for _ in range(count)], [word() for _ in range(count)]
        if not any(v & 0x7fffffff for v in w):
            w[0] = one
        rows.append(("fixed_random_" + str(index), x, w))
    return [(name, bytes32(x), bytes32(w)) for name, x, w in rows]


def serial(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    protocol = json.loads(args.protocol.read_text())
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = {"schema": "hepta.f32-norm-gate-bound-qualification.v1", "passed": False,
              "protocol": pin(args.protocol), "cases": [], "model_calls": 0,
              "checkpoint_reads": 0, "native_calls": 0,
              "actual_legacy_pow_contract_established": False,
              "actual_torch_reduction_contract_established": False}
    try:
        root = args.protocol.resolve().parent
        for name, expected in protocol["source_files"].items():
            assert pin(root / name) == expected, name
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("qualification wall")))
        signal.alarm(protocol["wall_budget_seconds"])
        from gate_bound import (U64, exact_candidate_norm, machine_gate_radius,
                                f32_values, gamma, sqrt_upper)
        rows = fixtures(protocol["fixed_seed"])
        assert len(rows) == protocol["fixed_cases"] == 16
        acceptances = checks = 0
        for name, raw_x, raw_w in rows:
            x, w = original_values(raw_x), original_values(raw_w)
            assert x == f32_values(raw_x) and w == f32_values(raw_w)
            S = sum(((a - b) ** 2 for a, b in zip(x, w)), F())
            D = sum((b * b for b in w), F())
            delta = [rn64(a - b) for a, b in zip(x, w)]
            square = [rn64(v * v) for v in delta]
            reference_square = [rn64(v * v) for v in w]
            assert reference_square == [v * v for v in w]
            for order in protocol["sum_orders"]:
                n, d = reduce(square, order), reduce(reference_square, order)
                assert n >= (1 - gamma(len(w) + 2)) * S
                assert (1 - gamma(len(w) - 1)) * D <= d <= (1 + gamma(len(w) - 1)) * D
                q = rn64(n / d)
                y = sqrt64(q)
                assert (y == 0) == (q == 0)
                bit = struct.unpack("<Q", struct.pack("<d", float(y)))[0]
                limits = [F.from_float(0.005), y, exact64(bit + 1)]
                if bit > 0:
                    limits.append(exact64(bit - 1))
                row_checks = row_accepts = 0
                for limit in limits:
                    exact = exact_candidate_norm(raw_x, raw_w, limit)
                    assert exact["delta_squared"] == S and exact["reference_squared"] == D
                    assert exact["exact_budget_pass"] == (S <= limit * limit * D)
                    for eps in (F(), U64, 2 * U64, F(1, 1000)):
                        accepted = q * (1 - eps) ** 2 <= limit * limit
                        for denom in (None, struct.pack("<d", float(d))):
                            bounded = machine_gate_radius(raw_w, limit,
                                pow_relative_error=eps, fixed_denominator_f64=denom)
                            radius2 = bounded["radius_squared_upper"]
                            assert bounded["radius_upper"] ** 2 >= radius2
                            assert not bounded["pow_contract_established_by_this_function"]
                            if accepted:
                                assert S <= radius2
                                acceptances += 1
                                row_accepts += 1
                            checks += 1
                            row_checks += 1
                result["cases"].append({"fixture": name, "words": len(w), "sum_order": order,
                    "exact_delta_squared": S, "exact_reference_squared": D,
                    "reference_n": n, "reference_d": d, "reference_q": q,
                    "verified_round_to_nearest_sqrt": y, "enclosure_checks": row_checks,
                    "worst_case_error_contract_acceptances": row_accepts})
        refused = 0
        for kwargs in ({}, {"pow_relative_error": None}, {"pow_relative_error": F(1)},
                       {"pow_relative_error": -F(1)}, {"pow_relative_error": 0.0}):
            try:
                machine_gate_radius(bytes32([0x3f800000]), F(1, 200), **kwargs)
            except (ValueError, TypeError):
                refused += 1
            else:
                raise AssertionError("missing or invalid pow contract accepted")
        assert refused == 5
        for value in (F(), F(1, 1 << 600), F(2), F(1 << 300)):
            root = sqrt_upper(value)
            assert root * root >= value
        result.update(passed=True, enclosure_checks=checks,
            worst_case_error_contract_acceptances=acceptances,
            missing_or_invalid_pow_contract_refusals=refused,
            exact_f64_reference_roundings=ROUNDINGS,
            exact_sqrt_reference_roundings=SQRT_ROUNDINGS)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        result["wall_seconds"] = time.monotonic() - started
        result["cpu_seconds"] = time.process_time() - cpu
        target = args.output / "RESULT.json"
        target.write_text(json.dumps(serial(result), ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        print(json.dumps({"passed": result["passed"], "error": result.get("error"),
                          "result": pin(target), "wall_seconds": result["wall_seconds"]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
