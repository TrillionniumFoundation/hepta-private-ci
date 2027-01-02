"""Exact rational curvature primitive for a fixed paired mixture-NDU curve.

Source-only. Import defines functions/constants; no case or target runs.
No radicals, floating point, root isolation, NDU-value evaluation or optimizer.
Moment triples are mathematical inputs, never authenticated real payoff laws.
"""
from fractions import Fraction

MAX_INPUT_BITS = 256
MAX_WORK_BITS = 32768
MAX_OUTPUT_BITS = 2048
SCHEMA = "hepta.paired-mixture-curvature.exact-result.v1"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def bounded(value):
    require(type(value) is Fraction and
            max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            <= MAX_WORK_BITS, "INTERMEDIATE_BIT_CAP")
    return value

def rational(raw):
    require(type(raw) in (list, tuple) and len(raw) == 2, "RATIONAL_PAIR")
    n, d = raw
    require(type(n) is int and type(d) is int and d > 0,
            "EXACT_INTEGER_PAIR_NO_BOOL_FLOAT")
    require(max(abs(n).bit_length(), d.bit_length()) <= MAX_INPUT_BITS,
            "INPUT_BIT_CAP")
    return Fraction(n, d)

def encode(value):
    require(type(value) is Fraction, "EXACT_RATIONAL_OUTPUT")
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            <= MAX_OUTPUT_BITS, "OUTPUT_RATIONAL_BIT_CAP")
    return [str(value.numerator), str(value.denominator)]

def add(a, b):
    return bounded(a + b)

def mul(a, b):
    return bounded(a * b)

def poly_mul(left, right):
    require(type(left) is tuple and type(right) is tuple
            and 1 <= len(left) <= 7 and 1 <= len(right) <= 7
            and len(left) + len(right) - 1 <= 7, "POLYNOMIAL_DEGREE_CAP")
    out = [Fraction(0) for _ in range(len(left) + len(right) - 1)]
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i+j] = add(out[i+j], mul(a, b))
    return tuple(out)

def poly_value(coefficients, theta):
    out = Fraction(0)
    for coefficient in reversed(coefficients):
        out = add(mul(out, theta), coefficient)
    return out

def moment(raw, delta):
    require(type(raw) is dict and set(raw) == {"b","c","d"}, "MOMENT_TRIPLE")
    b, c, d = (rational(raw[key]) for key in ("b","c","d"))
    b2 = mul(b, b)
    variance_b = add(add(c, d), -b2)
    require(c >= 0 and variance_b >= 0, "NONNEGATIVE_ENDPOINT_VARIANCES")
    constant = add(delta, c)
    coefficients = (constant, d, -b2)
    kappa = add(mul(d, d), mul(Fraction(4), mul(b2, constant)))
    require(kappa >= 0 and ((kappa == 0) == (b == 0 and d == 0)),
            "KAPPA_CONSTANT_BRANCH")
    return dict(b=b, c=c, d=d, variance_b=variance_b,
                coefficients=coefficients, kappa=kappa)

