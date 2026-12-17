"""Independent exact corner oracle for the local HIA bounded-odds selectors.

The reference enumerates every vertex of [1,R]^K. It does not sort a prefix
and does not interpret the HIA/Core implementation. No floating arithmetic,
randomness, actor, training, sampling or external dependency is used.
"""
from fractions import Fraction
from itertools import combinations, permutations

U64_MAX = (1 << 64) - 1
U16_MAX = (1 << 16) - 1
ODDS = (20, 21)


def host_words(q, legal_mask):
    """Reject before any FFI cast; inactive q words obey the same ABI."""
    if type(q) not in (tuple, list) or len(q) != 5:
        raise ValueError("exactly five q words required")
    words = tuple(q) + (legal_mask,)
    if len(words) != 6:
        raise ValueError("captured input must contain exactly six words")
    if any(type(word) is not int for word in words):
        raise TypeError("six Python integers required; bool is not a word")
    if any(word < 0 or word > U64_MAX for word in words):
        raise ValueError("host word outside unsigned 64-bit domain")
    return words[:5], words[5]


def exact_corner_oracle(q, legal_mask, odds):
    """Return the exact canonical optimum, or native invalid-word sentinel."""
    q, legal_mask = host_words(q, legal_mask)
    if type(odds) is not int or odds not in ODDS:
        raise ValueError("only the frozen R20 and R21 variants are admitted")
    if any(word > U16_MAX for word in q) or not 1 <= legal_mask <= 31:
        return {"valid": False, "packed": 0, "vertices": 0}
    legal = tuple(i for i in range(5) if legal_mask & (1 << i))
    total = sum(q[i] for i in legal)
    best_key = None
    best = None
    vertices = 0
    for count in range(len(legal) + 1):
        for selected in combinations(legal, count):
            numerator = total + (odds - 1) * sum(q[i] for i in selected)
            denominator = len(legal) + (odds - 1) * count
            value = Fraction(numerator, denominator)
            # Objective first; remaining keys only choose the canonical tie.
            tie_ids = tuple(sorted((q[i], i) for i in selected))
            key = (value, count, tie_ids)
            vertices += 1
            if best_key is None or key < best_key:
                high_mask = sum(1 << i for i in selected)
                best_key = key
                best = {"valid": True, "numerator": numerator,
                        "denominator": denominator, "high_mask": high_mask,
                        "high_count": count, "legal_count": len(legal),
                        "value_numerator": value.numerator,
                        "value_denominator": value.denominator}
    if best is None or vertices != 1 << len(legal):
        raise RuntimeError("incomplete exact corner enumeration")
    best["packed"] = (best["numerator"] * 4096
                      + best["denominator"] * 32 + best["high_mask"])
    best["vertices"] = vertices
    return best


def verify_result(q, legal_mask, odds, actual):
    """Check whole packed word and separately reconstruct its semantics."""
    q, legal_mask = host_words(q, legal_mask)
    if type(actual) is not int or not 0 <= actual <= U64_MAX:
        raise TypeError("actual result must be a complete unsigned 64-bit word")
    expected = exact_corner_oracle(q, legal_mask, odds)
    if actual != expected["packed"]:
        raise ValueError("packed result disagrees with independent corner oracle")
    if not expected["valid"]:
        return expected
    high = actual & 31
    denominator = (actual >> 5) & 127
    numerator = actual >> 12
    selected = tuple(i for i in range(5) if high & (1 << i))
    legal = tuple(i for i in range(5) if legal_mask & (1 << i))
    if high & ~legal_mask:
        raise ValueError("high-weight action is not legal")
    if denominator != len(legal) + (odds - 1) * len(selected):
        raise ValueError("packed denominator does not describe the distribution")
    if numerator != sum(q[i] for i in legal) + (odds - 1) * sum(q[i] for i in selected):
        raise ValueError("packed numerator does not describe the objective")
    probabilities = tuple(Fraction(odds if i in selected else 1, denominator)
                          if i in legal else Fraction(0) for i in range(5))
    if sum(probabilities) != 1:
        raise ValueError("probability mass is not one")
    if any(probabilities[i] > odds * probabilities[j] for i in legal for j in legal):
        raise ValueError("odds constraint violated")
    objective = sum(probabilities[i] * q[i] for i in legal)
    optimum = Fraction(expected["value_numerator"], expected["value_denominator"])
    if objective != optimum or not 0 < actual < 1 << 35:
        raise ValueError("exact objective or packed range mismatch")
    return expected


