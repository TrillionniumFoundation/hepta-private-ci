"""Independent exact-rational and higher-precision interval certificates.

No candidate module is imported here. Log bounds use exact integer powers
n**(2r+1), d**(2r+1), independently rounded term by term at Q384, 80 terms.
They do not reuse the candidate's Q192 rounded power recurrence.
"""
from fractions import Fraction

K, F = 65536, 10000
SCALE_BITS, TERMS = 384, 80
SCALE = 1 << SCALE_BITS
FEES = (0, 1, 5, 10, 50)
MIN_BITS, MAX_BITS = 0x3F80000000000000, 0x3FEFC00000000000
BAD_INPUT, UNCERTAIN = 0xFFFFFFFF, 0xFFFFFFFD


def need(ok, message):
    if type(ok) is not bool or not ok:
        raise AssertionError(message)


def ceil_ratio(n, d):
    need(type(n) is type(d) is int and d > 0, "signed rational division")
    return -((-n)//d)


def fraction_from_word(bits):
    need(type(bits) is int and MIN_BITS <= bits <= MAX_BITS, "oracle probability domain")
    exponent = (bits >> 52) & 2047
    numerator = (bits & 0xFFFFFFFFFFFFF)+(1 << 52)
    return Fraction(numerator, 1 << (1075-exponent))


def certify_nearest(original, bits):
    """Midpoint criterion independently checks the panel's integer converter."""
    need(type(original) is Fraction and MIN_BITS <= bits <= MAX_BITS, "RNE certification input")
    middle = fraction_from_word(bits)
    def dyadic(word):
        exponent = (word >> 52) & 2047
        need(1 <= exponent <= 1022, "normal neighbor")
        return Fraction((word & 0xFFFFFFFFFFFFF)+(1 << 52), 1 << (1075-exponent))
    lower = (dyadic(bits-1)+middle)/2
    upper = (middle+dyadic(bits+1))/2
    if bits & 1:
        need(lower < original < upper, "odd-significand RNE open cell")
    else:
        need(lower <= original <= upper, "even-significand RNE closed cell")
    return middle-original


def independent_bracket(q, fee):
    need(type(q) is Fraction and Fraction(1, 128) <= q <= Fraction(127, 128)
         and type(fee) is int and fee in FEES, "exact continuous optimum domain")
    cost = Fraction(fee, F)
    signal = 2*q-1
    if abs(signal) <= cost:
        optimum = Fraction(0)
        mode = 0
    else:
        optimum = K*(abs(signal)-cost)/(1-cost*cost)
        if signal < 0:
            optimum = -optimum
        mode = 1
    left = optimum.numerator//optimum.denominator
    right = ceil_ratio(optimum.numerator, optimum.denominator)
    need(-64512 <= left <= right <= 64512 and right-left in (0, 1),
         "independent full-grid adjacent optimum")
    return left, right, mode


def value(j, y, fee):
    need(type(j) is type(y) is type(fee) is int and -64512 <= j <= 64512
         and y in (-1, 1) and fee in FEES, "oracle factor domain")
    result = F*K+F*j*y-fee*abs(j)
    need(7014400 <= result <= 1300480000, "oracle positive wealth bound")
    return result


def log_ratio(a, b, counters):
    need(type(a) is type(b) is int and 7014400 <= min(a, b)
         and max(a, b) <= 1300480000 and abs(a-b) <= 10050,
         "oracle adjacent factor ratio")
    counters["log_intervals"] += 1
    if a == b:
        return 0, 0
    n, d = abs(a-b), a+b
    need((n << 10) < d, "independent narrow-ratio proof")
    n2, d2 = n*n, d*d
    npow, dpow = n, d
    low, high = 0, 0
    for r in range(TERMS):
        numerator = 2*SCALE*npow
        denominator = (2*r+1)*dpow
        quotient, remainder = divmod(numerator, denominator)
        low += quotient
        high += quotient+int(remainder != 0)
        npow *= n2
        dpow *= d2
        counters["log_terms"] += 1
        need(npow.bit_length() <= 2254 and dpow.bit_length() <= 5152,
             "fixed 80-term exact-power width")
    # First omitted odd power is 161. Positive geometric majorant includes
    # all subsequent denominators conservatively, without floating arithmetic.
    tail_numerator = 2*SCALE*npow*d2
    tail_denominator = 161*dpow*(d2-n2)
    tail = ceil_ratio(tail_numerator, tail_denominator)
    need(0 < tail <= 1, "strictly positive sub-Q384 tail ceiling")
    high += tail
    need(0 <= low <= high < 1 << 376, "independent signed-log magnitude")
    return (low, high) if a > b else (-high, -low)


def gain(q, fee, left, right, counters):
    need(right == left+1, "oracle adjacent grid points")
    minus = log_ratio(value(right, -1, fee), value(left, -1, fee), counters)
    plus = log_ratio(value(right, 1, fee), value(left, 1, fee), counters)
    n, d = q.numerator, q.denominator
    denominator = d << (SCALE_BITS-128)
    low = ((d-n)*minus[0]+n*plus[0])//denominator
    high = ceil_ratio((d-n)*minus[1]+n*plus[1], denominator)
    need(low <= high, "independent gain interval")
    return low, high


def decode_output(raw):
    need(type(raw) is bytes and len(raw) == 96 and raw[:8] == b"FEEOUTR1",
         "complete candidate output bytes")
    words = [int.from_bytes(raw[i:i+8], "little") for i in range(8, 64, 8)]
    need(words[0] == 1, "candidate output version")
    return {"bits": words[1], "fee": words[2], "left": words[3]-K,
            "right": words[4]-K, "chosen": words[5]-K, "mode": words[6],
            "low": int.from_bytes(raw[64:80], "little", signed=True),
            "high": int.from_bytes(raw[80:96], "little", signed=True)}


def audit_numeric(case, result, counters, uncertain_coarse=None):
    code, after_output, after_work = result
    source = case["source"]
    bits, fee = (int.from_bytes(source[p:p+8], "little") for p in (16, 24))
    q = fraction_from_word(bits)
    left, right, mode = independent_bracket(q, fee)
    need(after_work == case["workspace_before"], "work is unchanged")
    certificate = {"ordinal": case["ordinal"], "left": left, "right": right,
                   "probability": [str(q.numerator), str(q.denominator)],
                   "return_code": code}
    if left == right:
        need(code == 96, "exact-optimum case must succeed")
        expected_fine = (0, 0)
    else:
        expected_fine = gain(q, fee, left, right, counters)
    certificate["independent_gain_q128"] = [str(v) for v in expected_fine]
    if code == UNCERTAIN:
        need(case["requirement"] == "numeric" and left != right
             and after_output == case["output_before"],
             "genuine public-domain conservative uncertainty retains output")
        need(type(uncertain_coarse) is tuple and len(uncertain_coarse) == 2
             and uncertain_coarse[0] <= 0 <= uncertain_coarse[1],
             "observed candidate uncertainty interval, not an invented exact tie")
        need(uncertain_coarse[0] <= expected_fine[0] <= expected_fine[1] <= uncertain_coarse[1],
             "higher-precision interval contained in uncertainty interval")
        certificate["candidate_gain_q128"] = [str(v) for v in uncertain_coarse]
        certificate["scope"] = "conservative_uncertainty_not_exact_tie"
        return certificate
    need(code == 96, "legal input success or explicitly permitted uncertainty")
    out = decode_output(after_output)
    need((out["bits"], out["fee"], out["left"], out["right"]) == (bits, fee, left, right),
         "independent request and adjacent-bracket binding")
    if left == right:
        need(out["chosen"] == left and out["mode"] == mode
             and out["low"] == out["high"] == 0,
             "deadzone/exact-integer optimum serialization")
    else:
        need(out["low"] <= expected_fine[0] <= expected_fine[1] <= out["high"],
             "higher-precision certificate inside full reported Q128 enclosure")
        if out["mode"] == 2:
            need(out["chosen"] == left and out["high"] < 0 and expected_fine[1] < 0,
                 "strictly better left grid neighbor")
        else:
            need(out["mode"] == 3 and out["chosen"] == right
                 and out["low"] > 0 and expected_fine[0] > 0,
                 "strictly better right grid neighbor")
    if case["group"] == "saved_rational":
        original = Fraction(*(int(v) for v in case["origin"]["exact_probability"]))
        error = certify_nearest(original, bits)
        need(out["chosen"] == case["origin"]["stored_action"],
             "all original saved fee-aware Q16 actions retained")
        certificate["projection_error"] = [str(error.numerator), str(error.denominator)]
        certificate["stored_action"] = case["origin"]["stored_action"]
        counters["saved_actions_equal"] += 1
    certificate.update(chosen=out["chosen"], mode=out["mode"],
                       candidate_gain_q128=[str(out["low"]), str(out["high"])])
    return certificate


def check_limb_components(limb):
    """32 reference-only helper checks; these are not native Core coverage."""
    records = []
    def digits(n, cap):
        need(0 <= n < 1 << (16*cap), "test-vector width")
        return [(n >> (16*i)) & 65535 for i in range(cap)]
    values = [0]
    for n in (1, (1 << 123)-1, 1 << 123, (1 << 123)+1, (1 << 244)-1):
        values.extend((n, -n))
    for n in values:
        for ceiling in (False, True):
            sign = (n > 0)-(n < 0)
            got = limb.endpoint_to_q128((sign, digits(abs(n), 16)), ceiling)
            encoded = limb.signed_bytes(got)
            expected = ceil_ratio(n, 1 << 123) if ceiling else n//(1 << 123)
            need(encoded == expected.to_bytes(16, "little", signed=True),
                 "signed endpoint floor/ceil and two's-complement bytes")
            records.append({"kind": "signed_projection", "input": str(n),
                            "ceiling": ceiling, "expected": str(expected)})
    vectors = ((1, 0, 0), (17, 1, 0), (17, 1, 16),
               ((1 << 85)-1, 64512, 0), ((1 << 85)-1, 64512, (1 << 85)-2),
               (65537, 32768, 1), ((1 << 63)+1, 17, (1 << 63)),
               (1 << 40, 65535, 0))
    # The last vector intentionally exceeds the public MAX_ACTION helper guard.
    for index, (d, q, r) in enumerate(vectors):
        n = d*q+r
        if index == 7:
            try:
                limb.bracket_division(digits(n, 8), digits(d, 8))
            except limb.LimbGuard:
                pass
            else:
                raise AssertionError("oversized quotient helper must reject")
            records.append({"kind": "bracket_helper_refusal", "numerator": str(n),
                            "denominator": str(d)})
        else:
            qq, rr = limb.bracket_division(digits(n, 8), digits(d, 8))
            need(qq == q and rr == digits(r, 8), "bounded 16-round integer division")
            records.append({"kind": "bracket_division", "quotient": q,
                            "remainder": str(r), "denominator": str(d)})
    for cap, numerator, denominator in ((8, 1, 0), (7, 1, 1)):
        try:
            limb.bracket_division(digits(numerator, cap), digits(denominator, cap))
        except limb.LimbGuard:
            pass
        else:
            raise AssertionError("invalid bounded helper must reject")
        records.append({"kind": "helper_shape_refusal", "cap": cap,
                        "numerator": numerator, "denominator": denominator})
    need(len(records) == 32, "fixed 32 internal-reference checks")
    return records
