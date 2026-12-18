"""Frozen scalar, offset, interval and refusal comparisons, before fitting."""

from dataclasses import replace
from fractions import Fraction as F
import math
import mpmath as mp
from curve_bounds import ce_interval
from fit_model import evaluate, solve
from problem import dataset, decide, features
from proper_loss import h, proper_loss
from records import number, pair
from reference import scalar_reference, true_ce


def verify_components(recorder):
    points = (
        -64.0,
        -16.0,
        -2.0,
        math.nextafter(-0.5, -math.inf),
        -0.5,
        math.nextafter(-0.5, 0.0),
        -1e-20,
        0.0,
        1e-20,
        math.nextafter(0.5, 0.0),
        0.5,
        math.nextafter(0.5, math.inf),
        2.0,
        16.0,
        64.0,
    )
    for index, z in enumerate(points):
        exact = number(z)
        reference = (
            mp.mpf(1) / 2 if z == 0 else (mp.expm1(exact) - exact) / (exact * exact)
        )
        actual = h(z)
        recorder.check(
            "h",
            str(index),
            [pair("h", actual, reference, "1e-30", "2e-12")],
            {"finite_positive": math.isfinite(actual) and actual > 0},
            {"z_hex": z.hex()},
        )
    for eta in (0.0, 1e-20, 1e-10, 0.125, 1.0, 2.0):
        for difference in (-4.0, -0.5, -(2.0**-20), 0.0, 2.0**-20, 0.5, 4.0):
            actual = proper_loss(eta, difference, 0.0)
            reference = scalar_reference(eta, difference, 0.0)
            recorder.check(
                "loss",
                eta.hex() + "/" + difference.hex(),
                [
                    pair(name, a, b, "1e-30", "2e-12")
                    for name, a, b in zip(
                        ("loss", "gradient", "curvature"), actual, reference
                    )
                ],
                {
                    "nonnegative_loss": actual[0] >= 0,
                    "positive_curvature": actual[2] > 0,
                },
            )
    for offset in (0, 65, 2**60):
        for eta in (0.0, 1e-20, 1.0, 2.0):
            actual = proper_loss(eta, 0.375, -0.125)
            reference = scalar_reference(
                number(eta),
                number(offset) + mp.mpf(3) / 8,
                number(offset) - mp.mpf(1) / 8,
            )
            naive_difference = float(offset + 0.375) - float(offset - 0.125)
            recorder.check(
                "offset",
                str(offset) + "/" + eta.hex(),
                [
                    pair(name, a, b, "1e-30", "2e-12")
                    for name, a, b in zip(
                        ("loss", "gradient", "curvature"), actual, reference
                    )
                ],
                {
                    "registered_naive_difference": naive_difference
                    == (0.0 if offset == 2**60 else 0.5)
                },
                {
                    "naive_difference": naive_difference,
                    "stable_difference": 0.5,
                    "physical_budget_claim": False,
                },
            )
    for j in range(1, 33):
        eta = F(j, 16)
        lo, hi = ce_interval(eta, 1)
        exact = true_ce(eta, 1)
        recorder.check(
            "interval",
            str(j),
            [
                pair(
                    "midpoint",
                    (lo + hi) / 2,
                    exact,
                    number((hi - lo) / 2) + mp.mpf("1e-60"),
                    0,
                )
            ],
            {
                "ordered_and_contains_reference": lo <= hi
                and number(lo) - mp.mpf("1e-60")
                <= exact
                <= number(hi) + mp.mpf("1e-60")
            },
            {"risk": [eta.numerator, eta.denominator], "width": str(number(hi - lo))},
        )
    rows, _ = dataset("neutral")
    bad = (replace(rows[0], weight=F(-1, 2)),) + rows[1:]
    refusals = (
        ("nonfinite_h", lambda: h(float("nan"))),
        ("h_domain", lambda: h(65.0)),
        ("negative_risk", lambda: proper_loss(-1.0, 0.0, 0.0)),
        ("risk_domain", lambda: proper_loss(2.01, 0.0, 0.0)),
        ("nonfinite_prediction", lambda: proper_loss(1.0, float("inf"), 0.0)),
        ("outcome_domain", lambda: proper_loss(1.0, 0.0, 33.0)),
        ("product_domain", lambda: proper_loss(2.0, 32.0, -32.0)),
        ("unknown_data", lambda: dataset("unknown")),
        ("feature_domain", lambda: features(3.0, 0, 3)),
        ("physical_budget", lambda: decide((0.0, 0.0), 0.0, 0, 0)),
        ("negative_weight", lambda: evaluate(bad, (0.0, 0.0), 1 / 64)),
        ("empty_solver", lambda: solve((), 1 / 64, lambda record: None)),
    )
    for name, operation in refusals:
        refused, message = False, ""
        try:
            operation()
        except ValueError as exc:
            refused, message = True, str(exc)
        recorder.check(
            "refusal",
            name,
            flags={"registered_value_error": refused},
            details={"error": message},
        )