def frozen_cases(odds):
    """415 ABI cases per variant: 380 valid and 35 invalid u64-domain calls."""
    if type(odds) is not int or odds not in ODDS:
        raise ValueError("unknown frozen variant")
    cases = []
    patterns = (
        (0, 0, 0, 0, 0),
        (65535, 65535, 65535, 65535, 65535),
        (0, 1, 2, 3, 65535),
        (65535, 3, 2, 1, 0),
        (7, 7, 0, 65535, 7),
        (65535, 0, 65535, 0, 65535),
        (1, 100, 10000, 2, 20000),
        (65534, 65535, 65533, 65535, 0),
    )
    for legal_mask in range(1, 32):
        for index, q in enumerate(patterns):
            cases.append({"id": "mask_%02d_pattern_%d" % (legal_mask, index),
                          "q": q, "legal_mask": legal_mask, "valid": True})
    for index, q in enumerate(permutations((0, 1, 23, 1024, 65535))):
        cases.append({"id": "distinct_permutation_%03d" % index,
                      "q": q, "legal_mask": 31, "valid": True})
    # Three legal values (0,1,R+1) give value 1 for both k=1 and k=2.
    # This exercises exact nonuniform ties; the required answer has k=1.
    for positions in ((0, 1, 2), (0, 2, 4)):
        legal_mask = sum(1 << i for i in positions)
        for index, values in enumerate(permutations((0, 1, odds + 1))):
            q = [65535] * 5
            for i, value in zip(positions, values):
                q[i] = value
            cases.append({"id": "ratio_tie_%02d_%d" % (legal_mask, index),
                          "q": tuple(q), "legal_mask": legal_mask, "valid": True,
                          "required_high_count": 1})
    for index, legal_mask in enumerate((0, 32, 33, 1 << 63, U64_MAX)):
        cases.append({"id": "invalid_mask_%d" % index,
                      "q": (0, 0, 0, 0, 0), "legal_mask": legal_mask, "valid": False})
    for position in range(5):
        for index, bad in enumerate((65536, 1 << 63, U64_MAX)):
            q = [1, 2, 3, 4, 5]
            q[position] = bad
            for legal_mask in (31, 31 ^ (1 << position)):
                cases.append({"id": "invalid_q_%d_%d_mask_%02d" % (position, index, legal_mask),
                              "q": tuple(q), "legal_mask": legal_mask, "valid": False})
    if len(cases) != 415 or sum(c["valid"] for c in cases) != 380:
        raise RuntimeError("frozen cohort count changed")
    if len({case["id"] for case in cases}) != len(cases):
        raise RuntimeError("frozen cohort identities collide")
    return cases


def check_host_rejections():
    """Malformed host values are refused before they reach ctypes or a VM."""
    base = (0, 1, 2, 3, 4)
    bad = []
    for label, value in (("negative", -1), ("too_large", 1 << 64),
                         ("boolean", True), ("float", 1.0), ("text", "1"),
                         ("none", None)):
        bad.append((label + "_q", (value, 1, 2, 3, 4), 31))
        bad.append((label + "_mask", base, value))
    bad.extend((("short_q", (0, 1, 2, 3), 31),
                ("long_q", (0, 1, 2, 3, 4, 5), 31),
                ("iterator_q", iter(base), 31)))
    rejected = []
    for label, q, legal_mask in bad:
        try:
            host_words(q, legal_mask)
        except (TypeError, ValueError):
            rejected.append(label)
        else:
            raise RuntimeError("malformed host value accepted: " + label)
    if len(rejected) != 15:
        raise RuntimeError("host rejection cohort changed")
    return rejected
