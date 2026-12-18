"""Exact rational-odds corner oracle; importing this module runs no cases."""
from fractions import Fraction
from itertools import combinations, permutations

U64_MAX, U16_MAX = (1 << 64) - 1, 65535
NUMERATORS, BASE = (20085, 20086), 1000
LAYOUT = "ndu.rational-odds.u64.n22-d17-mask5.v1"


def host_words(q, mask):
    if type(q) not in (tuple, list) or len(q) != 5:
        raise ValueError("exactly five q words required")
    words = tuple(q) + (mask,)
    if len(words) != 6:
        raise ValueError("captured input must contain six words")
    if any(type(x) is not int for x in words):
        raise TypeError("only Python integers; no bool/float/cast")
    if any(not 0 <= x <= U64_MAX for x in words):
        raise ValueError("host word outside u64")
    return words[:5], words[5]


def exact_corner_oracle(q, mask, a):
    q, mask = host_words(q, mask)
    if type(a) is not int or a not in NUMERATORS:
        raise ValueError("frozen rational variant required")
    if not 1 <= mask <= 31 or any(x > U16_MAX for x in q):
        return {"valid": False, "packed": 0, "vertices": 0}
    legal = tuple(i for i in range(5) if mask & (1 << i))
    best_key, best, vertices = None, None, 0
    for count in range(len(legal) + 1):
        for selected in combinations(legal, count):
            weights = tuple(a if i in selected else BASE for i in legal)
            n = sum(w * q[i] for w, i in zip(weights, legal))
            d = sum(weights)
            value = Fraction(n, d)
            key = (value, count, tuple(sorted((q[i], i) for i in selected)))
            vertices += 1
            if best_key is None or key < best_key:
                high = sum(1 << i for i in selected)
                best_key = key
                best = {"valid": True, "numerator": n, "denominator": d,
                        "high_mask": high, "high_count": count,
                        "value_numerator": value.numerator,
                        "value_denominator": value.denominator,
                        "packed": (n << 22) + (d << 5) + high}
    if best is None or vertices != 1 << len(legal):
        raise RuntimeError("incomplete independent corner enumeration")
    best["vertices"] = vertices
    return best


def verify_result(q, mask, a, actual):
    q, mask = host_words(q, mask)
    if type(actual) is not int or not 0 <= actual <= U64_MAX:
        raise TypeError("complete u64 result required before decoding")
    expected = exact_corner_oracle(q, mask, a)
    if actual != expected["packed"]:
        raise ValueError("whole word disagrees with exact corner oracle")
    if not expected["valid"]:
        return expected
    high, d, n = actual & 31, (actual >> 5) & 131071, actual >> 22
    legal = tuple(i for i in range(5) if mask & (1 << i))
    weights = tuple(a if high & (1 << i) else BASE for i in legal)
    if high & ~mask or d != sum(weights) or n != sum(w*q[i] for w, i in zip(weights, legal)):
        raise ValueError("decoded fields do not describe the declared distribution")
    p = tuple(Fraction(w, d) for w in weights)
    if sum(p) != 1 or any(BASE*x > a*y for x in p for y in p):
        raise ValueError("mass or rational odds constraint")
    optimum = Fraction(expected["value_numerator"], expected["value_denominator"])
    if sum(x*q[i] for x, i in zip(p, legal)) != optimum:
        raise ValueError("exact decoded objective")
    if not 32000 <= actual < 1 << 55:
        raise ValueError("packed legal range")
    return expected


def wire_record(q, mask, a, actual):
    """Use decimal strings for every u64, including invalid ABI inputs."""
    q, mask = host_words(q, mask)
    if type(a) is not int or a not in NUMERATORS:
        raise ValueError("frozen rational variant required")
    if type(actual) is not int or not 0 <= actual <= U64_MAX:
        raise TypeError("lossless integer result required")
    return {"layout": LAYOUT, "odds_numerator": str(a), "odds_denominator": str(BASE),
            "q": [str(x) for x in q],
            "legal_mask": str(mask), "packed": str(actual)}


def parse_wire_word(text):
    if (type(text) is not str or not 1 <= len(text) <= 20 or not text.isascii()
            or not text.isdigit() or (len(text) > 1 and text[0] == "0")):
        raise ValueError("canonical ASCII u64 decimal string required")
    value = int(text)
    if value > U64_MAX:
        raise ValueError("wire word outside u64")
    return value


def frozen_cases(a):
    """New 415-case cohort per variant; the old R20/R21 cohort is untouched."""
    if type(a) is not int or a not in NUMERATORS:
        raise ValueError("unknown rational variant")
    cases = []
    def add(label, q, mask, valid=True, **extra):
        cases.append(dict(id=label, q=tuple(q), legal_mask=mask, valid=valid, **extra))
    patterns = ((0,0,0,0,0), (65535,65535,65535,65535,65535),
                (0,1,2,3,65535), (65535,3,2,1,0), (7,7,0,65535,7),
                (65535,0,65535,0,65535), (0,1000,1000,1000,a+1000),
                (65534,65534,65535,65535,65535))
    for mask in range(1, 32):
        for j, q in enumerate(patterns):
            extra = {}
            if mask == 31 and j in (6, 7):
                extra = {"required_high_count": 1 if j == 6 else 2}
                if j == 7:
                    extra.update(required_above_2pow53=True, required_odd_word=True)
            add("mask_%02d_pattern_%d" % (mask, j), q, mask, **extra)
    for j, q in enumerate(permutations((0,1,23,1024,65535))):
        add("permutation_%03d" % j, q, 31)
    for positions in ((0,1,2), (0,2,4)):
        mask = sum(1 << i for i in positions)
        for j, values in enumerate(permutations((0,BASE,a+BASE))):
            q = [65535] * 5
            for i, value in zip(positions, values):
                q[i] = value
            add("tie_%02d_%d" % (mask, j), q, mask, required_high_count=1)
    for j, mask in enumerate((0,32,33,1 << 63,U64_MAX)):
        add("invalid_mask_%d" % j, (0,0,0,0,0), mask, False)
    for i in range(5):
        for j, value in enumerate((65536,1 << 63,U64_MAX)):
            q = [1,2,3,4,5]
            q[i] = value
            for mask in (31,31 ^ (1 << i)):
                add("invalid_q_%d_%d_%d" % (i,j,mask), q, mask, False)
    if (len(cases) != 415 or sum(c["valid"] for c in cases) != 380
            or len({c["id"] for c in cases}) != 415):
        raise RuntimeError("fixed new cohort identity/count changed")
    return cases
