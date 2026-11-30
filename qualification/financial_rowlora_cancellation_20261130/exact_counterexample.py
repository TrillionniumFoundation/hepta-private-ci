"""Exact manufactured binary32 counterexample; no Torch, model, or accelerator."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

def pow2(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)

def value(word):
    sign = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    mantissa = word & 0x7fffff
    if exponent == 255:
        raise ValueError("finite words only")
    if exponent == 0:
        return sign * mantissa * pow2(-149)
    return sign * ((1 << 23) + mantissa) * pow2(exponent - 150)

def even_integer(q):
    floor, remainder = divmod(q.numerator, q.denominator)
    twice = 2 * remainder
    return floor + int(twice > q.denominator or (twice == q.denominator and floor % 2))

def rn32(q):
    q = Fraction(q)
    sign = 0x80000000 if q < 0 else 0
    q = abs(q)
    if q == 0:
        return sign
    exponent = q.numerator.bit_length() - q.denominator.bit_length()
    if q < pow2(exponent):
        exponent -= 1
    if exponent < -126:
        mantissa = even_integer(q / pow2(-149))
        if mantissa > 1 << 23:
            raise AssertionError("subnormal rounding extent")
        return sign | mantissa
    mantissa = even_integer(q / pow2(exponent - 23))
    if mantissa == 1 << 24:
        mantissa >>= 1
        exponent += 1
    if exponent > 127:
        raise OverflowError("finite-domain calculation exceeded binary32")
    if not (1 << 23) <= mantissa < 1 << 24:
        raise AssertionError("normal significand")
    return sign | ((exponent + 127) << 23) | (mantissa - (1 << 23))

def mul(left, right):
    return rn32(value(left) * value(right))

def add(left, right):
    return rn32(value(left) + value(right))

def dot(left, right):
    if len(left) != len(right):
        raise ValueError("dot dimensions")
    out = 0
    for a, b in zip(left, right):
        out = add(out, mul(a, b))
    return out

def pack(word):
    q = value(word)
    return {"word": format(word, "08x"), "numerator": str(q.numerator), "denominator": str(q.denominator)}

def main():
    cpu, wall = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    s, three_s = rn32(pow2(32)), rn32(3 * pow2(32))
    x = [rn32(1), rn32(pow2(-24))]
    a = [[s, s], [three_s, three_s]]
    b = [rn32(3), rn32(-1)]
    exact_ba = [sum((value(b[k]) * value(a[k][j]) for k in range(2)), Fraction()) for j in range(2)]
    materialized_ba = [dot(b, [a[k][j] for k in range(2)]) for j in range(2)]
    hidden_exact = [sum((value(t) * value(v) for t, v in zip(row, x)), Fraction()) for row in a]
    hidden = [dot(row, x) for row in a]
    forward = dot(b, hidden)
    via_materialized = dot(materialized_ba, x)
    exact_forward = sum((exact_ba[k] * value(x[k]) for k in range(2)), Fraction())
    assert exact_ba == [Fraction(0), Fraction(0)]
    assert materialized_ba == [0, 0]
    assert hidden_exact == [pow2(32) + 256, 3 * pow2(32) + 768]
    assert hidden == [0x4f800000, 0x50400001]
    assert forward == 0xc4800000 and value(forward) == -1024
    assert via_materialized == 0 and exact_forward == 0
    # Independent neighbor-distance checks, beyond trusting rn32's implementation.
    lower, upper = value(s), value(s + 1)
    assert hidden_exact[0] - lower == upper - hidden_exact[0] == 256
    assert s & 1 == 0
    assert hidden_exact[1] - value(three_s) == 768
    assert value(three_s + 1) - hidden_exact[1] == 256
    # Domain boundary controls for the generic exact rounder.
    assert rn32(pow2(-150)) == 0
    assert rn32(3 * pow2(-150)) == 2
    assert rn32(pow2(-126) - pow2(-150)) == 0x00800000
    assert rn32(-pow2(-150)) == 0x80000000
    assert rn32(1 + pow2(-24)) == 0x3f800000
    assert rn32(1 + 3 * pow2(-24)) == 0x3f800002
    # The two nonzero terms embed in the source's 768-input rank-2 first-row adapter.
    padded_a = [row + [0] * 766 for row in a]
    padded_x = x + [0] * 766
    assert [dot(row, padded_x) for row in padded_a] == hidden
    embedded_b = [b, [0, 0], [0, 0], [0, 0]]
    embedded_materialized = [[dot(row, [padded_a[k][j] for k in range(2)]) for j in range(768)] for row in embedded_b]
    assert all(w == 0 for row in embedded_materialized for w in row)
    assert [dot(row, hidden) for row in embedded_b] == [forward, 0, 0, 0]
    result = {
        "schema": "hepta-rowlora-factor-cancellation-exact-manufactured-v1",
        "status": "PASS_EXACT_FRACTION_RNE_COUNTEREXAMPLE",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "semantics": "Each multiply and addition rounded to binary32 nearest, ties to even; finite values, gradual underflow. No claim of actual HIP primitive execution.",
        "s": pack(s), "three_s": pack(three_s), "input": list(map(pack, x)),
        "A_nonzero_block": [list(map(pack, row)) for row in a], "B_nonzero_row": list(map(pack, b)),
        "hidden_exact_sums": [{"numerator": str(q.numerator), "denominator": str(q.denominator)} for q in hidden_exact],
        "hidden_stored": list(map(pack, hidden)), "two_linear_forward": pack(forward),
        "materialized_BA": list(map(pack, materialized_ba)), "materialized_forward": pack(via_materialized),
        "exact_real_BA_zero": True, "materialized_F32_BA_zero": True,
        "exact_materialized_squared_norm": "0", "separate_forward_error": "-1024",
        "independent_rounding_neighbor_checks": True, "generic_rounding_boundary_controls": 6,
        "embedded_layout": {"A": [2, 768], "B": [4, 2], "selected_output_row": 0, "all_other_words_zero": True},
        "embedding_rounded_outputs_checked": True,
        "actual_model_weights_read": 0, "actual_model_calls": 0, "Torch_imports": 0, "accelerator_calls": 0,
        "source_profile_attested_by_this_math_program": False,
        "actual_reachable_activation_claim": False, "production_edits": 0,
        "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall,
    }
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    path = Path(sys.argv[1])
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    print(json.dumps({"status": result["status"], "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}), flush=True)

if __name__ == "__main__":
    main()
