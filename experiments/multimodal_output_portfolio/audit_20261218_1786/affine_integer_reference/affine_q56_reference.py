"""Bounded integer affine-utility arithmetic; no clock, source or label authority."""
Q32 = 1 << 32
Q56 = 1 << 56
NS_PER_SECOND = 1_000_000_000
MAX_ELAPSED_NS = 600 * NS_PER_SECOND
MAX_PARAMETER_RAW = 8 * Q32
MAX_INTERMEDIATE = (1 << 127) - 1


def ceil_div(n, d):
    if d <= 0:
        raise ValueError('positive denominator required')
    q, r = divmod(n, d)
    return q + (r != 0)


def nearest_even(n, d):
    if d <= 0:
        raise ValueError('positive denominator required')
    q, r = divmod(abs(n), d)
    if 2 * r > d or (2 * r == d and q % 2):
        q += 1
    return -q if n < 0 else q


def bound_constant_affine_segment(elapsed_ns, rate_q32, intercept_q32):
    """Enclose D=exp(-delta*t), H=integral exp(-delta*s)ds, B=c*H.

    Model time is exactly elapsed_ns/1e9; delta and c are exact Q32 parameters.
    All bounds and returned absolute errors use units 2**-56. Q32 outputs are
    nearest-even rounded interval midpoints. No floating-point or exp is used.
    """
    if any(type(x) is not int for x in (elapsed_ns, rate_q32, intercept_q32)):
        raise ValueError('exact integer input required')
    if not 0 <= elapsed_ns <= MAX_ELAPSED_NS:
        raise ValueError('elapsed model-clock domain')
    if not 0 <= rate_q32 <= MAX_PARAMETER_RAW:
        raise ValueError('nonnegative rate domain')
    if not -MAX_PARAMETER_RAW <= intercept_q32 <= MAX_PARAMETER_RAW:
        raise ValueError('driver intercept domain')
    trace = {'max_magnitude_bits': 0, 'checked_operations': 0}

    def check(v):
        if abs(v) > MAX_INTERMEDIATE:
            raise ArithmeticError('signed 128-bit intermediate exceeded')
        trace['max_magnitude_bits'] = max(trace['max_magnitude_bits'], abs(v).bit_length())
        trace['checked_operations'] += 1
        return v

    numerator = check(rate_q32 * elapsed_ns)
    k = 0
    while 2 * numerator > Q32 * NS_PER_SECOND * (1 << k):
        k += 1
    if k > 14:
        raise ArithmeticError('range reduction bound exceeded')
    denominator = NS_PER_SECOND << k
    rnum = check(numerator << 24)
    rlo, rhi = rnum // denominator, ceil_div(rnum, denominator)
    if not 0 <= rlo <= rhi <= Q56 // 2:
        raise ArithmeticError('reduced argument interval')
    snum = check(elapsed_ns * Q56)
    slo, shi = snum // denominator, ceil_div(snum, denominator)
    tlo = thi = plo = phi = hlo = hhi = Q56
    p16hi = h16hi = None
    for j in range(1, 18):
        tlo = check(tlo * rlo) // (Q56 * j)
        thi = ceil_div(check(thi * rhi), Q56 * j)
        ulo, uhi = tlo // (j + 1), ceil_div(thi, j + 1)
        if j % 2:
            plo, phi = check(plo - thi), check(phi - tlo)
            hlo, hhi = check(hlo - uhi), check(hhi - ulo)
        else:
            plo, phi = check(plo + tlo), check(phi + thi)
            hlo, hhi = check(hlo + ulo), check(hhi + uhi)
        if j == 16:
            p16hi, h16hi = phi, hhi
    # P17 bounds below, P16 above; intersect the known function range [0,1].
    dlo, dhi = max(0, plo), min(Q56, p16hi)
    hlo, hhi = max(0, hlo), min(Q56, h16hi)
    if not 0 <= dlo <= dhi <= Q56 or not 0 <= hlo <= hhi <= Q56:
        raise ArithmeticError('initial enclosure order')
    hlo, hhi = check(slo * hlo) // Q56, ceil_div(check(shi * hhi), Q56)
    hhi = min(hhi, shi)
    for stage in range(1, k + 1):
        # Both recurrences consume the previous D and H, before assignment.
        ndlo = check(dlo * dlo) // Q56
        ndhi = ceil_div(check(dhi * dhi), Q56)
        nhlo = check(hlo * (Q56 + dlo)) // Q56
        nhhi = ceil_div(check(hhi * (Q56 + dhi)), Q56)
        time_hi = ceil_div(check(snum << stage), denominator)
        dlo, dhi, hlo, hhi = ndlo, min(Q56, ndhi), nhlo, min(time_hi, nhhi)
        if not 0 <= dlo <= dhi <= Q56 or not 0 <= hlo <= hhi:
            raise ArithmeticError('doubled enclosure order')
    products = (check(intercept_q32 * hlo), check(intercept_q32 * hhi))
    blo, bhi = min(products) // Q32, ceil_div(max(products), Q32)
    shift = 1 << 24
    d = nearest_even(check(dlo + dhi), 2 * shift)
    b = nearest_even(check(blo + bhi), 2 * shift)
    de = max(abs(d * shift - dlo), abs(d * shift - dhi))
    be = max(abs(b * shift - blo), abs(b * shift - bhi))
    if not 0 <= d <= Q32 or not -(1 << 63) <= b < (1 << 63):
        raise ArithmeticError('Q32 output range')
    return {'elapsed_ns': elapsed_ns, 'rate_q32': rate_q32, 'intercept_q32': intercept_q32,
            'subdivisions_log2': k, 'discount_bounds_q56': [dlo, dhi],
            'integral_bounds_q56': [hlo, hhi], 'instant_bounds_q56': [blo, bhi],
            'discount_q32': d, 'instant_q32': b, 'discount_error_q56': de,
            'instant_error_q56': be, 'arithmetic_trace': trace}
