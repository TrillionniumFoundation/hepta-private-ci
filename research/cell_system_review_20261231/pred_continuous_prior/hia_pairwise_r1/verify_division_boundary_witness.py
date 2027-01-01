"""Exact rational witness for a normal-result boundary; no HIA execution."""
from fractions import Fraction
from pathlib import Path
import json


def positive_value(bits):
    exponent = (bits >> 52) & 2047
    significand = bits & ((1 << 52) - 1)
    if not 1 <= exponent <= 2046 or bits >> 63:
        raise ValueError("positive normal input required")
    significand += 1 << 52
    scale = exponent - 1023 - 52
    return Fraction(significand * (1 << scale), 1) if scale >= 0 else Fraction(significand, 1 << -scale)


def main():
    a_bits = 0x001FFFFFFFFFFFFF
    b_bits = 0x4000000000000000
    minimum_normal = Fraction(1, 1 << 1022)
    maximum_subnormal = Fraction((1 << 52) - 1, 1 << 1074)
    quotient = positive_value(a_bits) / positive_value(b_bits)
    assert quotient == (minimum_normal + maximum_subnormal) / 2
    assert minimum_normal - quotient == Fraction(1, 1 << 1075)
    assert ((1 << 52) & 1) == 0 and (((1 << 52) - 1) & 1) == 1
    mantissa_a, mantissa_b = (1 << 53) - 1, 1 << 52
    q, remainder = divmod(mantissa_a << 52, mantissa_b)
    exponent = 1 - 1024 + 1023
    assert (exponent, q, remainder) == (0, (1 << 53) - 1, 0)
    result = {
        "schema": "hepta.gaussian-division.normal-result-boundary-witness.r0",
        "a_bits_hex": f"{a_bits:016x}", "b_bits_hex": f"{b_bits:016x}",
        "quotient_numerator": str(quotient.numerator),
        "quotient_denominator": str(quotient.denominator),
        "exactly_midpoint": True, "rne_result_bits_hex": "0010000000000000",
        "r0_static_trace": {"biased_exponent": exponent, "q": q, "remainder": remainder,
                            "normal_mantissa_rounding_increment": 0,
                            "final_exponent_guard_accepts": False},
        "trajectory_t64_domain_reaches_this_boundary": False,
        "official_hia_parse_calls": 0, "core_vm_calls": 0, "native_calls": 0,
        "scope": "exact rational counterexample to the broader R0 normal-rounded-result contract; not an executed HIA result",
    }
    path = Path(__file__).with_name("DIVISION_BOUNDARY_WITNESS_R0.json")
    with path.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"exact_rational_assertions": 4, "result": path.name, "hia_execution_calls": 0}))


if __name__ == "__main__":
    main()
