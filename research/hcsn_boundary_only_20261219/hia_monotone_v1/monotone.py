"""Monotone Q28 Call/Risk integer reference on an explicit unsigned ABI."""

Q = 1 << 28
R = 4 * Q
U64_MAX = (1 << 64) - 1
COEFFICIENTS = {
    "call": (0, 0, 11302546, 31395960, 58359549, 90715856, 127322313,
             167291041, 209928987, 254692937, 301155481, 348979110,
             397896405, 447694807, 498204849, 549291036, 600844740,
             652778644, 705022393, 757519156, 810222954),
    "risk": (268435456, 268435456, 258209343, 242062850, 222866463,
             202505699, 182190667, 162669943, 144378791, 127541998,
             112245186, 98484143, 86198793, 75296402, 65667266,
             57195135, 49763981, 43262229, 37585244, 32636639,
             28328787, 24582932),
}


class DomainError(ValueError):
    pass


def operation(name, left, right, observe=None):
    if name == "add":
        answer = left + right
    elif name == "sub":
        answer = left - right
    elif name == "mul":
        answer = left * right
    elif name == "div":
        if right == 0:
            raise ZeroDivisionError("unsigned division by zero")
        answer = left // right
    else:
        raise ValueError("unknown reference operation")
    if not (0 <= left <= U64_MAX and 0 <= right <= U64_MAX and 0 <= answer <= U64_MAX):
        raise OverflowError("unsigned 64-bit arithmetic overflow")
    if observe is not None:
        observe(name, left, right, answer)
    return answer


def evaluate(channel, encoded_margin, observe=None):
    """Evaluate actual integer de Casteljau, with a range guard before arithmetic."""
    if type(encoded_margin) is not int or not 0 <= encoded_margin <= U64_MAX:
        raise TypeError("external argument must be an exact unsigned 64-bit integer")
    if encoded_margin > R:
        raise DomainError("encoded margin exceeds the proved [0,4] domain")
    row = list(COEFFICIENTS[channel])
    complement = operation("sub", R, encoded_margin, observe)
    while len(row) > 1:
        next_row = []
        for left, right in zip(row, row[1:]):
            lhs = operation("mul", complement, left, observe)
            rhs = operation("mul", encoded_margin, right, observe)
            total = operation("add", lhs, rhs, observe)
            next_row.append(operation("div", total, R, observe))
        row = next_row
    return min(encoded_margin, row[0]) if channel == "call" else row[0]


def workload_inputs():
    values = {8, 16, 17, 31, 32, 33, 63, 64, 65}
    for numerator in range(17):
        for offset in (-15, -1, 0, 1, 15):
            value = numerator * Q // 4 + offset
            if 0 <= value <= R:
                values.add(value)
    return sorted(values), [R + 1, U64_MAX]
