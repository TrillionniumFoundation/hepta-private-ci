"""Exact conditional ACT error bookkeeping. No backend or authority is inferred."""
from fractions import Fraction

def _q(x):
    if type(x) is int:
        x = Fraction(x)
    if type(x) is not Fraction:
        raise ValueError("EXACT_RATIONAL_REQUIRED")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 4096:
        raise ValueError("RATIONAL_METADATA_LIMIT")
    return x

def _nonnegative(x):
    x = _q(x)
    if x < 0:
        raise ValueError("NONNEGATIVE_BOUND_REQUIRED")
    return x

def _vector(xs, n):
    if type(xs) not in (list, tuple) or len(xs) != n:
        raise ValueError("EXACT_BOUND_VECTOR_SHAPE")
    return tuple(_nonnegative(x) for x in xs)

def gamma(k, u):
    if type(k) is not int or k < 0:
        raise ValueError("OPERATION_COUNT")
    u = _nonnegative(u)
    if k*u >= 1:
        raise ValueError("GAMMA_DOMAIN")
    return k*u/(1-k*u)

def linear_tree_error(n, absolute_term_sum, u, eta):
    """Conditional on each product once, an addition tree and bound local errors."""
    if type(n) is not int or not 1 <= n <= 772:
        raise ValueError("FIXED_LINEAR_DIMENSION")
    s, u, eta = map(_nonnegative, (absolute_term_sum, u, eta))
    g = gamma(n+1, u)
    return g*s + (2*n+1)*eta/(1-(n+1)*u)

def scalar_gelu_formula_error(radius, alpha_abs, alpha_error, erf_error, u, eta):
    """Only the explicitly bound Gelu.h expression, not arbitrary oneDNN kernels."""
    r, a, ac, er, u, eta = map(_nonnegative,
        (radius, alpha_abs, alpha_error, erf_error, u, eta))
    ey = r*ac + u*r*a + eta
    ee = er + 2*ey
    ev = (1+u)*ee + 2*u + eta
    eq = u*r/2 + eta
    return r*ev/2 + eq*(2+ev) + u*(r/2+eq)*(2+ev) + eta

def summary_error_bounds(ep, elog, ed, log7_lower, log7_upper,
                         log_abs_bound, clamped_entropy_lipschitz, u, eta):
    """All log/softmax bounds are supplied certificates, not measured here."""
    ep, elog, ed, dl, du, ll, lip, u, eta = map(_nonnegative,
        (ep, elog, ed, log7_lower, log7_upper, log_abs_bound,
         clamped_entropy_lipschitz, u, eta))
    if not (ep <= 1 and 0 < dl <= du and ed < dl):
        raise ValueError("SUMMARY_DOMAIN")
    total = 7*(1+ep)*(ll+elog)
    en = 7*lip*ep + 7*(1+ep)*elog + linear_tree_error(7,total,u,eta)
    entropy = (en+ed)/(dl-ed) + u*(du+en)/(dl-ed) + eta
    return (ep, 2*ep+u*(1+2*ep)+eta, entropy, u*Fraction(7,255)+eta)

def nested_ACT_gap_error(coeff_abs, summary_weights_abs, summary_errors,
                         affine_errors, gelu_errors, base_errors,
                         B_abs, A_dot_error, B_multiply_errors, final_add_errors):
    """Real F32-word output difference. F64 OOD subtraction is separate."""
    c = _vector(coeff_abs,256)
    se = _vector(summary_errors,4)
    ae = _vector(affine_errors,256)
    ge = _vector(gelu_errors,256)
    be = _vector(base_errors,2)
    bs = _vector(B_abs,2)
    me = _vector(B_multiply_errors,2)
    ad = _vector(final_add_errors,2)
    eA = _nonnegative(A_dot_error)
    if type(summary_weights_abs) not in (list,tuple) or len(summary_weights_abs)!=256:
        raise ValueError("ACT_SUMMARY_WEIGHT_SHAPE")
    w = tuple(_vector(row,4) for row in summary_weights_abs)
    hidden = tuple(Fraction(5,4)*(ae[j]+sum((w[j][k]*se[k] for k in range(4)),Fraction(0)))+ge[j] for j in range(256))
    propagation = sum((c[j]*hidden[j] for j in range(256)),Fraction(0))
    nested = sum(be)+sum(bs)*eA+sum(me)+sum(ad)
    return {"hidden_error_bounds":hidden, "hidden_propagation":propagation,
            "nested_output_rounding":nested, "ACT_gap_error":propagation+nested}

def consumer_error_budget(temperature, softmax2_probability_error,
                          threshold_literal_error, u64=Fraction(1,1<<52)):
    """Non-OOD branch; finite F32 inputs and qualified binary64 operations."""
    t, ep, et, u = map(_nonnegative,
        (temperature, softmax2_probability_error, threshold_literal_error,u64))
    if not (1 <= t <= 1_000_000 and 0 < u <= Fraction(1,1<<52)):
        raise ValueError("FIXED_CONSUMER_DOMAIN")
    # 10*(1+u)/(1-u) < 11; F32 spacing gives sum(abs(z))/T <= 22*2^24.
    division_gap_error = 22*(1<<24)*u
    delta = ep + division_gap_error/4 + et
    if delta > Fraction(1,12):
        raise ValueError("LOGIT_MEAN_VALUE_DOMAIN")
    return {"division_gap_error":division_gap_error,
            "total_probability_and_literal_error":delta,
            "below_ACT_threshold_error":t*Fraction(36,5)*delta,
            "positive_OOD_threshold_error":20*t*u/(1-u)}

def conditional_below_ACT(room, baseline_error, candidate_uniform_error,
                           temperature, softmax2_probability_error,
                           threshold_literal_error):
    room = _q(room)
    e0, ec = map(_nonnegative,(baseline_error,candidate_uniform_error))
    consumer = consumer_error_budget(temperature,softmax2_probability_error,
                                      threshold_literal_error)
    total = e0+ec+consumer["below_ACT_threshold_error"]
    return {"schema":"hepta.pocket-act.conditional-error-bookkeeping.v1",
            "room":room,"total_error_bound":total,"strict_surplus":room-total,
            "inequality_holds_for_supplied_bounds_only":room>total,
            "actual_Pocket_backend_verified":False,
            "actual_ACT_excluded":None,
            "scientific_execution_admitted":False,
            "caller_bound_values_are_not_semantic_certificates":True,
            "consumer":consumer}
