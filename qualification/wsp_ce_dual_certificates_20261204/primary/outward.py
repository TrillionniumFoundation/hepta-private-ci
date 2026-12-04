"""Integer outward bounds for positive-rational log and negative exp.

Intervals are closed integer endpoints in units of 2**-128. No floating
transcendental value participates in any returned bound.
"""

BITS = 128
SCALE = 1 << BITS
TERMS = 64
MAX_RANGE_SQUARINGS = 20


def ceildiv(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive divisor required")
    return -((-numerator) // denominator)


def ratio(numerator, denominator):
    if not isinstance(numerator, int) or not isinstance(denominator, int):
        raise ValueError("integer ratio required")
    if denominator <= 0:
        raise ValueError("positive rational denominator required")
    return (numerator * SCALE // denominator,
            ceildiv(numerator * SCALE, denominator))


def add(left, right):
    return left[0] + right[0], left[1] + right[1]


def subtract(left, right):
    return left[0] - right[1], left[1] - right[0]


def multiply(left, right):
    products = [a * b for a in left for b in right]
    return min(products) // SCALE, ceildiv(max(products), SCALE)


def divide_integer(value, positive):
    if positive <= 0:
        raise ValueError("positive divisor required")
    return value[0] // positive, ceildiv(value[1], positive)


def multiply_integer(value, integer):
    endpoints = value[0] * integer, value[1] * integer
    return min(endpoints), max(endpoints)


def _log_from_u(u):
    # The actual u is in [0,1/3]. Its rounded upper endpoint can be one
    # grid unit above 1/3, so the tail uses that upper endpoint explicitly.
    if u[0] < 0 or u[0] > u[1] or u[1] > ceildiv(SCALE, 3):
        raise ValueError("logarithm reduction outside fixed contract")
    square = multiply(u, u)
    term, total = u, (0, 0)
    for j in range(TERMS):
        total = add(total, divide_integer(term, 2 * j + 1))
        term = multiply(term, square)
    tail_upper = ceildiv(2 * term[1] * SCALE,
                         (2 * TERMS + 1) * (SCALE - square[1]))
    return 2 * total[0], 2 * total[1] + tail_upper


LOG_TWO = _log_from_u(ratio(1, 3))


def logarithm(numerator, denominator):
    if numerator <= 0 or denominator <= 0:
        raise ValueError("logarithm requires a positive rational")
    if max(numerator.bit_length(), denominator.bit_length()) > 8192:
        raise ValueError("logarithm input work limit")
    power = numerator.bit_length() - denominator.bit_length()
    if power >= 0:
        if numerator < denominator << power:
            power -= 1
    elif numerator << (-power) < denominator:
        power -= 1
    if power >= 0:
        reduced_numerator, reduced_denominator = numerator, denominator << power
    else:
        reduced_numerator, reduced_denominator = numerator << (-power), denominator
    if not reduced_denominator <= reduced_numerator < 2 * reduced_denominator:
        raise ValueError("logarithm reduction invariant")
    u = ratio(reduced_numerator - reduced_denominator,
              reduced_numerator + reduced_denominator)
    return add(_log_from_u(u), multiply_integer(LOG_TWO, power))


def negative_exponential(numerator, denominator):
    if numerator < 0 or denominator <= 0:
        raise ValueError("negative exponential requires nonnegative t")
    if numerator == 0:
        return SCALE, SCALE
    if max(numerator.bit_length(), denominator.bit_length()) > 8192:
        raise ValueError("exponential input work limit")
    squarings = max(0, numerator.bit_length() - denominator.bit_length())
    if numerator > denominator << squarings:
        squarings += 1
    if squarings > MAX_RANGE_SQUARINGS:
        raise ValueError("exponential spread exceeds fixed work contract")
    x = ratio(numerator, denominator << squarings)
    if not 0 <= x[0] <= x[1] <= SCALE:
        raise ValueError("exponential reduction invariant")
    term = total = (SCALE, SCALE)
    for j in range(1, TERMS + 1):
        term = divide_integer(multiply(term, x), j)
        total = add(total, term)
    following = divide_integer(multiply(term, x), TERMS + 1)
    tail = ceildiv(following[1] * SCALE * (TERMS + 2),
                   SCALE * (TERMS + 2) - x[1])
    exp_upper, exp_lower = total[1] + tail, total[0]
    result = (SCALE * SCALE // exp_upper, ceildiv(SCALE * SCALE, exp_lower))
    for _ in range(squarings):
        lower, upper = multiply(result, result)
        result = max(0, lower), min(SCALE, upper)
    return result


def logsumexp_loss(logits, denominator, label):
    if not logits or not 0 <= label < len(logits):
        raise ValueError("invalid class logits")
    maximum = max(logits)
    total = (0, 0)
    for value in logits:
        total = add(total, negative_exponential(maximum - value, denominator))
    if total[0] < SCALE:
        raise ValueError("maximum-logit term missing")
    lower = logarithm(total[0], SCALE)[0]
    upper = logarithm(total[1], SCALE)[1]
    return add((lower, upper), ratio(maximum - logits[label], denominator))
