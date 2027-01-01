"""SOURCE_ONLY: checked integer specification, not a HIA execution receipt."""
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
RATIO_MAX, SCALE_MAX = (1 << 31) - 1, 1 << 20
VALUE_MAX, COEFFICIENT_MAX = 1 << 40, 1 << 42
OUTCOMES_MAX, ACTIONS_MAX, HORIZON_MAX = 64, 16, 32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def word(value):
    require(type(value) is int and I64_MIN <= value <= I64_MAX, "signed64 word, not bool/float")
    return value


def scale_word(scale):
    word(scale)
    require(1 <= scale <= SCALE_MAX and scale & (scale - 1) == 0, "S=2^k, 0<=k<=20")
    return scale


def add64(a, b):
    word(a)
    word(b)
    require((b <= 0 or a <= I64_MAX - b) and (b >= 0 or a >= I64_MIN - b), "addition overflow")
    return a + b


def sub64(a, b):
    word(a)
    word(b)
    require((b <= 0 or a >= I64_MIN + b) and (b >= 0 or a <= I64_MAX + b), "subtraction overflow")
    return a - b


def nonnegative_divmod63(numerator, denominator):
    word(numerator)
    word(denominator)
    require(numerator >= 0 and denominator > 0, "nonnegative dividend, positive divisor")
    quotient = remainder = 0
    for bit in range(62, -1, -1):
        remainder = add64(add64(remainder, remainder), (numerator >> bit) & 1)
        if remainder >= denominator:
            remainder = sub64(remainder, denominator)
            quotient |= 1 << bit
    return quotient, remainder


def trunc_divmod64(numerator, denominator):
    word(numerator)
    word(denominator)
    require(denominator > 0, "positive divisor; no MIN/-1 case")
    if numerator >= 0:
        return nonnegative_divmod63(numerator, denominator)
    # -(n+1) fits even for MIN. Never compute abs(MIN), -MIN, or a+d-1.
    quotient, remainder = nonnegative_divmod63(-add64(numerator, 1), denominator)
    if remainder == denominator - 1:
        return sub64(-quotient, 1), 0
    return -quotient, -add64(remainder, 1)


def floor_div64(numerator, denominator):
    quotient, remainder = trunc_divmod64(numerator, denominator)
    return sub64(quotient, 1) if remainder < 0 else quotient


def ceil_div64(numerator, denominator):
    quotient, remainder = trunc_divmod64(numerator, denominator)
    return add64(quotient, 1) if remainder > 0 else quotient


def mul64(a, b):
    word(a)
    word(b)
    if a == 0 or b == 0:
        return 0
    if a > 0 and b > 0:
        require(a <= floor_div64(I64_MAX, b), "multiplication overflow")
    elif a > 0:
        require(b >= ceil_div64(I64_MIN, a), "multiplication overflow")
    elif b > 0:
        require(a >= ceil_div64(I64_MIN, b), "multiplication overflow")
    else:
        require(b != I64_MIN, "multiplication overflow")
        require(a >= -floor_div64(I64_MAX, -b), "multiplication overflow")
    return a * b


def band(value, limit=COEFFICIENT_MAX):
    require(type(value) is tuple and len(value) == 2, "two endpoint words")
    lo, hi = word(value[0]), word(value[1])
    require(-limit <= lo <= hi <= limit, "ordered bounded endpoints")
    return lo, hi


def rational(value):
    require(type(value) is tuple and len(value) == 2, "bounded rational wire pair")
    numerator, denominator = word(value[0]), word(value[1])
    require(-RATIO_MAX <= numerator <= RATIO_MAX and 1 <= denominator <= RATIO_MAX,
            "31bit source numerator/divisor")
    return numerator, denominator


def outward_band(lower, upper, scale, kind):
    scale_word(scale)
    require(kind in ("value", "probability", "discount"), "explicit field kind")
    ln, ld = rational(lower)
    un, ud = rational(upper)
    require(mul64(ln, ud) <= mul64(un, ld), "ordered exact source endpoints")
    if kind != "value":
        require(0 <= ln <= ld and 0 <= un <= ud, "unit interval source endpoints")
    result = (floor_div64(mul64(ln, scale), ld), ceil_div64(mul64(un, scale), ud))
    band(result, VALUE_MAX)
    if kind != "value":
        require(0 <= result[0] <= result[1] <= scale, "rounded unit interval")
    return result


def probability_box(boxes, scale):
    scale_word(scale)
    require(type(boxes) is tuple and 1 <= len(boxes) <= OUTCOMES_MAX, "bounded nonempty support")
    lower_sum = upper_sum = 0
    for interval in boxes:
        lo, hi = band(interval, scale)
        require(lo >= 0, "nonnegative probability endpoints")
        lower_sum, upper_sum = add64(lower_sum, lo), add64(upper_sum, hi)
    require(lower_sum <= scale <= upper_sum, "box intersects sum(q)=S")
    return lower_sum


