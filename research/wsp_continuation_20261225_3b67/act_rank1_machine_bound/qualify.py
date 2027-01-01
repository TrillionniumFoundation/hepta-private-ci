"""Synthetic exact-rounding qualification; no checkpoint or model execution."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import signal
import struct
import time

import bound

ROUNDS = 0


def exact(bits):
    return F.from_float(struct.unpack("<f", struct.pack("<I", bits))[0])


def pack(values):
    return b"".join(struct.pack("<f", float(x)) for x in values)


def rnd(value):
    """Independent rational search of the binary32 lattice, including underflow."""
    global ROUNDS
    ROUNDS += 1
    sign = value < 0
    value = abs(value)
    largest = exact(0x7f7fffff)
    if value > largest:
        if value >= largest + F(1 << 103):
            raise OverflowError("fixture violates the finite-intermediate contract")
        selected = largest
    else:
        lo, hi = 0, 0x7f7fffff
        while lo < hi:
            middle = (lo + hi + 1) // 2
            if exact(middle) <= value:
                lo = middle
            else:
                hi = middle - 1
        lower = exact(lo)
        if lower == value or lo == 0x7f7fffff:
            selected = lower
        else:
            upper = exact(lo + 1)
            a, b = value - lower, upper - value
            selected = lower if a < b or (a == b and lo % 2 == 0) else upper
    return -selected if sign else selected


def dot(a, x, order):
    if order == "fma":
        total = F(0)
        for left, right in zip(a, x):
            total = rnd(total + left * right)
        return total
    terms = [rnd(left * right) for left, right in zip(a, x)]
    if order == "reverse":
        terms.reverse()
    if order == "balanced":
        while len(terms) > 1:
            terms = [rnd(terms[i] + terms[i + 1]) if i + 1 < len(terms) else terms[i]
                     for i in range(0, len(terms), 2)]
        return terms[0]
    total = terms[0]
    for term in terms[1:]:
        total = rnd(total + term)
    return total


def cases():
    maximum = exact(0x7f7fffff)
    yield "merged_zero_unmerged_nonzero", [F(1)] * 4, [F(1, 1 << 26), F(0)], [F(-1), F(1)], [F(1), F(-1)], [F(0), F(0)]
    yield "subnormal_large_B", [F(1)] * 128, [F(1, 1 << 149)] * 64, [-maximum, maximum], [F(1, 2)] * 64, [F(0), F(0)]
    yield "large_base_absorbs_update", [F(1), F(1)], [F(1, 1 << 26)], [F(-1), F(1)], [F(1)], [F(1 << 20), F(1 << 20)]
    yield "alternating_cancellation", [F(1)] * 128, [F(1)] * 64, [F(-1), F(1)], [F((-1) ** i * (1 << 20)) for i in range(64)], [F(-1), F(1)]
    rng = random.Random(202612251637)
    def vector(length, exponents):
        return [F.from_float(struct.unpack("<f", struct.pack("<f", math.ldexp(rng.randint(-127, 127), rng.choice(exponents))))[0])
                for _ in range(length)]
    for i in range(64):
        d = (1, 2, 7, 64)[i % 4]
        yield (f"fixed_seed_{i:02d}", vector(2 * d, [-10, -3, 0, 10]),
               vector(d, [-140, -120, -50, -20, -5, 0, 5, 10]),
               vector(2, [-20, -3, 0, 10]), vector(d, [-100, -20, -3, 0, 10]),
               vector(2, [-20, 0, 10, 20]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.protocol.read_bytes()
    protocol = json.loads(raw)
    here = Path(__file__).resolve().parent
    for name, identity in protocol["source_files"].items():
        content = (here / name).read_bytes()
        assert {"bytes": len(content), "sha256": sha256(content).hexdigest()} == identity, name
    args.output.mkdir(parents=True, exist_ok=False)
    began, cpu = time.monotonic(), time.process_time()
    def expire(*_):
        raise TimeoutError("fixed synthetic qualification budget")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(90)
    result = {"schema": "hepta.act-rank-one-bound-synthetic-qualification.v1", "status": "running",
              "protocol": {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}, "cases": [],
              "checkpoint_reads": 0, "model_forward_backward_calls": 0, "native_HIA_calls": 0,
              "actual_backend_arithmetic_qualification": False}
    try:
        samples = [F(0), F(1), F(2), F(1, 3), F(1, 1 << 512), F(7 << 256, 9)]
        for value in samples:
            upper = bound.sqrt_upper(value)
            assert upper * upper >= value
            if upper:
                assert (upper - F(1, 1 << 80)) ** 2 < value
        result["outward_sqrt_cases"] = len(samples)
        words = [0, 0x80000000, 1, 0x80000001, 0x00800000, 0x3f800000, 0x7f7fffff, 0xff7fffff]
        assert bound.f32_words(b"".join(struct.pack("<I", b) for b in words)) == [exact(b) for b in words]
        for bits in [0x7f800000, 0xff800000, 0x7fc00001, 0x7f800001]:
            try:
                bound.f32_words(struct.pack("<I", bits))
            except ValueError:
                pass
            else:
                raise AssertionError("nonfinite word accepted")
        result["decoder_finite_cases"], result["decoder_nonfinite_refusals"] = len(words), 4
        for label, w, a, b, x, s in cases():
            d = len(a)
            exact_update = [bi * aj for bi in b for aj in a]
            merged_delta = [rnd(wi + rnd(di)) - wi for wi, di in zip(w, exact_update)]
            radius_squared = sum((v * v for v in merged_delta), F(0))
            radius = bound.sqrt_upper(radius_squared)
            arguments = dict(weight_block=pack(w), features=pack(x), base_logits=pack(s), merged_radius=radius)
            universal = bound.margin_bound(**arguments)
            narrowed = bound.margin_bound(**arguments, factor_b=pack(b))
            assert universal["margin_change_upper"] >= narrowed["margin_change_upper"]
            assert universal["exact_rank_one_norm_upper"] ** 2 >= sum((v * v for v in exact_update), F(0))
            checks = []
            for order in ["sequential", "reverse", "balanced", "fma"]:
                t = dot(a, x, order)
                q = [rnd(si + rnd(bi * t)) for si, bi in zip(s, b)]
                actual = abs((q[1] - q[0]) - (s[1] - s[0]))
                assert actual <= narrowed["margin_change_upper"], (label, order)
                action = int(q[1] > q[0])
                assert not narrowed[f"target_{action}_impossible_under_contract"]
                if label == "merged_zero_unmerged_nonzero":
                    assert radius_squared == 0 and actual == F(1, 1 << 25) and action == 1
                checks.append({"order": order, "actual_margin_change": actual, "action": action,
                               "margin_bound_contains_actual": True})
            result["cases"].append({"label": label, "dimension": d, "merged_norm_squared": radius_squared,
                "universal_margin_bound": universal["margin_change_upper"],
                "actual_B_margin_bound": narrowed["margin_change_upper"],
                "inputs": narrowed["inputs"], "checks": checks})
        assert len(result["cases"]) == protocol["fixed_cases"] == 68
        result.update(status="passed", cases_completed=68, point_forward_variants=272,
                      merged_zero_counterexample_confirmed=True)
    except BaseException as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        signal.alarm(0)
        result.update(exact_binary32_roundings=ROUNDS, cpu_seconds=time.process_time() - cpu,
                      wall_seconds=time.monotonic() - began)
        encoded = (json.dumps(bound.serializable(result), sort_keys=True, indent=2) + "\n").encode()
        (args.output / "RESULT.json").write_bytes(encoded)
        print(json.dumps({k: result.get(k) for k in ["status", "cases_completed", "point_forward_variants", "exact_binary32_roundings", "cpu_seconds", "wall_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
