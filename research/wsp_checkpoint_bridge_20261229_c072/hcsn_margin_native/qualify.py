#!/usr/bin/env python3
"""Compile and execute the bounded HIA column gate against exact arithmetic.

This component receives externally proved HCSN bounds. No checkpoint, training,
full NDU computation, public MCP route, or universal machine proof is involved.
"""
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import sys

import reference_gate

SCALE = 1 << 15
MAX16 = (1 << 16) - 1
MAX32 = (1 << 32) - 1
MAX64 = (1 << 64) - 1
SEED = 0xC07220261230
REFERENCE_SHA = "90d55ed675c5d796022175456e0ce54ace28d8b93e964a66e369d748ef730072"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require_unsigned(value, maximum=MAX64):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("exact nonnegative integer in the declared width required")
    return value


def pack_lanes(lanes):
    if not 1 <= len(lanes) <= 4:
        raise ValueError("one to four lanes required")
    return sum(require_unsigned(x, MAX16) << (16 * i) for i, x in enumerate(lanes))


def words(n, j, weights, column, rho, lower, gamma):
    require_unsigned(rho, MAX32)
    require_unsigned(lower, MAX32)
    return tuple(map(require_unsigned, (n, j, pack_lanes(weights), pack_lanes(column),
                                       rho | (lower << 32), gamma)))


def decode(row):
    n, j, packed_w, packed_l, rates, gamma = row
    w = tuple((packed_w >> (16 * i)) & MAX16 for i in range(4))
    column = tuple((packed_l >> (16 * i)) & MAX16 for i in range(4))
    return n, j, w, column, rates & MAX32, rates >> 32, gamma


def exact_oracle(row):
    for x in row:
        require_unsigned(x)
    n, j, w, column, rho, lower, gamma = decode(row)
    if not 1 <= n <= 4 or j >= n or not 1 <= gamma <= MAX32:
        return 2
    if not rho or lower > SCALE:
        return 2
    if any(not w[i] or column[i] > SCALE for i in range(n)):
        return 2
    if column[j] or any(w[i] or column[i] for i in range(n, 4)):
        return 2
    # Arbitrary precision rational division, independently of native cross products.
    margin = Fraction(rho + lower, SCALE) - sum(
        Fraction(w[i] * column[i], SCALE * w[j]) for i in range(n))
    return int(margin >= Fraction(gamma, SCALE))


def original_reference_margin(row):
    n, j, w, column, rho, lower, gamma = decode(row)
    matrix = [[Fraction(column[i], SCALE) if k == j else Fraction(0)
               for k in range(n)] for i in range(n)]
    recovery = [Fraction(1)] * n
    lows = [Fraction(0)] * n
    recovery[j] = Fraction(rho, SCALE)
    lows[j] = Fraction(lower, SCALE)
    result = reference_gate.compile_margin(recovery, lows, [1] * n, matrix, w[:n])
    return int(result["coordinate_margins"][j] >= Fraction(gamma, SCALE))


def corpus():
    for a, b, rho, lower, gamma, influence, j in itertools.product(
            range(1, 4), range(1, 4), range(1, 5), range(3), range(1, 5), range(6), range(2)):
        c = [influence, influence]
        c[j] = 0
        yield "exhaustive_n2", words(2, j, [a, b], c, rho, lower, gamma)
    rng = random.Random(SEED)
    for index in range(3000):
        n = rng.randint(1, 4)
        j = rng.randrange(n)
        w = [rng.randint(1, MAX16) for _ in range(n)]
        c = [rng.randint(0, SCALE) for _ in range(n)]
        c[j] = 0
        rho = rng.randint(1, 2 * SCALE) if index % 2 else rng.randint(1, MAX32)
        lower = rng.randint(0, SCALE)
        if index % 3:
            margin_floor = rho + lower - sum(w[i] * c[i] for i in range(n)) // w[j]
            gamma = max(1, min(MAX32, margin_floor + rng.choice([-1, 0, 1])))
        else:
            gamma = rng.randint(1, MAX32)
        yield "structured_random", words(n, j, w, c, rho, lower, gamma)
    for index in range(2200):
        n = rng.choice([2, 3])
        j = rng.randrange(n)
        w = [rng.randint(1, MAX16) for _ in range(n)] + [0] * (4 - n)
        c = [rng.randint(0, SCALE) for _ in range(n)] + [0] * (4 - n)
        c[j] = 0
        rho, lower, gamma = rng.randint(1, MAX32), rng.randint(0, SCALE), rng.randint(1, MAX32)
        mutation = index % 11
        if mutation == 0:
            n = 0
        elif mutation == 1:
            n = 5
        elif mutation == 2:
            j = n
        elif mutation == 3:
            w[rng.randrange(n)] = 0
        elif mutation == 4:
            w[n] = 1
        elif mutation == 5:
            c[n] = 1
        elif mutation == 6:
            c[j] = 1
        elif mutation == 7:
            rho = 0
        elif mutation == 8:
            lower = SCALE + 1
        elif mutation == 9:
            gamma = 0 if index % 2 else MAX32 + 1
        else:
            c[(j + 1) % n] = SCALE + 1
        yield "malformed", words(n, j, w, c, rho, lower, gamma)
    for n in range(1, 5):
        for j in range(n):
            w = [MAX16] * n
            c = [SCALE] * n
            c[j] = 0
            for rho, lower, gamma in ((MAX32, SCALE, MAX32), (1, 0, 1),
                                      (MAX32, 0, 1), (1, SCALE, MAX32)):
                yield "integer_boundary", words(n, j, w, c, rho, lower, gamma)
    for influence in (3, 4, 5):
        for scale in (1, 2, 3, 127, 1024):
            yield "positive_threshold_boundary", words(2, 0, [2 * scale, 3 * scale],
                                                      [0, influence], 10, 0, 4)


