"""Finite binary64 RN-even word arithmetic and one fixed literal49 tree.

Pure Python integers only: no float, Fraction, NumPy, FMA, long double, I/O,
thread, random source, model, budget callback or implicit batch execution.
The consumer owns row/chunk budgets and persists all returned words.
"""
SIGN = 1 << 63
U64_LIMIT = 1 << 64
FRACTION_MASK = (1 << 52) - 1
HIDDEN = 1 << 52
EXPONENT_MASK = 2047
WIDTH = 49
MULTIPLIES_PER_DOT = 49
ADDITIONS_PER_DOT = 49
PRIMITIVES_PER_DOT = 98


class OracleError(ArithmeticError):
    """details/prefix can contain original word values; retain them privately."""
    def __init__(self, code, details=None, prefix=None):
        super().__init__(code)
        self.code = code
        self.details = {} if details is None else details
        self.prefix = {} if prefix is None else prefix


def _checked_word(word):
    if type(word) is not int or not 0 <= word < U64_LIMIT:
        raise OracleError("UINT64_WORD_REQUIRED")
    if ((word >> 52) & EXPONENT_MASK) == EXPONENT_MASK:
        raise OracleError("NONFINITE_INPUT", {"word": word})
    return word


def _decode_finite(word):
    """Private: word has already passed the finite gate or our rounder."""
    negative = word >> 63
    field = (word >> 52) & EXPONENT_MASK
    magnitude = word & FRACTION_MASK
    exponent = -1074
    if field:
        magnitude |= HIDDEN
        exponent = field - 1075
    if magnitude:
        # Exact factor removal, not floating-point normalization.
        trailing = (magnitude & -magnitude).bit_length() - 1
        magnitude >>= trailing
        exponent += trailing
    return (word, negative, magnitude, exponent)


def _decode(word):
    return _decode_finite(_checked_word(word))


def _round_dyadic(magnitude, exponent, negative):
    """Round sign*magnitude*2**exponent once to binary64 RN-even.

    Private finite add/mul domain: magnitude has at most 2099 bits.
    Overflow is reported with the correctly signed IEEE infinity word;
    it never returns infinity, saturates, or continues a dot.
    """
    if magnitude == 0:
        return SIGN if negative else 0
    leading = magnitude.bit_length() - 1 + exponent
    quantum = max(leading - 52, -1074)
    discard = quantum - exponent
    if discard > 0:
        significand = magnitude >> discard
        remainder = magnitude - (significand << discard)
        halfway = 1 << (discard - 1)
        if remainder > halfway or (remainder == halfway and significand & 1):
            significand += 1
    else:
        significand = magnitude << (-discard)
    sign = SIGN if negative else 0
    if significand == 0:
        return sign
    if quantum == -1074 and significand < HIDDEN:
        return sign | significand
    if significand == (1 << 53):
        significand >>= 1
        quantum += 1
    field = quantum + 1075
    if field >= 2047:
        raise OracleError("FINITE_OPERATION_OVERFLOW",
                          {"ieee_result_word": sign | (2047 << 52)})
    if not 1 <= field <= 2046 or not HIDDEN <= significand < (1 << 53):
        raise OracleError("INTERNAL_ROUNDING_RANGE")
    return sign | (field << 52) | (significand - HIDDEN)


def _mul_decoded(left, right):
    negative = left[1] ^ right[1]
    if left[2] == 0 or right[2] == 0:
        return SIGN if negative else 0
    return _round_dyadic(left[2] * right[2], left[3] + right[3], negative)


def _add_decoded(left, right):
    if left[2] == 0 and right[2] == 0:
        # RN-even: only -0 plus -0 produces -0.
        return SIGN if left[1] and right[1] else 0
    if left[2] == 0:
        return right[0]
    if right[2] == 0:
        return left[0]
    exponent = min(left[3], right[3])
    a = left[2] << (left[3] - exponent)
    b = right[2] << (right[3] - exponent)
    total = (-a if left[1] else a) + (-b if right[1] else b)
    if total == 0:
        return 0
    return _round_dyadic(abs(total), exponent, int(total < 0))


def add_words(left, right):
    """Finite uint64 words -> RN-even sum word, or explicit OracleError."""
    return _add_decoded(_decode(left), _decode(right))


def mul_words(left, right):
    """Finite uint64 words -> RN-even product word, or explicit OracleError."""
    return _mul_decoded(_decode(left), _decode(right))


class Prepared49:
    """Immutable cooperative-source cache of a validated word tuple.

    Construct through prepare49. This is not a security boundary against a
    caller using Python object internals to mutate trusted code or objects.
    """
    __slots__ = ("_words", "_decoded")

    def __init__(self, words):
        if type(words) not in (tuple, list) or len(words) != WIDTH:
            raise OracleError("EXACTLY_49_WORDS_REQUIRED")
        copied = tuple(words)
        decoded = []
        for index, word in enumerate(copied):
            try:
                decoded.append(_decode(word))
            except OracleError as exc:
                exc.details = dict(exc.details, coordinate=index)
                raise
        object.__setattr__(self, "_words", copied)
        object.__setattr__(self, "_decoded", tuple(decoded))

    def __setattr__(self, _name, _value):
        raise AttributeError("Prepared49 is immutable")

    @property
    def words(self):
        return self._words


