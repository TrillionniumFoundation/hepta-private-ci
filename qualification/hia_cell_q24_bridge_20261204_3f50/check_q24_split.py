"""Bounded arithmetic checks and explicit counterexamples, with actual costs."""

import hashlib
import itertools
import json
import pathlib
import random
import resource
import time

from q24_split_reference import I64_MAX
from q24_split_reference import LIMIT
from q24_split_reference import MAX_WIDTH
from q24_split_reference import Q
from q24_split_reference import affine_reference
from q24_split_reference import affine_split
from q24_split_reference import checked_direct_i64


def main():
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    counts = {}
    checked_rows = 0
    checked_products = 0

    def check(group, features, weights, bias):
        nonlocal checked_rows, checked_products
        expected = affine_reference(features, weights, bias)
        observed = affine_split(features, weights, bias)
        assert observed == expected, (group, expected, observed)
        counts[group] = counts.get(group, 0) + 1
        checked_rows += 1
        checked_products += len(features)

    edge = [-LIMIT, -Q - 1, -Q, -3, -1, 0, 1, 3, Q, Q + 1, LIMIT]
    for x, w, bias in itertools.product(edge, edge, [-LIMIT, -1, 0, 1, LIMIT]):
        check("single_product_boundaries", [x], [w], bias)

    small = [-3, -1, 0, 1, 3]
    weights = [-Q - 1, -Q // 2, -1, 1, Q // 2, Q + 1]
    for x0, x1, w0, w1, bias in itertools.product(
        small, small, weights, weights, [-1, 0, 1]
    ):
        check("two_product_sign_and_carry", [x0, x1], [w0, w1], bias)

    for width in [1, 2, 63, 64, 511, 512, 1024, MAX_WIDTH]:
        for sign, bias in itertools.product([-1, 1], [-LIMIT, 0, LIMIT]):
            check("maximum_magnitude", [LIMIT] * width, [sign * LIMIT] * width, bias)
        check("maximum_residue", [-1] * width, [1] * width, 0)
        check("alternating_sign", [-LIMIT, LIMIT] * (width // 2) + [1] * (width % 2), [LIMIT] * width, -1)

    generator = random.Random(0x3F50)
    widths = [1, 2, 7, 63, 64, 511, 512, 1024, MAX_WIDTH]
    for row in range(180):
        width = widths[row % len(widths)]
        check(
            "deterministic_random_rows",
            [generator.randint(-LIMIT, LIMIT) for _ in range(width)],
            [generator.randint(-LIMIT, LIMIT) for _ in range(width)],
            generator.randint(-LIMIT, LIMIT),
        )

    features = [LIMIT] * 1024
    weights = [LIMIT] * 512 + [-LIMIT] * 512
    check("valid_output_after_wide_cancellation", features, weights, 0)
    assert affine_reference(features, weights, 0) == 0
    try:
        checked_direct_i64(features, weights, 0)
    except OverflowError:
        narrow_accumulator_rejected = True
    else:
        raise AssertionError("narrow accumulation did not expose the expected overflow")

    assert affine_split([-3], [Q // 2], 0) == -1
    assert (-3 * (Q // 2)) >> 24 == -2
    assert affine_split([3], [Q // 2], 0) == 1
    assert round(3 / 2) == 2

    bounds = {
        "absolute_product": LIMIT * LIMIT,
        "absolute_quotient_sum": LIMIT + MAX_WIDTH * (LIMIT * LIMIT // Q),
        "residue_sum": MAX_WIDTH * (Q - 1),
        "absolute_floor_score_conservative": LIMIT + MAX_WIDTH * (LIMIT * LIMIT // Q) + MAX_WIDTH,
    }
    assert all(value < I64_MAX for value in bounds.values())
    files = [pathlib.Path(__file__), pathlib.Path(__file__).with_name("q24_split_reference.py")]
    result = {
        "schema": "hia-cell-q24-split-reference-check-v1",
        "status": "PASS_BOUNDED_REFERENCE_CHECKS",
        "checked_rows": checked_rows,
        "checked_products": checked_products,
        "groups": counts,
        "i64_intermediate_bounds": bounds,
        "narrow_i64_counterexample": {
            "width": 1024,
            "first_512_products": 1 << 54,
            "partial_numerator": 1 << 63,
            "final_exact_score": 0,
            "narrow_accumulator_rejected": narrow_accumulator_rejected,
        },
        "negative_floor_requires_correction": {"numerator": -3 * (Q // 2), "floor": -2, "original_truncation": -1},
        "nearest_even_is_different": {"numerator": 3 * (Q // 2), "nearest_even": 2, "original_truncation": 1},
        "wall_seconds": time.monotonic() - start_wall,
        "cpu_seconds": time.process_time() - start_cpu,
        "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        "model_training": False,
        "native_hia_execution": False,
        "rust_cell_test_execution": False,
        "universal_proof_from_finite_checks": False,
    }
    path = pathlib.Path(__file__).with_name("REFERENCE_CHECK_RESULT.json")
    with path.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
