"""Independent whole-buffer oracle; no HIA or existing renderer imports.

SOURCE_ONLY until Runtime preparation. Rounding uses monotone search among
finite unit F32 words, not candidate limb products or guard/sticky bits.
"""
Q = 1 << 127
UNIT = 1 << 149
ONE_WORD = 0x3F800000
SIGN = 1 << 31
MAX_ERROR = 1 << 251
INPUT_MAGIC = 314159265
OUTPUT_MAGIC = 314159266
LIMITS = {
    "oracle_attempts": 12, "oracle_returns": 12,
    "domain_attempts": 48800, "domain_checks": 48800,
    "round_attempts": 19520, "rounded_words": 19520,
    "search_attempts": 585600, "search_comparisons": 585600,
    "normal_returns": 8, "rejected_returns": 4,
}


def new_work():
    return {key: 0 for key in LIMITS}


def _take(work, key):
    if type(work) is not dict or set(work) != set(LIMITS):
        raise ValueError("oracle requires the original complete counter map")
    value = work[key]
    if type(value) is not int or not 0 <= value < LIMITS[key]:
        raise ValueError("oracle finite counter exhausted: " + key)
    work[key] = value + 1


def _u64(raw, offset):
    return int.from_bytes(raw[offset:offset + 8], "little")


def _u32(raw, offset):
    return int.from_bytes(raw[offset:offset + 4], "little")


def _units(magnitude):
    exponent, fraction = magnitude >> 23, magnitude & 0x7FFFFF
    return fraction if exponent == 0 else (0x800000 + fraction) << (exponent - 1)


def _signed_units(word):
    units = _units(word & 0x7FFFFFFF)
    return -units if word & SIGN else units


def _nearest(numerator, *, checkpoint, work):
    magnitude = abs(numerator)
    if magnitude > Q * UNIT:
        raise ArithmeticError("independent numerator left the unit domain")
    lower, upper = 0, ONE_WORD
    while lower < upper:
        _take(work, "search_attempts")
        checkpoint()
        middle = (lower + upper + 1) // 2
        below = _units(middle) * Q <= magnitude
        _take(work, "search_comparisons")
        if below:
            lower = middle
        else:
            upper = middle - 1
    below_value = _units(lower) * Q
    above = lower if lower == ONE_WORD else lower + 1
    above_value = _units(above) * Q
    low_distance = magnitude - below_value
    high_distance = above_value - magnitude
    if lower == ONE_WORD or low_distance < high_distance:
        chosen = lower
    elif high_distance < low_distance:
        chosen = above
    else:
        chosen = lower if lower % 2 == 0 else above
    rounded_magnitude = _units(chosen) * Q
    error = abs(rounded_magnitude - magnitude)
    if error > MAX_ERROR:
        raise ArithmeticError("independent nearest-word error exceeds its bound")
    word = chosen | (SIGN if numerator < 0 and chosen != 0 else 0)
    return word, rounded_magnitude, error, magnitude


def _write_u64(output, offset, value):
    if type(value) is not int or not 0 <= value < 1 << 64:
        raise ArithmeticError("oracle u64 serialization range")
    output[offset:offset + 8] = value.to_bytes(8, "little")


def _write_limbs(output, offset, value, count):
    if value < 0 or value >= 1 << (32 * count):
        raise ArithmeticError("oracle limb serialization range")
    for index in range(count):
        _write_u64(output, offset + 8 * index, (value >> (32 * index)) & 0xFFFFFFFF)


def expected_output(input_bytes, initial_output, *, checkpoint, work, progress):
    """Return Core status/full output, retaining a live prefix on exceptions.

    One caller-owned counter map and absolute-deadline callback cover all cases.
    Domain refusals are normal Core returns with untouched old output.
    """
    if (type(input_bytes) is not bytes or len(input_bytes) > 32836
            or type(initial_output) is not bytes or len(initial_output) > 16900
            or type(progress) is not dict or progress or not callable(checkpoint)):
        raise ValueError("oracle requires bounded exact bytes and fresh progress")
    progress.update(stage="entry", input=input_bytes, initial_output=initial_output,
                    output_prefix=None, current_word=None, numerator=None,
                    maximum_integer_bits=0, returned=False)
    try:
        _take(work, "oracle_attempts")
        checkpoint()

        def refuse(code):
            progress.update(stage="rejected", core_status=code, expected=initial_output)
            checkpoint()
            _take(work, "rejected_returns")
            _take(work, "oracle_returns")
            progress["returned"] = True
            return code, initial_output

        if len(input_bytes) < 64:
            return refuse(10)
        magic, version = _u64(input_bytes, 0), _u64(input_bytes, 8)
        kind, count = _u64(input_bytes, 16), _u64(input_bytes, 24)
        if magic != INPUT_MAGIC or version != 1 or (kind, count) not in ((0, 784), (1, 4096)):
            return refuse(10)
        if len(input_bytes) != 68 + 8 * count or len(initial_output) != 516 + 4 * count:
            return refuse(10)
        limbs = tuple(_u64(input_bytes, 32 + 8 * index) for index in range(4))
        if any(limb >= 1 << 32 for limb in limbs):
            return refuse(10)
        weight = sum(limb << (32 * index) for index, limb in enumerate(limbs))
        if weight > Q or input_bytes[-4:] != b"\0\0\0\0":
            return refuse(10)
        progress.update(stage="domain", kind=kind, count=count, weight=weight)
        for index in range(2 * count):
            _take(work, "domain_attempts")
            checkpoint()
            word = _u32(input_bytes, 64 + 4 * index)
            magnitude = word & 0x7FFFFFFF
            valid = magnitude <= ONE_WORD and (kind == 1 or (word & SIGN) == 0 or magnitude == 0)
            _take(work, "domain_checks")
            progress["domain_words_checked"] = index + 1
            if not valid:
                return refuse(11)
        output = bytearray(len(initial_output))
        progress.update(stage="rounding", output_prefix=output)
        for offset, value in ((0, OUTPUT_MAGIC), (8, 1), (32, count), (40, kind)):
            _write_u64(output, offset, value)
        _write_limbs(output, 144, Q - weight, 4)
        maximum_error = 0
        for index in range(count):
            _take(work, "round_attempts")
            progress["current_word"] = index
            checkpoint()
            left = _signed_units(_u32(input_bytes, 64 + 4 * index))
            right = _signed_units(_u32(input_bytes, 64 + 4 * count + 4 * index))
            numerator = weight * left + (Q - weight) * right
            progress["numerator"] = numerator
            progress["maximum_integer_bits"] = max(progress["maximum_integer_bits"], abs(numerator).bit_length())
            word, rounded, error, magnitude = _nearest(numerator, checkpoint=checkpoint, work=work)
            _write_limbs(output, 176, rounded, 10)
            _write_limbs(output, 256, error, 10)
            _write_limbs(output, 336, magnitude, 10)
            maximum_error = max(maximum_error, error)
            _write_limbs(output, 64, maximum_error, 10)
            output[512 + 4 * index:516 + 4 * index] = word.to_bytes(4, "little")
            _write_u64(output, 24, index + 1)
            _take(work, "rounded_words")
        _write_u64(output, 16, 1)
        result = bytes(output)
        progress.update(stage="final_check", expected=result, core_status=0,
                        maximum_error=maximum_error)
        checkpoint()
        _take(work, "normal_returns")
        _take(work, "oracle_returns")
        progress.update(stage="returned", returned=True)
        return 0, result
    except BaseException as primary:
        progress["primary_exception"] = primary
        raise