def prepare49(words):
    """Validate and cache 49 finite uint64 words; performs no add/multiply."""
    return Prepared49(words)


def dot49_prepared(left, right, *, audit=None):
    """49 rounded products followed by the fixed NumPy-2.3.5 source tree.

    Successful work is exactly 49 multiplies + 49 adds. Error.prefix contains
    the actual attempted/completed counters and local returned-word prefix.
    Optional empty audit receives the same snapshot, including on success.
    No host floating-point mode is used by this integer oracle.
    """
    if audit is not None and (type(audit) is not dict or audit):
        raise OracleError("EMPTY_AUDIT_DICT_REQUIRED")
    products, product_data, accumulators, balanced = [], [], [], []
    multiply_attempts = multiply_completed = 0
    add_attempts = add_completed = 0
    phase, index, lane = "admission", None, None
    tail_word = result_word = last_primitive_word = None

    def snapshot(status):
        return {
            "schema": "hepta.binary64-literal49-prefix.v1",
            "status": status,
            "phase": phase, "index": index, "lane": lane,
            "multiplications_attempted": multiply_attempts,
            "multiplications_completed": multiply_completed,
            "additions_attempted": add_attempts,
            "additions_completed": add_completed,
            "product_words": list(products),
            "accumulator_words": [item[0] for item in accumulators],
            "balanced_words": [item[0] for item in balanced],
            "tail_word": tail_word, "result_word": result_word,
            "last_primitive_word": last_primitive_word,
            "product_words_retained": len(products),
        }

    def addition(a, b):
        nonlocal add_attempts, add_completed, last_primitive_word
        add_attempts += 1
        word = _add_decoded(a, b)
        last_primitive_word = word
        add_completed += 1
        return _decode_finite(word)

    try:
        if type(left) is not Prepared49 or type(right) is not Prepared49:
            raise OracleError("PREPARED49_REQUIRED")
        phase = "product"
        for index in range(WIDTH):
            multiply_attempts += 1
            word = _mul_decoded(left._decoded[index], right._decoded[index])
            last_primitive_word = word
            multiply_completed += 1
            products.append(word)
            product_data.append(_decode_finite(word))
        accumulators = list(product_data[:8])
        phase = "lane_add"
        for block in (8, 16, 24, 32, 40):
            for lane in range(8):
                index = block + lane
                accumulators[lane] = addition(accumulators[lane], product_data[index])
        phase, lane = "balanced_add", None
        # ((r0+r1)+(r2+r3)) + ((r4+r5)+(r6+r7)), seven distinct RN adds.
        index = 0
        balanced.append(addition(accumulators[0], accumulators[1]))
        index = 1
        balanced.append(addition(accumulators[2], accumulators[3]))
        index = 2
        balanced.append(addition(balanced[0], balanced[1]))
        index = 3
        balanced.append(addition(accumulators[4], accumulators[5]))
        index = 4
        balanced.append(addition(accumulators[6], accumulators[7]))
        index = 5
        balanced.append(addition(balanced[3], balanced[4]))
        index = 6
        balanced.append(addition(balanced[2], balanced[5]))
        phase, index = "tail_add", 48
        tail = addition(balanced[6], product_data[48])
        tail_word = tail[0]
        phase, index = "positive_zero_identity_add", 0
        result = addition(_decode_finite(0), tail)
        result_word = result[0]
        if (multiply_attempts, multiply_completed, add_attempts, add_completed) != (49, 49, 49, 49):
            raise OracleError("INTERNAL_WORK_COUNT")
        phase, index = "returned", None
        if audit is not None:
            audit.update(snapshot("RETURNED"))
        return result_word
    except Exception as exc:
        prefix = snapshot("FAILED_PREFIX")
        if audit is not None:
            audit.update(prefix)
        if isinstance(exc, OracleError):
            exc.prefix = prefix
            raise
        raise OracleError("INTERNAL_FAILURE", {"exception_type": type(exc).__name__},
                          prefix) from exc


def dot49_words(left, right, *, audit=None):
    """Public word interface; preparation is validated before any primitive."""
    if audit is not None and (type(audit) is not dict or audit):
        raise OracleError("EMPTY_AUDIT_DICT_REQUIRED")
    try:
        a = prepare49(left)
        b = prepare49(right)
    except OracleError as exc:
        prefix = {
            "schema": "hepta.binary64-literal49-prefix.v1",
            "status": "FAILED_INPUT_PREFIX", "phase": "prepare",
            "multiplications_attempted": 0, "multiplications_completed": 0,
            "additions_attempted": 0, "additions_completed": 0,
        }
        if audit is not None:
            if type(audit) is not dict or audit:
                raise OracleError("EMPTY_AUDIT_DICT_REQUIRED") from exc
            audit.update(prefix)
        exc.prefix = prefix
        raise
    return dot49_prepared(a, b, audit=audit)