def analyze(spec):
    require(type(spec) is dict and set(spec) ==
            {"beta","delta","interval","theta","moments0","moments1"},
            "EXACT_KEYS_NO_AUTHORITY_FLAGS")
    beta, delta = rational(spec["beta"]), rational(spec["delta"])
    require(beta >= 0 and delta > 0, "SHARED_RISK_DOMAIN")
    raw_interval = spec["interval"]
    require(type(raw_interval) in (list, tuple) and len(raw_interval) == 2,
            "INTERVAL_PAIR")
    lower, upper = (rational(x) for x in raw_interval)
    theta = rational(spec["theta"])
    require(0 <= lower <= theta <= upper <= 1, "CLOSED_MIXTURE_POINT_DOMAIN")
    m0, m1 = moment(spec["moments0"], delta), moment(spec["moments1"], delta)
    p0 = poly_value(m0["coefficients"], theta)
    p1 = poly_value(m1["coefficients"], theta)
    require(p0 >= delta and p1 >= delta, "POSITIVE_RADICANDS")
    cube0 = poly_mul(poly_mul(m0["coefficients"], m0["coefficients"]),
                     m0["coefficients"])
    cube1 = poly_mul(poly_mul(m1["coefficients"], m1["coefficients"]),
                     m1["coefficients"])
    k0sq, k1sq = mul(m0["kappa"], m0["kappa"]), mul(m1["kappa"], m1["kappa"])
    z_coefficients = tuple(add(mul(k1sq, x), -mul(k0sq, y))
                           for x, y in zip(cube0, cube1))
    require(len(z_coefficients) == 7, "FIXED_FORMAL_DEGREE_SIX")
    z = poly_value(z_coefficients, theta)
    z_sign = (z > 0) - (z < 0)
    curvature_sign = 0 if beta == 0 else z_sign
    z_identically_zero = all(value == 0 for value in z_coefficients)
    slope = add(m1["b"], -m0["b"])
    if beta == 0:
        branch = "BETA_ZERO_AFFINE"
        affine = True
    elif m0["kappa"] == 0 and m1["kappa"] == 0:
        branch = "BOTH_RADICANDS_CONSTANT"
        affine = True
    elif m0["coefficients"] == m1["coefficients"]:
        branch = "IDENTICAL_RADICAND_POLYNOMIALS"
        affine = True
    elif m0["kappa"] == 0:
        branch = "STRICTLY_CONVEX_ONE_NONCONSTANT_RADICAND"
        affine = False
    elif m1["kappa"] == 0:
        branch = "STRICTLY_CONCAVE_ONE_NONCONSTANT_RADICAND"
        affine = False
    else:
        branch = "NONAFFINE_TWO_NONCONSTANT_RADICANDS"
        affine = False
    require(beta == 0 or z_identically_zero is affine, "AFFINE_IDENTITY_CHECK")
    singleton = lower == upper
    if singleton:
        curvature_roots, stationary_roots, candidate_bound = 0, 0, 1
        stationary_description = "EMPTY_INTERVAL_INTERIOR"
    elif affine:
        curvature_roots = None
        stationary_roots = None if slope == 0 else 0
        candidate_bound = 2
        stationary_description = ("EVERY_INTERIOR_POINT" if slope == 0
                                  else "NO_STATIONARY_POINT")
    elif m0["kappa"] == 0:
        curvature_roots, stationary_roots, candidate_bound = 0, 1, 3
        stationary_description = "AT_MOST_ONE"
    elif m1["kappa"] == 0:
        curvature_roots, stationary_roots, candidate_bound = 0, 1, 2
        stationary_description = "AT_MOST_ONE_BUT_MINIMUM_AT_ENDPOINTS"
    else:
        curvature_roots, stationary_roots, candidate_bound = 2, 3, 5
        stationary_description = "AT_MOST_THREE"
    moments = []
    for m in (m0, m1):
        moments.append(dict(b=encode(m["b"]), c=encode(m["c"]), d=encode(m["d"]),
                            variance_at_law_b=encode(m["variance_b"]),
                            P_coefficients_ascending=[encode(x) for x in m["coefficients"]],
                            kappa=encode(m["kappa"])))
    return dict(schema=SCHEMA, beta=encode(beta), delta=encode(delta),
                interval=[encode(lower),encode(upper)], theta=encode(theta),
                moments=moments, P_at_theta=[encode(p0),encode(p1)],
                kappa=[encode(m0["kappa"]),encode(m1["kappa"])],
                Z_coefficients_ascending=[encode(x) for x in z_coefficients],
                Z_at_theta=encode(z), Z_sign=z_sign, curvature_sign=curvature_sign,
                branch=branch, algebraically_affine_curve=affine,
                affine_slope=encode(slope) if affine else None,
                Z_identically_zero=z_identically_zero,
                singleton_interval=singleton,
                distinct_interior_curvature_root_count_bound=curvature_roots,
                distinct_interior_stationary_root_count_bound=stationary_roots,
                stationary_description=stationary_description,
                sufficient_minimum_candidate_location_count_bound=candidate_bound,
                count_bound_is_structural_only=True,
                null_root_bound_semantics="INFINITELY_MANY_INTERIOR_ROOTS_ON_A_NONDEGENERATE_INTERVAL",
                point_curvature_zero_claimed_stationary=False,
                critical_points_computed=False,
                root_isolation_performed=False,
                NDU_function_values_computed=False,
                global_minimum_computed=False,
                actual_task_covered=False,
                complete_payoff_laws_authenticated=False,
                same_causal_law_authenticated=False,
                policy_adoption_admitted=False,
                required_external_bindings=[
                    "Fixed two laws and their common theta for the complete paired payoffs",
                    "Exact endpoint moments and mean slopes for both full-cost payoffs",
                    "Shared beta>=0 and delta>0",
                    "Unchanged candidate/payoff/law identity for any later root use"
                ])
