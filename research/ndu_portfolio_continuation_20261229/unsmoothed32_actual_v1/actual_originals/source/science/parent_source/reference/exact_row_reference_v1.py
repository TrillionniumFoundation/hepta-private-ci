"""Eight fixed-row references: host binary64 ratio, Fraction, standard sorting.

This module must be imported only after all28 candidate records are sealed.
It imports neither the bridge nor the optimizer. Its comparisons are exact;
its counter groups are independent and are not candidate operation counts.
"""
import struct
from fractions import Fraction as F


def rebuild(words, *, work, checkpoint):
    if type(work) is not dict or work:
        raise TypeError("fresh reference work required")
    work.update(entered=1, decodes=0, normalization_terms=0, divisions=0,
                sorted_rows=0, increments=0, completed=False)
    if not callable(checkpoint) or type(words) is not tuple or not 2 <= len(words) <= 256:
        raise ValueError("fixed positive complete row required")
    try:
        source = []
        for word in words:
            checkpoint()
            if (type(word) is not str or len(word) != 16
                    or any(c not in "0123456789abcdef" for c in word)):
                raise ValueError("REFERENCE_WORD")
            raw = int(word, 16)
            if raw >> 63 or raw > 0x3FF0000000000000:
                raise ValueError("REFERENCE_DOMAIN")
            value = struct.unpack(">d", bytes.fromhex(word))[0]
            work["decodes"] += 1
            source.append(F(*value.as_integer_ratio()))
        total = sum(source, F(0))
        if total <= 0:
            raise ValueError("REFERENCE_ZERO_MASS")
        exact = []
        for value in source:
            checkpoint()
            work["normalization_terms"] += 1
            exact.append(value / total)
        if any(v < F(1, 7168) for v in exact):
            raise ValueError("REFERENCE_GATE")
        base, fractional = [], []
        for value in exact:
            checkpoint()
            scaled = (1 << 24) * value
            work["divisions"] += 1
            integer = scaled.numerator // scaled.denominator
            base.append(integer)
            fractional.append(scaled - integer)
        count = (1 << 24) - sum(base)
        if not 0 <= count < len(words):
            raise ArithmeticError("REFERENCE_REMAINDER_COUNT")
        checkpoint()
        order = sorted(range(len(words)), key=lambda i: (-fractional[i], i))
        work["sorted_rows"] += 1
        for i in order[:count]:
            base[i] += 1
            work["increments"] += 1
        checkpoint()
        result = dict(source_words=words, exact_source_sum=total, counts=tuple(base),
            probabilities=tuple(F(c, 1 << 24) for c in base),
            exact_normalized=tuple(exact), increment_order=tuple(order[:count]))
        work["completed"] = True
        return result
    except BaseException:
        raise
