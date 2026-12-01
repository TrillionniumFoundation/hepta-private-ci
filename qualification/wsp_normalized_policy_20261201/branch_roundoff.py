#!/usr/bin/env python3
"""Exact certificate for the native raw success-branch error bound.

No checkpoint, task label, observed error or fitted tolerance is an input.
Fractions extend the positive-operator envelope in B49_GUARD.md with an
unnormalized emission, a 33-term sum, failure complement and branch product. Outward
256-bit dyadic projection bounds integer growth and preserves all underflow.
"""
from fractions import Fraction as F
from itertools import combinations
import json

N = 33
U = F(1, 2**53)
ETA = F(1, 2**1074)
SCALE = 2**256


def gamma(k):
    return k * U / (1 - k * U)


def down(x):
    return F((x.numerator * SCALE) // x.denominator, SCALE)


def up(x):
    q, r = divmod(x.numerator * SCALE, x.denominator)
    return F(q + bool(r), SCALE)


def prefix_envelope(observed, stop):
    a, b, e = F(1), F(1), F(0)
    mlo = mhi = F(1)
    rho_lo, rho_hi = 1 - F(1, 2**30), 1 + F(1, 2**30)
    cmin, cmax = F(1, 128), F(1)
    gm, gl, gs = gamma(66), gamma(3), gamma(33)
    dm, dl = 2 * N * N * (1 + gm) * ETA, 3 * (1 + gl) * ETA
    ds = N * (1 + gs) * ETA
    for tick in range(1, stop + 1):
        a, b = down((1 - gm) * a), up((1 + gm) * b)
        e = up((1 + gm) * rho_hi * e + dm)
        mlo, mhi = down(mlo * rho_lo), up(mhi * rho_hi)
        assert F(1, 2) < a <= b < 2 and F(1, 2) < mlo <= mhi < 2
        assert e < F(1, 2**200)
        if tick not in observed:
            continue
        e = up((1 + U) * (b * mhi * dl + ((1 + gl) * cmax + dl) * e) + N * ETA)
        a, b = down((1 - U) * (1 - gl) * a), up((1 + U) * (1 + gl) * b)
        zmin = down(mlo * cmin)
        dlo = (1 - gs) * a - ((1 - gs) * e + ds) / zmin
        dhi = (1 + gs) * b + ((1 + gs) * e + ds) / zmin
        assert zmin > F(1, 256) and dlo > F(1, 2)
        a, b, e = down((1 - U) * a / dhi), up((1 + U) * b / dlo), up((1 + U) * e / (dlo * zmin) + N * ETA)
        mlo = mhi = F(1)
        assert F(1, 2) < a <= b < 2 and e < F(1, 2**200)
    return a, b, e, mlo, mhi


def branch_bound(observed, at):
    assert all(t < at for t in observed) and len(observed) <= 3
    a, b, e, mlo, mhi = prefix_envelope(observed, at)
    gl, gs = gamma(3), gamma(33)
    dl, ds = 3 * (1 + gl) * ETA, N * (1 + gs) * ETA
    # Emission: two products and one sum, then coordinatewise mass product.
    e = up((1 + U) * (b * mhi * dl + ((1 + gl) + dl) * e) + N * ETA)
    a, b = down((1 - U) * (1 - gl) * a), up((1 + U) * (1 + gl) * b)
    # All 33 states participate in the predictive likelihood, unlike X83's 16.
    error = up(max(1 - a * (1 - gs), b * (1 + gs) - 1, F(0)) * mhi + (1 + gs) * e + ds)
    exact_lower = down(mlo / 128)
    computed_lower = down(a * (1 - gs) * exact_lower - (1 + gs) * e - ds)
    assert exact_lower > F(1, 256) and computed_lower > F(1, 512)
    # RN(1-f) is in [0,1]. Its error <= u+eta; the final product incurs
    # <=u*(M+error)+eta. Keeping the two errors separate avoids treating the
    # rounded complement as an exact failure-law complement.
    success_error = up((1 + U) * error + 2 * U * mhi + ETA * (mhi + 1))
    return success_error, error, exact_lower, computed_lower


def main():
    rows = []
    for at in range(1, 7):
        for n in range(4):
            for observed in combinations(range(1, at), n):
                error, predictive_error, exact_lo, computed_lo = branch_bound(observed, at)
                rows.append(dict(at_tick=at, observed_ticks=list(observed),
                    success_error_upper=str(error), success_error_upper_float=float(error),
                    predictive_error_upper=str(predictive_error),
                    exact_predictive_lower=str(exact_lo), computed_predictive_lower=str(computed_lo)))
    assert len(rows) == 56
    worst = max(rows, key=lambda x: F(x['success_error_upper']))
    assert F(worst['success_error_upper']) < F(1, 2**39)
    result = dict(schema='hepta.normalized-policy.raw-branch-roundoff-certificate.v1',
        status='PASS', prefix_history_patterns=56,
        declared_success_branch_absolute_error='1/549755813888',
        worst_pattern={k:worst[k] for k in ['at_tick','observed_ticks','success_error_upper','success_error_upper_float']},
        exact_rational_outward_projection_bits=256, observed_checkpoint_errors_used=False,
        new_worlds=0, training_steps=0, policy_quality_claim=False,
        support_preservation_under_typed_admission=True, rows=rows)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
