"""Fixed degree-25 exact ODE residual and pre-data error constants."""
from fractions import Fraction

from scalar_arithmetic import require


DEGREE = 25
M = 12
A = Fraction(7, 20)
BETA = Fraction(3602879701896397, 36028797018963968)
EPSILON = Fraction(1, 1 << 49)


def polynomial_product(left, right):
    out = [Fraction(0) for _ in range(len(left) + len(right) - 1)]
    for i, a in enumerate(left):
        if a:
            for j, b in enumerate(right):
                if b:
                    out[i + j] += a * b
    return tuple(out)


def build_bounds():
    c = [Fraction(1)]
    for n in range(1, M + 1):
        c.append(-sum((c[i] * c[n - 1 - i] for i in range(n)), Fraction(0)) / (2 * n + 1))
    p = [Fraction(0) for _ in range(DEGREE + 1)]
    for n, value in enumerate(c):
        p[2 * n + 1] = value
    square = polynomial_product(p, p)
    residual = list(square)
    residual[0] -= 1
    for j in range(1, len(p)):
        residual[j - 1] += j * p[j]
    require(len(residual) == 51 and all(x == 0 for x in residual[:26]),
            "complete low-degree ODE cancellation")
    require(all(residual[j] == 0 for j in range(1, 51, 2)), "even complete residual")
    positivity = 1 - sum((abs(c[n]) * A ** (2 * n) for n in range(1, M + 1)), Fraction(0))
    require(positivity > 0, "P nonnegative on the nonnegative half-domain")
    bp = sum((abs(v) * A ** j for j, v in enumerate(p)), Fraction(0))
    e = sum((abs(v) * A ** (j + 1) / (j + 1) for j, v in enumerate(residual)), Fraction(0))
    ra = sum((abs(v) * A ** j for j, v in enumerate(residual)), Fraction(0))
    ep = (A + bp) * e + ra
    e0 = EPSILON + e
    ey = e0 * (A + bp + 2) / 2
    ed = A * e0 + (1 + bp) * ((1 + 2 * A ** 2) * EPSILON + A * ep)
    le = 2 * ey + (2 + 2 * ey) * ey * (2 + ey) / 2
    dp = (1 + bp) * A * (1 + ep)
    efp = ed + BETA * le * dp / 2
    ef = ey / 2 + BETA * ey * (2 + ey) / 2
    a64 = sum((Fraction(1, (2 * n + 1) * 3 ** (2 * n + 1)) for n in range(64)), Fraction(0))
    tail = Fraction(1, 129 * 3 ** 129) / (1 - Fraction(1, 9))
    require(a64 + tail + EPSILON < A and BETA > 0 and 2 * BETA < 1,
            "fixed analytic domain and positive true NDU weights")
    return {"degree": DEGREE, "coefficients": tuple(c), "polynomial": tuple(p),
            "polynomial_square": square, "residual": tuple(residual),
            "a": A, "beta": BETA, "epsilon": EPSILON, "BP": bp, "E": e,
            "Ra": ra, "Eprime": ep, "e0": e0, "EY": ey, "ED": ed,
            "LE": le, "DP": dp, "EFprime": efp, "EFvalue": ef,
            "positivity_lower_multiplier": positivity, "A64": a64, "A64_tail": tail}


def verify_preparation(bounds, declared):
    require(declared["degree"] == 25 and declared["quantization_bits"] == 48
            and declared["sqrt_bits"] == 128 and declared["model_data_consumed"] is False,
            "fixed public mathematical preparation")
    def exact(row):
        require(type(row["numerator"]) is str and type(row["denominator"]) is str,
                "prepared integer strings")
        denominator = int(row["denominator"])
        require(denominator > 0, "prepared positive denominator")
        return Fraction(int(row["numerator"]), denominator)
    for key, row in declared["bounds"].items():
        require(bounds[key] == exact(row), "prepared exact bound differs: " + key)
    require(tuple(map(exact, declared["coefficients"])) == bounds["coefficients"],
            "all thirteen exact coefficients")
    actual = {str(j): v for j, v in enumerate(bounds["residual"]) if v}
    expected = {j: exact(v) for j, v in declared["residual_coefficients"].items()}
    require(actual == expected, "all complete residual coefficients")
    return {"prepared_bounds_matched": len(declared["bounds"]),
            "coefficients_matched": 13, "nonzero_residual_coefficients_matched": len(actual)}
