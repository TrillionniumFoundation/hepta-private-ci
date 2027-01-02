"""Read-only bounded evidence decoding; no candidate or reference oracle calls."""
from fractions import Fraction
import json
from time import monotonic_ns

MAX_CHECKS = 262144


class EvidenceMismatch(AssertionError):
    pass


class EvidenceInconclusive(RuntimeError):
    pass


class Reader:
    def __init__(self, deadline_ns):
        if type(deadline_ns) is not int or deadline_ns.bit_length() > 63:
            raise TypeError("absolute bounded reader deadline")
        self.started_ns = monotonic_ns()
        if deadline_ns - self.started_ns > 60000000000:
            raise ValueError("at most 60 seconds for sealed evidence reading")
        self.deadline_ns, self.checks = deadline_ns, 0
        self.need(True, "reader_entry")

    def need(self, condition, label):
        self.checks += 1
        if self.checks > MAX_CHECKS or monotonic_ns() >= self.deadline_ns:
            raise TimeoutError("bounded sealed-evidence reader")
        if not condition:
            raise EvidenceMismatch(label)

    def enclosure(self, outer, inner, label):
        self.need(outer[1] >= inner[0] and outer[0] <= inner[1], label + ":disjoint")
        if outer[0] > inner[0] or outer[1] < inner[1]:
            raise EvidenceInconclusive(label + ":containment_not_decided")

    def lower_bound(self, lower, inner, label):
        self.need(lower <= inner[1], label + ":violated")
        if lower > inner[0]:
            raise EvidenceInconclusive(label + ":not_decided")

    def upper_bound(self, upper, inner, label):
        self.need(upper >= inner[0], label + ":violated")
        if upper < inner[1]:
            raise EvidenceInconclusive(label + ":not_decided")

    def fraction(self, pair, bits=3072):
        self.need(type(pair) is list and len(pair) == 2, "fraction_shape")
        self.need(all(type(x) is str and 1 <= len(x) <= 950 for x in pair), "fraction_words")
        for word in pair:
            self.need(word.isascii() and (word.isdigit() or
                      (word.startswith("-") and word[1:].isdigit())), "fraction_decimal")
        n, d = int(pair[0]), int(pair[1])
        self.need(d > 0 and max(n.bit_length(), d.bit_length()) <= bits, "fraction_bits")
        value = Fraction(n, d)
        self.need(str(value.numerator) == pair[0] and str(value.denominator) == pair[1],
                  "canonical_fraction")
        return value

    def word(self, word):
        self.need(type(word) is str and len(word) == 16
                  and all(c in "0123456789abcdef" for c in word), "original_word")
        bits = int.from_bytes(bytes.fromhex(word), "little")
        exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
        self.need(exponent != 2047, "finite_binary64")
        sign = -1 if bits >> 63 else 1
        power = -1074 if exponent == 0 else exponent - 1075
        if exponent:
            mantissa += 1 << 52
        return (Fraction(sign * mantissa << power) if power >= 0
                else Fraction(sign * mantissa, 1 << -power))

    def pair(self, value):
        self.need(type(value) is list and len(value) == 2, "two_original_words")
        lo, hi = (self.word(x) for x in value)
        self.need(0 <= lo <= hi <= 2, "original_word_order")
        return lo, hi


def decode(raw, cap, reader):
    reader.need(type(raw) is bytes and 0 < len(raw) <= cap and raw.endswith(b"\n"),
                "sealed_document_capacity")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise EvidenceMismatch("duplicate JSON key")
            result[key] = value
        return result
    def integer(word):
        if len(word) > 160:
            raise EvidenceMismatch("JSON integer word bound")
        return int(word)
    def reject(value):
        raise EvidenceMismatch("noninteger JSON numeric token")
    value = json.loads(raw, object_pairs_hook=pairs, parse_int=integer,
                       parse_float=reject, parse_constant=reject)
    reader.need(type(value) is dict, "document_object")
    return value
