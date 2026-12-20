"""Independent integer references for the P count guard; no HIA imports."""
U32_MAX = 4294967295


def _domain(values):
    if len(values) != 5:
        raise ValueError("five u32 arguments required")
    if any(type(x) is not int or not 0 <= x <= U32_MAX for x in values):
        raise ValueError("u32 domain required")


def count_guard_reference(a, b, c, d, e):
    """Mathematical P predicate: unbounded sum and all twenty ordered pairs."""
    values = (a, b, c, d, e)
    _domain(values)
    if any(x < 1 or x > 10 for x in values):
        return 0
    if sum(values) != 16:
        return 0
    for i in range(5):
        for j in range(5):
            if i != j and values[i] + values[i] + values[j] > 22:
                return 0
    return 1


def count_guard_word_model(a, b, c, d, e):
    """Independent fixed-width arithmetic model; does not parse/execute HIA."""
    values = (a, b, c, d, e)
    _domain(values)
    valid = all(0 < x < 11 for x in values)
    total = 0
    for x in values:
        total = (total + x) & U32_MAX
    hi, second = (b, a) if a < b else (a, b)
    for x in (c, d, e):
        above = hi < x
        new_hi = x if above else hi
        middle = x if second < x else second
        new_second = hi if above else middle
        hi, second = new_hi, new_second
    twice = (hi + hi) & U32_MAX
    worst = (twice + second) & U32_MAX
    return int(valid and total == 16 and worst < 23)
