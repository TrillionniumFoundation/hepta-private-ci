"""Predeclared rational-profile inputs; no model, checkpoint, or runtime metrics."""
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
import random

MAX64 = (1 << 64) - 1
SEED = 0xC0722026123006


def transport_words(args):
    if len(args) != 5 or any(type(x) is not int or not 0 <= x <= MAX64 for x in args):
        raise ValueError("exactly five exact u64 values required; no coercion or wrapping")
    return tuple(args)


def exact_oracle(args):
    n, b, d, m, delta = transport_words(args)
    if not (1 <= n <= 256 and b <= 256 and 1 <= d <= 65535 and
            m <= 256 and 1 <= delta <= 256):
        return 2
    # Equation (2), normalized rational arithmetic, not the u64 cross-product path.
    p = Fraction(1, n)
    beta = Fraction(b, d)
    variance = p * (1 - p) * m * m
    squared_deviation = (beta * (1 - p) * m) ** 2
    return int(squared_deviation <= 1 + variance / delta)


def corpus():
    for args in itertools.product(range(1, 5), range(5), range(1, 5), range(5), range(1, 4)):
        yield "small_cartesian", args
    axes = ((1, 2, 127, 128, 255, 256), (0, 1, 127, 128, 255, 256),
            (1, 2, 255, 256, 65534, 65535), (0, 1, 20, 21, 22, 255, 256),
            (1, 2, 255, 256))
    for args in itertools.product(*axes):
        yield "boundary_cartesian", args
    rng = random.Random(SEED)
    for index in range(2048):
        yield "fixed_seed_interior", (rng.randint(1, 256), rng.randint(0, 256),
            rng.randint(1, 256 if index % 2 else 65535), rng.randint(0, 256),
            rng.randint(1, 256))
    for scale in range(1, 52):
        yield "exact_equality_rational_rescaling", (2, 5 * scale, 6 * scale, 3, 4)
    for name, args, expected in named_cases():
        yield "named_" + name, args
    base = [128, 101, 1000, 20, 1]
    bad_axes = ((0, 257, MAX64), (257, MAX64), (0, 65536, MAX64),
                (257, MAX64), (0, 257, MAX64))
    for axis, values in enumerate(bad_axes):
        for value in values:
            args = list(base)
            args[axis] = value
            yield "invalid_native_domain", tuple(args)
    yield "invalid_native_domain", (MAX64,) * 5
    yield "invalid_native_domain", (0,) * 5


def named_cases():
    return (
        ("old_sufficient_box_10", (128, 1, 10, 10, 1), 1),
        ("sharp_box_20", (128, 1, 10, 20, 1), 1),
        ("sharp_box_21", (128, 1, 10, 21, 1), 1),
        ("sharp_box_22", (128, 1, 10, 22, 1), 0),
        ("mathematical_counterexample_box_32", (128, 1, 10, 32, 1), 0),
        ("conservative_beta_upper_box_20", (128, 101, 1000, 20, 1), 1),
        ("conservative_beta_upper_box_21", (128, 101, 1000, 21, 1), 0),
        ("beta_below_equal", (2, 4, 6, 3, 4), 1),
        ("exact_equal", (2, 5, 6, 3, 4), 1),
        ("beta_above_equal", (2, 6, 6, 3, 4), 0),
        ("box_below_equal", (2, 5, 6, 2, 4), 1),
        ("box_above_equal", (2, 5, 6, 4, 4), 0),
        ("delta_below_equal", (2, 5, 6, 3, 3), 1),
        ("delta_above_equal", (2, 5, 6, 3, 5), 0),
        ("single_atom", (1, 256, 1, 256, 256), 1),
        ("zero_beta", (256, 0, 1, 256, 256), 1),
        ("zero_box", (256, 256, 1, 0, 256), 1),
        ("largest_denominator", (256, 256, 65535, 256, 256), 1),
    )


def host_invalid_cases():
    for axis in range(5):
        for value in (-1, 1 << 64, True, 1.0, "1", None):
            args = [2, 5, 6, 3, 4]
            args[axis] = value
            yield args
    yield [2, 5, 6, 3]
    yield [2, 5, 6, 3, 4, 0]


def case_commitments():
    digest, counts = hashlib.sha256(), Counter()
    for category, args in corpus():
        counts[category] += 1
        digest.update((json.dumps([category, list(args)], separators=(",", ":")) + "\n").encode())
    return {"native_case_count": sum(counts.values()), "case_counts": dict(counts),
            "case_stream_sha256": digest.hexdigest(), "host_rejection_cases": 32}
