"""Bounded signed64-limb reference for the observed dyadic Gram domain.

This is Python algorithm qualification, not HIA code or native qualification.
Inside the arithmetic kernel every machine temporary is proven below signed64.
"""
BASE = 1 << 31
LIMBS = 6
MAX_ROWS = 32
MAX_AUGMENTED_COLUMNS = 33


def need(condition, message):
    if not condition:
        raise ValueError(message)


class Counter:
    def __init__(self):
        self.counts = {}
        self.largest_temporary = 0

    def add(self, name, count=1):
        self.counts[name] = self.counts.get(name, 0) + count

    def temporary(self, value):
        need(type(value) is int and -(1 << 63) <= value < (1 << 63),
             "signed64 temporary overflow")
        self.largest_temporary = max(self.largest_temporary, abs(value))


def digits2(value):
    need(type(value) is int and 0 <= value < (1 << 62), "two-limb input")
    return (value % BASE, value // BASE)


def validate_digits(values):
    need(type(values) is tuple and all(type(v) is int and 0 <= v < BASE for v in values),
         "canonical limbs required")


def multiply(left, right, counter):
    validate_digits(left); validate_digits(right)
    need((len(left), len(right)) in ((2, 2), (4, 2)), "frozen multiplication width")
    output = [0] * (len(left) + len(right))
    for i, a in enumerate(left):
        carry = 0
        for j, b in enumerate(right):
            temporary = a * b + output[i + j] + carry
            counter.temporary(temporary)
            need(0 <= temporary <= (1 << 62) - 1, "schoolbook step range")
            output[i + j], carry = temporary % BASE, temporary // BASE
            counter.add("limb_multiply_steps_completed")
        # Earlier rows end at i+len(right)-1. This next slot is still zero.
        need(output[i + len(right)] == 0 and 0 <= carry < BASE, "row-end carry invariant")
        output[i + len(right)] = carry
        counter.add("row_end_carries_stored")
    return tuple(output)


def compare(left, right, counter):
    for a, b in zip(reversed(left), reversed(right)):
        counter.add("magnitude_word_comparisons")
        if a != b:
            return 1 if a > b else -1
    return 0


def add_magnitude(left, right, counter):
    carry, output = 0, []
    for a, b in zip(left, right):
        temporary = a + b + carry
        counter.temporary(temporary)
        need(0 <= temporary < 2 * BASE, "addition step range")
        output.append(temporary % BASE); carry = temporary // BASE
        counter.add("limb_add_steps_completed")
    need(carry == 0, "six-limb accumulator overflow")
    return tuple(output)


def subtract_magnitude(larger, smaller, counter):
    borrow, output = 0, []
    for a, b in zip(larger, smaller):
        temporary = a - b - borrow
        counter.temporary(temporary)
        need(-BASE <= temporary < BASE, "subtraction step range")
        borrow = int(temporary < 0)
        output.append(temporary + (BASE if borrow else 0))
        counter.add("limb_subtract_steps_completed")
    need(borrow == 0, "magnitude ordering violated")
    return tuple(output)


def signed_add(sign, accumulator, term_sign, term, counter):
    if not any(term):
        return sign, accumulator
    if not any(accumulator):
        return term_sign, term
    if sign == term_sign:
        return sign, add_magnitude(accumulator, term, counter)
    ordering = compare(accumulator, term, counter)
    if ordering == 0:
        return 0, (0,) * LIMBS
    if ordering > 0:
        return sign, subtract_magnitude(accumulator, term, counter)
    return term_sign, subtract_magnitude(term, accumulator, counter)


def augmented_gram(weights, signed_rows):
    """Return upper-triangular signed six-limb integers and counted work.

    Exact accepted domain: 1<=m<=32, 1<=k<=33, 0<=N<2^52, |Z|<2^62.
    Every partial sum is <32*2^52*2^62*2^62=2^181, below 2^186.
    External callers must still validate source/context and common exponent.
    """
    need(type(weights) is tuple and type(signed_rows) is tuple
         and 1 <= len(weights) == len(signed_rows) <= MAX_ROWS, "row count")
    need(type(signed_rows[0]) is tuple and 1 <= len(signed_rows[0]) <= MAX_AUGMENTED_COLUMNS,
         "augmented column count")
    width = len(signed_rows[0])
    need(all(type(w) is int and 0 <= w < (1 << 52) for w in weights), "weight range")
    need(all(type(row) is tuple and len(row) == width and
             all(type(x) is int and abs(x) < (1 << 62) for x in row) for row in signed_rows),
         "signed source range")
    counter = Counter()
    accumulators = {(j, k): (0, (0,) * LIMBS) for j in range(width) for k in range(j, width)}
    for weight, row in zip(weights, signed_rows):
        n = digits2(weight)
        magnitudes = tuple(digits2(abs(z)) for z in row)
        signs = tuple(0 if z == 0 else (1 if z > 0 else -1) for z in row)
        weighted = tuple(multiply(n, z, counter) for z in magnitudes)
        for j in range(width):
            for k in range(j, width):
                product = multiply(weighted[j], magnitudes[k], counter)
                sign, accumulator = accumulators[j, k]
                accumulators[j, k] = signed_add(sign, accumulator, signs[j] * signs[k], product, counter)
                counter.add("gram_terms_completed")
    need(counter.counts["gram_terms_completed"] == len(weights) * width * (width + 1) // 2,
         "incomplete Gram")
    return accumulators, {"counts": counter.counts, "largest_signed64_temporary": counter.largest_temporary,
                          "rows": len(weights), "augmented_columns": width,
                          "native_hia_execution": False}