def outward_units(value, direction, maximum):
    if type(value) not in (int, Fraction) or value < 0:
        raise ValueError("exact nonnegative rational required; floats are unsupported")
    scaled = Fraction(value) * SCALE
    if direction == "lower":
        result = scaled.numerator // scaled.denominator
    elif direction == "upper":
        result = -(-scaled.numerator // scaled.denominator)
    else:
        raise ValueError("unknown rounding direction")
    return require_unsigned(result, maximum)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--hepta", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    if sha((root / "reference_gate.py").read_bytes()) != REFERENCE_SHA:
        raise ValueError("pinned original exact-rational gate changed")
    source = (root / "hcsn_column_margin.hepta").read_bytes()
    sys.path.insert(0, str(args.hepta.resolve(strict=True)))
    sys.dont_write_bytecode = True
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine
    core = assemble_program(source)
    receipt = compile_program_machine(emit_program_machine(core), program=core,
        output=output / "hcsn_column.so", linker="ld", timeout_seconds=30)
    (output / "build_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    library = ctypes.CDLL(str(output / "hcsn_column.so"))
    native = library.hcsn_column_margin
    native.argtypes = [ctypes.c_uint64] * 6
    native.restype = ctypes.c_uint64
    def execute(row):
        for value in row:
            require_unsigned(value)
        return int(native(*row))
    categories = Counter()
    outcomes = Counter()
    stream = hashlib.sha256()
    reference_checks = 0
    for category, row in corpus():
        expected, actual = exact_oracle(row), execute(row)
        if expected != actual:
            raise AssertionError({"category": category, "row": row, "expected": expected, "actual": actual})
        if expected != 2:
            reference_checks += 1
            if original_reference_margin(row) != actual:
                raise AssertionError("pinned HCSN reference coordinate disagrees")
        categories[category] += 1
        outcomes[actual] += 1
        stream.update(category.encode() + b"\0" + struct.pack("<6QB", *row, expected))
    controls = []
    for name, w, matrix in (
            ("asymmetric_star", [1, 1, 1], [[0, 0, 0], [SCALE // 2, 0, 0], [SCALE // 2, 0, 0]]),
            ("nonuniform_weights", [4, 1, 2], [[0, SCALE // 2, 0], [0, 0, 0], [0, 0, 0]])):
        correct, wrong = [], []
        for j in range(3):
            for chosen, target in (([matrix[i][j] for i in range(3)], correct), (matrix[j], wrong)):
                row = words(3, j, w, chosen, 3 * SCALE // 4, 0, SCALE // 8)
                status = execute(row)
                assert status == exact_oracle(row)
                target.append(status)
        assert not all(x == 1 for x in correct) and all(x == 1 for x in wrong)
        controls.append({"name": name, "weights": w, "matrix_units": matrix,
            "correct_column_statuses": correct, "wrong_row_statuses": wrong,
            "wrong_orientation_falsely_admits": True})
    conversion_checks = []
    for value in (Fraction(0), Fraction(1, 3), Fraction(1, SCALE), Fraction(1), Fraction(32769, 65536)):
        lo = outward_units(value, "lower", MAX32)
        hi = outward_units(value, "upper", MAX32)
        assert Fraction(lo, SCALE) <= value <= Fraction(hi, SCALE)
        conversion_checks.append({"value": str(value), "lower_units": lo, "upper_units": hi})
    host_rejections = 0
    for value in (-1, True, 1.5, float("nan"), float("inf"), MAX64 + 1):
        try:
            require_unsigned(value)
        except ValueError:
            host_rejections += 1
        else:
            raise AssertionError("invalid host value silently wrapped")
    for value in (1.0, float("nan"), float("inf"), True, Fraction(-1)):
        try:
            outward_units(value, "upper", MAX32)
        except ValueError:
            host_rejections += 1
        else:
            raise AssertionError("non-exact converter input accepted")
    report = {"schema": "hepta.hcsn-column-native-qualification.v1", "passed": True,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
        "platform": platform.platform(), "seed": SEED, "scale": SCALE,
        "differential_cases": sum(categories.values()), "categories": dict(categories),
        "outcomes": dict(outcomes), "original_reference_coordinate_checks": reference_checks,
        "case_stream_sha256": stream.hexdigest(), "negative_orientation_controls": controls,
        "extra_orientation_native_calls": 12, "outward_conversion_checks": conversion_checks,
        "host_rejection_checks": host_rejections, "source_sha256": sha(source),
        "driver_sha256": sha(Path(__file__).read_bytes()), "reference_source_sha256": REFERENCE_SHA,
        "reference_source_commit": "d68bc6326f9a086de786db667bac02e4a5046e0a",
        "artifact_sha256": sha((output / "hcsn_column.so").read_bytes()),
        "build_receipt_sha256": sha((output / "build_receipt.json").read_bytes()),
        "native_hia_executed": True, "source_full_domain_integer_overflow_argument": True,
        "independent_machine_refinement_proof": False,
        "global_hazard_bounds_proved": False, "checkpoint_connected": False,
        "native_public_mcp_route_implemented": False, "complete_ndu_implemented": False}
    assert report["artifact_sha256"] == receipt["artifact_sha256"]
    (output / "qualification.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