def lp_extreme(boxes, coefficients, scale, sense):
    lower_sum = probability_box(boxes, scale)
    require(type(coefficients) is tuple and len(coefficients) == len(boxes), "complete coefficient vector")
    require(sense in ("minimum", "maximum"), "explicit optimization sense")
    for value in coefficients:
        require(-COEFFICIENT_MAX <= word(value) <= COEFFICIENT_MAX, "coefficient profile cap")
    order = list(range(len(boxes)))
    # At most2016 comparisons; maximum ties prefer the larger index.
    for position in range(len(order)):
        best = position
        for other in range(position + 1, len(order)):
            left = (coefficients[order[other]], order[other])
            right = (coefficients[order[best]], order[best])
            better = left < right if sense == "minimum" else left > right
            if better:
                best = other
        order[position], order[best] = order[best], order[position]
    weights = [interval[0] for interval in boxes]
    remaining = sub64(scale, lower_sum)
    for index in order:
        used = min(remaining, sub64(boxes[index][1], weights[index]))
        weights[index], remaining = add64(weights[index], used), sub64(remaining, used)
    require(remaining == 0, "all simplex mass assigned")
    total = 0
    for probability, coefficient in zip(weights, coefficients):
        total = add64(total, mul64(probability, coefficient))
    rounded = floor_div64(total, scale) if sense == "minimum" else ceil_div64(total, scale)
    return rounded, total, tuple(weights)


def discounted_band(discount, continuation, scale):
    scale_word(scale)
    dl, du = band(discount, scale)
    require(dl >= 0, "nonnegative discount")
    vl, vu = band(continuation, VALUE_MAX)
    products = (mul64(dl, vl), mul64(dl, vu), mul64(du, vl), mul64(du, vu))
    return floor_div64(min(products), scale), ceil_div64(max(products), scale)


def action_band(boxes, flows, discounts, continuations, scale):
    probability_box(boxes, scale)
    for values in (flows, discounts, continuations):
        require(type(values) is tuple and len(values) == len(boxes), "complete aligned outcome fields")
    branches = []
    for flow, discount, continuation in zip(flows, discounts, continuations):
        rl, ru = band(flow, VALUE_MAX)
        vl, vu = discounted_band(discount, continuation, scale)
        branches.append((add64(rl, vl), add64(ru, vu)))
    low = lp_extreme(boxes, tuple(x[0] for x in branches), scale, "minimum")
    high = lp_extreme(boxes, tuple(x[1] for x in branches), scale, "maximum")
    return (low[0], high[0]), low[2], high[2]


def safe_choice(bounds, baseline):
    require(type(bounds) is tuple and 1 <= len(bounds) <= ACTIONS_MAX, "bounded complete action table")
    require(type(baseline) is int and 0 <= baseline < len(bounds), "original baseline index")
    for interval in bounds:
        band(interval, 2 * VALUE_MAX)
    chosen, margin = baseline, 0
    for index in range(len(bounds)):
        if index != baseline:
            proposed = sub64(bounds[index][0], bounds[baseline][1])
            if proposed > margin:
                chosen, margin = index, proposed
    return chosen, margin


def joint_coefficient(flow_lower, discount, baseline_lower, child_gain_lower, scale):
    scale_word(scale)
    require(-VALUE_MAX <= word(flow_lower) <= VALUE_MAX, "flow profile")
    require(-VALUE_MAX <= word(baseline_lower) <= VALUE_MAX, "baseline profile")
    require(0 <= word(child_gain_lower) <= 2 * VALUE_MAX, "nonnegative gain profile")
    dl, du = band(discount, scale)
    require(dl >= 0, "nonnegative discount")
    future = add64(baseline_lower, child_gain_lower)
    value = floor_div64(min(mul64(dl, future), mul64(du, future)), scale)
    result = add64(flow_lower, value)
    require(-COEFFICIENT_MAX <= result <= COEFFICIENT_MAX, "joint coefficient cap")
    return result


def history_magnitude_cap(horizon, terminal_abs, flow_abs):
    require(type(horizon) is int and 0 <= horizon <= HORIZON_MAX, "finite horizon profile")
    require(0 <= word(terminal_abs) <= VALUE_MAX and 0 <= word(flow_abs) <= VALUE_MAX,
            "scaled magnitude bounds")
    result = add64(terminal_abs, mul64(horizon, flow_abs))
    require(result <= VALUE_MAX, "T+H*F fits the value profile")
    return result
