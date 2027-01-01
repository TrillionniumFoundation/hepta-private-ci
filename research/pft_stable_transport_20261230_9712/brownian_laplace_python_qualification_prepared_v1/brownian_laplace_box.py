"""Fixed-work rational enclosures for two-discount Brownian identification.

Preparation only. No float, sampling, model, or adaptive rootfinding loop.
Inputs are externally guaranteed intervals, not statistical estimates.
"""
from fractions import Fraction
from math import gcd, isqrt

SCHEMA = "hepta.brownian.unconditional-laplace-box.v1"
CONTRACT = "continuous_unconditional_first_hit_laplace"
LOG_BITS = 256
LOG_TERMS = 96
SCALE = 1 << LOG_BITS
INPUT_BITS = 128
FRACTION_BITS = 8192
INTEGER_BITS = 32768
WORK_CAP = 20000


class InputRejected(ValueError):
    pass


class BoundNotEstablished(ValueError):
    pass


class ArithmeticBudgetExceeded(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise InputRejected(reason)


class Work:
    def __init__(self, trace):
        self.data = {"attempted": 0, "admitted": 0, "returned": 0,
                     "validated": 0, "counts": {}, "maximum_integer_bits": 0,
                     "maximum_fraction_bits": 0}
        trace["arithmetic"] = self.data

    def call(self, name, function, rational=False):
        d = self.data
        d["attempted"] += 1
        if d["attempted"] > WORK_CAP:
            raise ArithmeticBudgetExceeded("EXPLICIT_WORK_CAP")
        d["admitted"] += 1
        d["counts"][name] = d["counts"].get(name, 0) + 1
        value = function()
        d["returned"] += 1
        if rational:
            bits = max(abs(value.numerator).bit_length(),
                       value.denominator.bit_length())
            d["maximum_fraction_bits"] = max(d["maximum_fraction_bits"], bits)
            if bits > FRACTION_BITS:
                raise ArithmeticBudgetExceeded("CANONICAL_FRACTION_BITS")
        else:
            bits = abs(value).bit_length()
            d["maximum_integer_bits"] = max(d["maximum_integer_bits"], bits)
            if bits > INTEGER_BITS:
                raise ArithmeticBudgetExceeded("RETAINED_INTEGER_BITS")
        d["validated"] += 1
        return value

    def add(self, a, b):
        return self.call("integer.add", lambda: a + b)

    def sub(self, a, b):
        return self.call("integer.subtract", lambda: a - b)

    def mul(self, a, b):
        return self.call("integer.multiply", lambda: a * b)

    def shift(self, a, b):
        need(type(b) is int and 0 <= b <= 2 * LOG_BITS, "SHIFT_RANGE")
        return self.call("integer.left_shift", lambda: a << b)

    def floor_div(self, a, b):
        need(a >= 0 and b > 0, "NONNEGATIVE_DIVISION")
        return self.call("integer.floor_divide", lambda: a // b)

    def ceil_div(self, a, b):
        need(a >= 0 and b > 0, "NONNEGATIVE_DIVISION")
        return self.call("integer.ceil_divide", lambda: (a + b - 1) // b)

    def root(self, a):
        need(a >= 0, "NONNEGATIVE_SQRT")
        return self.call("integer.isqrt", lambda: isqrt(a))

    def fraction(self, n, d=1):
        need(d > 0, "POSITIVE_DENOMINATOR")
        return self.call("fraction.construct", lambda: Fraction(n, d), True)

    def fadd(self, a, b):
        return self.call("fraction.add", lambda: a + b, True)

    def fsub(self, a, b):
        return self.call("fraction.subtract", lambda: a - b, True)

    def fmul(self, a, b):
        return self.call("fraction.multiply", lambda: a * b, True)

    def fdiv(self, a, b):
        need(b != 0, "NONZERO_DIVISOR")
        return self.call("fraction.divide", lambda: a / b, True)


def input_fraction(pair, work):
    need(type(pair) is list and len(pair) == 2, "RATIONAL_PAIR")
    for token in pair:
        need(type(token) is str and 1 <= len(token) <= 39 and
             all("0" <= c <= "9" for c in token), "INTEGER_DECIMAL_TOKEN")
        need(token == "0" or token[0] != "0", "CANONICAL_INTEGER_TOKEN")
    n, d = (int(token) for token in pair)
    need(d > 0, "POSITIVE_INPUT_DENOMINATOR")
    need(n.bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS,
         "INPUT_BIT_CAP")
    common = work.call("input.gcd", lambda: gcd(n, d))
    need(common == 1, "CANONICAL_RATIONAL_REQUIRED")
    return work.fraction(n, d)


def rat(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def interval(lo, hi):
    need(lo <= hi, "INTERNAL_INTERVAL_ORDER")
    return {"lower": rat(lo), "upper": rat(hi)}


def log_from_atanh_ratio(n, d, work, trace):
    """Enclose log((1+z)/(1-z)); z=n/d in [0,1/3], units 2^-256."""
    need(n >= 0 and d > 0 and work.mul(3, n) <= d, "ATANH_DOMAIN")
    trace["log_series_attempted"] += 1
    scaled = work.mul(SCALE, n)
    zlo = work.floor_div(scaled, d)
    zhi = work.ceil_div(scaled, d)
    square_lo = work.floor_div(work.mul(zlo, zlo), SCALE)
    square_hi = work.ceil_div(work.mul(zhi, zhi), SCALE)
    power_lo, power_hi = zlo, zhi
    sum_lo = sum_hi = 0
    for j in range(LOG_TERMS):
        trace["series_terms_attempted"] += 1
        odd = 2 * j + 1
        term_lo = work.floor_div(power_lo, odd)
        term_hi = work.ceil_div(power_hi, odd)
        sum_lo = work.add(sum_lo, term_lo)
        sum_hi = work.add(sum_hi, term_hi)
        trace["series_terms_completed"] += 1
        if j + 1 < LOG_TERMS:
            power_lo = work.floor_div(work.mul(power_lo, square_lo), SCALE)
            power_hi = work.ceil_div(work.mul(power_hi, square_hi), SCALE)
    lower = work.mul(2, sum_lo)
    # True analytic tail < 2^-256 for 96 terms and true z <= 1/3.
    # z=0 has exactly zero tail and zero rounded terms.
    upper = work.add(work.mul(2, sum_hi), 0 if n == 0 else 1)
    need(0 <= lower <= upper, "INTERNAL_LOG_ORDER")
    trace["log_series_completed"] += 1
    return lower, upper


def minus_log(q, log_two, work, trace):
    """Exact power-of-two reduction, then directed interval subtraction."""
    n, d = q.numerator, q.denominator
    need(0 < n < d, "STRICT_Q_DOMAIN")
    trace["range_reductions_attempted"] += 1
    exponent = max(0, d.bit_length() - n.bit_length())
    shifted = work.shift(n, exponent)
    if shifted < d:
        exponent += 1
        shifted = work.shift(n, exponent)
    need(d <= shifted < work.mul(2, d), "RANGE_REDUCTION")
    log_lo, log_hi = log_from_atanh_ratio(
        work.sub(shifted, d), work.add(shifted, d), work, trace)
    lower = work.sub(work.mul(exponent, log_two[0]), log_hi)
    upper = work.sub(work.mul(exponent, log_two[1]), log_lo)
    lower = max(0, lower)
    need(lower <= upper, "INTERNAL_MINUS_LOG_ORDER")
    trace["range_reductions_completed"] += 1
    trace["log_witnesses"].append({
        "q": rat(q), "dyadic_exponent": exponent,
        "negative_log_lower_units": str(lower),
        "negative_log_upper_units": str(upper), "scale_bits": LOG_BITS})
    return work.fraction(lower, SCALE), work.fraction(upper, SCALE)


def sqrt_interval(lo, hi, work, trace):
    need(0 < lo <= hi, "POSITIVE_VARIANCE_INTERVAL")
    answers = []
    for value, upper in ((lo, False), (hi, True)):
        trace["sqrt_attempted"] += 1
        scaled_n = work.shift(value.numerator, 2 * LOG_BITS)
        quotient = work.floor_div(scaled_n, value.denominator)
        root = work.root(quotient)
        root_square_scaled = work.mul(work.mul(root, root), value.denominator)
        successor = work.add(root, 1)
        successor_square_scaled = work.mul(
            work.mul(successor, successor), value.denominator)
        need(root_square_scaled <= scaled_n < successor_square_scaled,
             "ISQRT_ENDPOINT_WITNESS")
        if upper and root_square_scaled != scaled_n:
            root = successor
        answers.append(work.fraction(root, SCALE))
        trace["sqrt_completed"] += 1
    return answers


def invert_laplace_box(request, trace):
    """One fixed-work call. The caller owns an initially empty plain dict."""
    if type(trace) is not dict or trace:
        raise InputRejected("EMPTY_PLAIN_TRACE_REQUIRED")
    trace.update(schema=SCHEMA, status="entered", attempted=1, returned=0,
                 enclosure_completed=0, log_series_attempted=0,
                 log_series_completed=0, series_terms_attempted=0,
                 series_terms_completed=0, range_reductions_attempted=0,
                 range_reductions_completed=0, sqrt_attempted=0,
                 sqrt_completed=0, log_witnesses=[], partial={})
    try:
        work = Work(trace)
        keys = {"schema", "observation_contract", "law_id", "source_id",
                "rho1", "rho2", "distance", "q1", "q2"}
        need(type(request) is dict and len(request) == len(keys) and
             all(type(k) is str and len(k) <= 32 for k in request) and
             set(request) == keys, "REQUEST_FIELDS")
        need(request["schema"] == SCHEMA, "SCHEMA_VERSION")
        need(request["observation_contract"] == CONTRACT,
             "UNCONDITIONAL_CONTINUOUS_CONTRACT_REQUIRED")
        for name in ("law_id", "source_id"):
            value = request[name]
            need(type(value) is str and 1 <= len(value) <= 128 and
                 all(32 <= ord(c) <= 126 for c in value), "DECLARED_ID_FORMAT")
        rho1 = input_fraction(request["rho1"], work)
        rho2 = input_fraction(request["rho2"], work)
        distance = input_fraction(request["distance"], work)
        need(0 < rho1 < rho2 and distance > 0, "POSITIVE_ORDERED_GEOMETRY")
        boxes = []
        for name in ("q1", "q2"):
            box = request[name]
            need(type(box) is list and len(box) == 2, "Q_INTERVAL_SHAPE")
            lo, hi = (input_fraction(pair, work) for pair in box)
            need(0 < lo <= hi < 1, "STRICT_Q_INTERVAL")
            boxes.append((lo, hi))
        trace["status"] = "enclosing_logs"
        log_two = log_from_atanh_ratio(1, 3, work, trace)
        trace["log_two"] = {"lower_units": str(log_two[0]),
                            "upper_units": str(log_two[1]),
                            "scale_bits": LOG_BITS}
        roots = []
        for lo, hi in boxes:
            lo_negative_log = minus_log(lo, log_two, work, trace)
            hi_negative_log = minus_log(hi, log_two, work, trace)
            lower = work.fdiv(hi_negative_log[0], distance)
            upper = work.fdiv(lo_negative_log[1], distance)
            roots.append((lower, upper))
        trace["partial"]["root_intervals"] = [interval(*box) for box in roots]
        if not all(0 < lo <= hi for lo, hi in roots):
            raise BoundNotEstablished("POSITIVE_ROOT_LOWER_NOT_RESOLVED")
        (l1, u1), (l2, u2) = roots
        if not l2 > u1:
            raise BoundNotEstablished("ROOT_BOXES_NOT_STRICTLY_SEPARATED")
        nlo = work.fsub(work.fdiv(rho2, u2), work.fdiv(rho1, l1))
        if not nlo > 0:
            raise BoundNotEstablished("UNIFORM_POSITIVE_VARIANCE_NOT_ESTABLISHED")
        nhi = work.fsub(work.fdiv(rho2, l2), work.fdiv(rho1, u1))
        dlo, dhi = work.fsub(l2, u1), work.fsub(u2, l1)
        two = work.fraction(2)
        vlo = work.fdiv(work.fmul(two, nlo), dhi)
        vhi = work.fdiv(work.fmul(two, nhi), dlo)
        need(0 < vlo <= vhi, "INTERNAL_VARIANCE_ORDER")
        mulo = work.fsub(work.fdiv(rho1, u1),
                        work.fdiv(work.fmul(vhi, u1), two))
        muhi = work.fsub(work.fdiv(rho1, l1),
                        work.fdiv(work.fmul(vlo, l1), two))
        sigma_lo, sigma_hi = sqrt_interval(vlo, vhi, work, trace)
        need(0 <= sigma_lo <= sigma_hi, "INTERNAL_SIGMA_ORDER")
        result = {
            "schema": SCHEMA, "status": "enclosed",
            "observation_contract": CONTRACT,
            "law_id": request["law_id"], "source_id": request["source_id"],
            "identity_scope": "caller declarations; not authenticated provenance",
            "known": {"rho1": rat(rho1), "rho2": rat(rho2),
                      "distance": rat(distance)},
            "q_intervals": [interval(*box) for box in boxes],
            "root_intervals": [interval(*box) for box in roots],
            "mu": interval(mulo, muhi), "variance": interval(vlo, vhi),
            "sigma": interval(sigma_lo, sigma_hi),
            "sigma_strictly_positive_from_variance": True,
            "sigma_reported_lower_is_positive": sigma_lo > 0,
            "precision": {"log_bits": LOG_BITS, "log_terms": LOG_TERMS,
                          "sqrt_bits": LOG_BITS},
            "scope": "common constant drift and positive variance; exact "
                     "unconditional continuous first-hit Laplace intervals",
            "statistical_confidence_constructed": False,
            "general_parameter_field_identification": False}
        trace["enclosure_completed"] = 1
        trace["returned"] = 1
        trace["status"] = "enclosed"
        return result
    except BoundNotEstablished as error:
        trace["status"] = "not_established"
        trace["reason"] = str(error)
        result = {"schema": SCHEMA, "status": "not_established",
                "reason": str(error), "enclosure": None,
                "partial": trace["partial"],
                "meaning": "the fixed sufficient box method did not establish "
                           "the enclosure; compatible models may still exist"}
        trace["returned"] = 1
        return result
    except Exception as error:
        trace["status"] = ("input_rejected" if isinstance(error, InputRejected)
                           else "arithmetic_budget_rejected"
                           if isinstance(error, ArithmeticBudgetExceeded)
                           else "failed")
        trace["error_type"] = type(error).__name__
        trace["reason"] = str(error)[:256]
        raise
