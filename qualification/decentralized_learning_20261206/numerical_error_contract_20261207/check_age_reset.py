#!/usr/bin/env python3
"""Exact fixed-table age/reset message witness; no model or fit imports."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct

EXPECTED_SHA256 = "536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79"


def decode_f32(value, expected_shape):
    if value["dtype"] != "ieee754-binary32-le" or value["shape"] != expected_shape:
        raise ValueError("Unexpected pinned table shape or dtype")
    count = 1
    for width in expected_shape:
        count *= width
    raw = bytes.fromhex(value["hex"])
    if len(raw) != 4 * count:
        raise ValueError("Incorrect pinned table byte count")
    result = []
    for (word,) in struct.iter_unpack("<I", raw):
        exponent = (word >> 23) & 255
        fraction = word & ((1 << 23) - 1)
        if exponent == 255:
            raise ValueError("Nonfinite pinned value")
        sign = -1 if word >> 31 else 1
        mantissa = fraction if exponent == 0 else fraction + (1 << 23)
        power = -149 if exponent == 0 else exponent - 150
        result.append(Fraction(sign * mantissa * (1 << power)) if power >= 0
                      else Fraction(sign * mantissa, 1 << (-power)))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tables", type=Path)
    args = parser.parse_args()
    raw = args.tables.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("Pinned table hash differs")
    document = json.loads(raw)
    values = decode_f32(document["features32"], [28, 3])
    features = [values[3 * i:3 * i + 3] for i in range(28)]
    reset = decode_f32(document["reset32"], [26])
    if min(reset) < 0 or sum(reset) != 1:
        raise ValueError("Reset is not an exact probability vector")
    if features[26] != features[27]:
        raise ValueError("Age feature equality differs")
    reset_message = [sum(reset[i] * features[i][j] for i in range(26)) for j in range(3)]
    delta = [features[26][j] - reset_message[j] for j in range(3)]
    expected = [Fraction(671088653, 67108864), Fraction(-52912877, 67108864),
                Fraction(-74437231, 134217728)]
    if delta != expected:
        raise ArithmeticError("Exact reset witness differs")
    print(json.dumps({
        "schema": "hepta.hcsn.age-reset-message-witness.v1",
        "table_sha256": digest,
        "upstream_commit": document["upstream_commit"],
        "input_state": "e_age0",
        "next_state": "reset",
        "age_message_exact": [str(x) for x in features[26]],
        "reset_message_exact": [str(x) for x in reset_message],
        "one_tick_message_difference_exact": [str(x) for x in delta],
        "numeric_display_only": [float(x) for x in delta],
        "verified": True,
        "scope": "full simplex, real-reference fixed-table age0-to-reset transition",
        "reachability_from_default_initialization_proved": False,
        "model_forward_calls": 0,
        "fits": 0,
        "new_task_samples": 0,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
