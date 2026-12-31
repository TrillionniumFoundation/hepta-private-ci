"""Independent normative MNI1/MNE1 reader, imported only after candidate sealing."""
from math import gcd
from .q_contract import COORDINATES, MATHEMATICAL_WIRE_LIMIT
from .q_io import require


class Cursor:
    def __init__(self, raw, audit):
        require(type(raw) is bytes and len(raw) <= MATHEMATICAL_WIRE_LIMIT, "WIRE_READ_CAP")
        self.raw, self.at, self.audit = raw, 0, audit

    def take(self, size):
        self.audit.tick("wire_field")
        require(type(size) is int and 0 <= size <= len(self.raw) - self.at, "WIRE_TRUNCATED")
        result = self.raw[self.at:self.at + size]
        self.at += size
        return result

    def uint(self, size):
        self.audit.tick("unsigned_decode")
        return int.from_bytes(self.take(size), "big")

    def end(self):
        self.audit.check(self.at == len(self.raw), "WIRE_TRAILING_BYTES")


def input_words(raw, audit):
    audit.check(82 <= len(raw) <= 118, "MNI_LENGTH")
    r = Cursor(raw, audit)
    audit.check(r.take(4) == b"MNI1" and r.uint(1) == 1, "MNI_MAGIC_VERSION")
    count = r.uint(1)
    audit.check(1 <= count <= 4 and len(raw) == 70 + 12 * count, "MNI_ATOM_COUNT_LENGTH")
    words = tuple(r.uint(8) for _ in range(8))
    atoms = tuple((r.uint(4), r.uint(8)) for _ in range(count))
    r.end()
    return {"words": words, "atoms": atoms}


def rational(r, audit):
    tag = r.uint(1)
    if tag == 0:
        return None
    audit.check(tag == 1, "MNE_FRACTION_TAG")
    sign, nb = r.uint(1), r.uint(4)
    audit.check(sign in (0, 1) and nb <= 65536, "MNE_SIGN_NUMERATOR_SIZE")
    numerator = r.take(nb)
    db = r.uint(4)
    audit.check(1 <= db <= 65536, "MNE_DENOMINATOR_SIZE")
    denominator = r.take(db)
    audit.check((nb == 0 or numerator[0] != 0) and denominator[0] != 0,
                "MNE_NONMINIMAL_INTEGER")
    audit.tick("unsigned_decode")
    n = int.from_bytes(numerator, "big")
    audit.tick("unsigned_decode")
    d = int.from_bytes(denominator, "big")
    audit.check(n.bit_length() <= 524288 and d.bit_length() <= 524288
                and d > 0 and not (n == 0 and sign), "MNE_INTEGER_DOMAIN")
    audit.tick("canonical_gcd")
    audit.check(gcd(n, d) == 1, "MNE_FRACTION_NOT_COPRIME")
    return audit.q(-n if sign else n, d)


def output(raw, audit):
    r = Cursor(raw, audit)
    audit.check(r.take(4) == b"MNE1", "MNE_MAGIC")
    size = r.uint(2)
    audit.check(82 <= size <= 118, "MNE_SOURCE_LENGTH")
    source = r.take(size)
    parsed_input = input_words(source, audit)
    audit.check(r.uint(1) == 20, "MNE_COORDINATE_COUNT")
    coordinates = [rational(r, audit) for _ in range(20)]
    word = r.uint(8)
    r.end()
    for index, value in enumerate(coordinates):
        audit.check(value is not None or index in (2, 3, 6, 7), "MNE_UNEXPECTED_NULL")
    audit.check((coordinates[2] is None) == (coordinates[3] is None)
                and (coordinates[6] is None) == (coordinates[7] is None), "MNE_NULL_PAIR")
    return source, parsed_input, dict(zip(COORDINATES, coordinates)), word


def f64(word, audit):
    audit.tick("f64_word_decode")
    audit.check(type(word) is int and 0 <= word < 1 << 64, "F64_WORD_DOMAIN")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    audit.check(exponent != 2047, "F64_FINITE")
    significand = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    numerator = -significand if word >> 63 else significand
    return audit.q(numerator << power) if power >= 0 else audit.q(numerator, 1 << -power)


def source_matches(parsed, saved, audit):
    problem = saved["problem"]
    audit.check(problem["type"] == "WordProblem" and problem["profile"]["type"] == "ProfileWords"
                and problem["atoms"]["type"] == "tuple", "MNI_TYPED_INPUT")
    def integer(item):
        audit.tick("fixed_input_integer")
        audit.check(set(item) == {"type", "hex"} and item["type"] == "int"
                    and type(item["hex"]) is str and len(item["hex"]) <= 17, "INPUT_INTEGER_FORMAT")
        value = int(item["hex"], 16)
        audit.check(format(value, "x") == item["hex"], "INPUT_INTEGER_CANONICAL")
        return value
    fields = problem["profile"]["fields"]
    words = tuple(integer(fields[k]) for k in
                  ("delta", "rho", "lam", "beta", "bound", "reward_bound"))
    words += (integer(problem["reward"]), integer(problem["candidate"]))
    atoms = tuple((integer(a["count"]), integer(a["value"])) for a in problem["atoms"]["items"])
    audit.check(words == parsed["words"] and atoms == parsed["atoms"], "MNI_ORIGINAL_BITWORDS")
