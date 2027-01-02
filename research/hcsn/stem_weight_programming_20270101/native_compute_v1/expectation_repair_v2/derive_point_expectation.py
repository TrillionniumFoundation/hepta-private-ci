"""Derive the fixed point expectation from original F32 bytes and integer bounds."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct


PARENT_SHA = "7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d"
BOUNDS = (10, 20, 91, 93)


def binary32(raw):
    word = int.from_bytes(raw, "little")
    sign = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    mantissa = word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError("non-finite frozen coefficient")
    if exponent == 0:
        return sign * Fraction(mantissa, 1 << 149)
    coefficient = Fraction((1 << 23) + mantissa, 1 << 23)
    power = exponent - 127
    return (
        sign
        * coefficient
        * (Fraction(1 << power) if power >= 0 else Fraction(1, 1 << -power))
    )


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.model.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PARENT_SHA:
        raise ValueError("expected the original immutable parent bytes")
    model = json.loads(raw)
    packed = bytes.fromhex(model["point_f32_le"])
    if len(packed) != 40:
        raise ValueError("expected ten F32 coefficients")
    weights = [binary32(packed[i : i + 4]) for i in range(0, 40, 4)]
    if [i for i, value in enumerate(weights) if value] != [0, 1, 7, 8]:
        raise ValueError("the original four nonzero head coefficients changed")
    x0, y0, x1, y1 = BOUNDS
    features = (x0, x1, y0, y1, 1)
    rows = []
    values = []
    for axis in range(2):
        terms = [
            weight * feature
            for weight, feature in zip(weights[5 * axis : 5 * axis + 5], features)
        ]
        exact = sum(terms, Fraction())
        nonzero = [term for term in terms if term]
        sums = [
            sum((term for i, term in enumerate(nonzero) if mask & (1 << i)), Fraction())
            for mask in range(1 << len(nonzero))
        ]
        if not all(
            Fraction.from_float(float(value)) == value for value in terms + sums
        ):
            raise ValueError("this specific affine evaluation is not exact in binary64")
        value = float(exact)
        values.append(value)
        rows.append(
            {
                "axis": axis,
                "terms": [rational(term) for term in terms],
                "exact": rational(exact),
                "binary64_hex": value.hex(),
                "binary64_le": struct.pack("<d", value).hex(),
                "terms_and_all_nonzero_partial_sums_exact_in_binary64": True,
            }
        )
    result = {
        "schema": "hepta.native-workflow.fixed-point-expectation.v1",
        "input_model_sha256": PARENT_SHA,
        "input_model_id": model["identity"],
        "point_f32_le": packed.hex(),
        "bounds": list(BOUNDS),
        "features": list(features),
        "nonzero_coefficients": [
            {
                "index": i,
                "binary32_le": packed[4 * i : 4 * i + 4].hex(),
                **rational(weights[i]),
            }
            for i in (0, 1, 7, 8)
        ],
        "rows": rows,
        "expected_binary64_le": struct.pack("<2d", *values).hex(),
        "model_forward_calls": 0,
        "native_calls": 0,
        "observed_qualification_output_used_as_input": False,
        "scope": "Exact oracle only for these frozen parameters and integer bounds.",
    }
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
