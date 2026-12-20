"""Exact rational error and integer interval calculations for the Q28 design."""

from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction
from math import factorial

from fixed_point import COEFFICIENTS, I64_MAX, I64_MIN, MAX_INPUT, Q


def rational_record(value):
    with localcontext() as context:
        context.prec = 60
        context.rounding = ROUND_CEILING
        upper_decimal = str(Decimal(value.numerator) / Decimal(value.denominator))
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal_rounded_up": upper_decimal}


def truncate(value, divisor):
    return (1 if value >= 0 else -1) * (abs(value) // divisor)


def error_bounds():
    radius = Fraction(1, 4)
    coefficient_errors = [abs(Fraction(c, Q) - Fraction((-1) ** k, factorial(k)))
                          for k, c in enumerate(COEFFICIENTS)]
    coefficient_bound = sum(error * radius ** k
                            for k, error in enumerate(coefficient_errors))
    horner_truncation = sum(radius ** k for k in range(6)) / Q
    remainder = radius ** 7 / factorial(7)
    initial_error = coefficient_bound + horner_truncation + remainder
    squaring_truncation = Fraction(15, Q)
    argument_reduction = Fraction(15, Q)
    exponential = 16 * initial_error + squaring_truncation + argument_reduction
    input_quantization = Fraction(1, 2 * Q)
    return {
        "coefficient_errors": [rational_record(error) for error in coefficient_errors],
        "coefficient_bound": rational_record(coefficient_bound),
        "horner_truncation": rational_record(horner_truncation),
        "taylor_remainder": rational_record(remainder),
        "initial_exponential_error": rational_record(initial_error),
        "four_squaring_truncation": rational_record(squaring_truncation),
        "argument_reduction": rational_record(argument_reduction),
        "encoded_exponential": rational_record(exponential),
        "encoded_call": rational_record(exponential),
        "encoded_risk": rational_record(5 * exponential + Fraction(1, Q)),
        "real_input_rounding": rational_record(input_quantization),
        "real_exponential": rational_record(exponential + input_quantization),
        "real_call": rational_record(exponential + input_quantization),
        "real_risk": rational_record(5 * exponential + Fraction(1, Q) + input_quantization),
        "real_call_below_4e_minus_7": exponential + input_quantization < Fraction(4, 10**7),
        "real_risk_below_2e_minus_6": 5 * exponential + Fraction(1, Q) + input_quantization < Fraction(2, 10**6),
    }


def overflow_bounds():
    records = []

    def record(name, interval):
        if not I64_MIN <= interval[0] <= interval[1] <= I64_MAX:
            raise AssertionError((name, interval))
        records.append({"name": name, "minimum": interval[0], "maximum": interval[1]})
        return interval

    def multiply(name, left, right):
        products = [a * b for a in left for b in right]
        return record(name, (min(products), max(products)))

    def divide(name, interval, divisor):
        if divisor <= 0:
            raise AssertionError("only strictly positive constant divisors are used")
        return record(name, (truncate(interval[0], divisor), truncate(interval[1], divisor)))

    x = record("argument_division", (0, MAX_INPUT // 16))
    p = record("coefficient_6", (COEFFICIENTS[6], COEFFICIENTS[6]))
    for k in range(5, -1, -1):
        product = multiply(f"horner_{k}_multiply", p, x)
        scaled = divide(f"horner_{k}_divide", product, Q)
        p = record(f"horner_{k}_add", (scaled[0] + COEFFICIENTS[k], scaled[1] + COEFFICIENTS[k]))
    p = record("project_initial_exponential", (max(0, min(Q, p[0])), max(0, min(Q, p[1]))))
    for k in range(4):
        product = multiply(f"square_{k}_multiply", p, p)
        p = divide(f"square_{k}_divide", product, Q)
    call_total = record("call_add", (p[0], MAX_INPUT + p[1]))
    raw_call = record("call_subtract", (call_total[0] - Q, call_total[1] - Q))
    record("call_project", (max(0, raw_call[0]), max(0, raw_call[1])))
    risk_total = record("risk_add", (Q, Q + MAX_INPUT))
    risk_product = multiply("risk_multiply", risk_total, p)
    raw_risk = divide("risk_divide", risk_product, Q)
    record("risk_project", (min(Q, raw_risk[0]), min(Q, raw_risk[1])))
    maximum = max(max(abs(row["minimum"]), abs(row["maximum"])) for row in records)
    return {"records": records, "largest_absolute_interval_endpoint": maximum,
            "signed_i64_max": I64_MAX, "all_intervals_fit_signed_i64": maximum <= I64_MAX,
            "divisors": [16, Q], "zero_divisor_or_signed_min_over_minus_one_possible": False}


def proof_record():
    return {"schema": "hcsn.hia.q28.analytic-bounds.v1", "q": Q,
            "encoded_domain": [0, MAX_INPUT], "coefficients": list(COEFFICIENTS),
            "error_bounds": error_bounds(), "overflow_bounds": overflow_bounds(),
            "scope": "Exact rational derivation for the stated integer algorithm; no HIA admission or native refinement assertion."}
