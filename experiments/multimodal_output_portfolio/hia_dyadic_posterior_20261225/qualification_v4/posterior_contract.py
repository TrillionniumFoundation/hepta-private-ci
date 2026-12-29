"""Exact host specification; this module never loads or calls native code."""
from fractions import Fraction

PROFILE = "hepta.hia.binary-symmetric-posterior16.v1"
INVALID = 1 << 31
HOST_REJECTION_INPUTS = [
    [-1, 0], [256, 0], [0, -1], [0, 256],
    [True, 0], [0, False], [None, 0], [0, None],
    ["16", 0], [0, "0"], [1.0, 0], [0, -0.0], [[1], 0], [{}, 0],
]


def admit_abi(arguments):
    """Do not coerce, mask, round, or cast an original input before admission."""
    if type(arguments) is not list or len(arguments) != 2:
        raise ValueError("expected exactly two original JSON arguments")
    if any(type(x) is not int or not 0 <= x <= 255 for x in arguments):
        raise ValueError("original arguments must be exact integers in u8")
    return arguments[0], arguments[1]


def exact_terms(arguments):
    p, likelihood = admit_abi(arguments)
    if p > 16 or likelihood > 16:
        return None
    numerator = p * likelihood
    complement = (16 - p) * (16 - likelihood)
    return numerator, numerator + complement


def expected_word(arguments):
    terms = exact_terms(arguments)
    if terms is None:
        return INVALID
    numerator, denominator = terms
    return numerator + 512 * denominator


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def decode_word(arguments, actual_word):
    """Check original arguments and returned word, then decode on the host."""
    admit_abi(arguments)
    if type(actual_word) is not int or not 0 <= actual_word < 1 << 32:
        raise ValueError("returned word is not an exact u32 integer")
    terms = exact_terms(arguments)
    if terms is None:
        if actual_word != INVALID:
            raise ValueError("out-of-profile byte inputs did not return rejection")
        return {"status": "domain_rejected", "event_mass": None, "posterior": None}
    if actual_word >> 18:
        raise ValueError("reserved result bits are nonzero for admitted inputs")
    numerator = actual_word & 511
    denominator = (actual_word >> 9) & 511
    if (numerator, denominator) != terms:
        raise ValueError("native numerator/denominator differs from exact Bayes")
    if not 0 <= numerator <= denominator <= 256:
        raise ValueError("invalid returned numerator/denominator range")
    result = {
        "status": "defined" if denominator else "impossible_evidence",
        "joint_numerator": numerator,
        "other_joint_numerator": denominator - numerator,
        "event_numerator": denominator,
        "joint_denominator": 256,
        "event_mass": rational(Fraction(denominator, 256)),
        "posterior": rational(Fraction(numerator, denominator)) if denominator else None,
        "posterior_computed_by": "host fractions.Fraction",
        "floating_arithmetic_in_hia": False,
    }
    if denominator == 0 and arguments not in ([0, 16], [16, 0]):
        raise ValueError("unexpected zero-probability evidence")
    return result


def workload():
    pairs = [[p, likelihood] for p in range(17) for likelihood in range(17)]
    bad, good = (17, 31, 127, 255), (0, 1, 8, 15, 16)
    for a in bad:
        for b in good:
            pairs.extend(([a, b], [b, a]))
    pairs.extend([a, b] for a in bad for b in bad)
    if len(pairs) != 345 or len({tuple(x) for x in pairs}) != 345:
        raise RuntimeError("frozen workload cardinality or uniqueness changed")
    return {
        "schema": "hepta.hia.agent.workload.v1",
        "warmup_iterations": 0,
        "repetitions": 1,
        "cases": [
            {"function": "posterior16", "arguments": pair,
             "expected": {"status": "returned", "values": [expected_word(pair)]}}
            for pair in pairs
        ],
    }
