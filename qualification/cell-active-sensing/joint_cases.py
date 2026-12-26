"""Finite independent arithmetic and association-bound qualification cases."""

from fractions import Fraction as F
import itertools
import random

from joint_belief import association_bounds, enumerate_joint, formula, quantize_joint, reference
from native_voi import Q, REJECT, enumerate_value
from qualify_voi import require

SEED = 2026121507


def rational(value):
    return [str(value.numerator), str(value.denominator)]


def numeric(kernel, records):
    tables = [(a*Q//8, b*Q//8, c*Q//8, (8-a-b-c)*Q//8)
              for a in range(9) for b in range(9-a) for c in range(9-a-b)]
    cases = [("simplex", (*w, e, c)) for w in tables for e in (0, Q//8, Q//4, 3*Q//8, Q//2)
             for c in (0, Q//16, Q//4, Q//2, Q)]
    rng = random.Random(SEED)
    for _ in range(512):
        cuts = sorted([0, Q]+[rng.randint(0, Q) for _ in range(3)])
        cases.append(("random", (*[b-a for a, b in zip(cuts, cuts[1:])], rng.randint(0, Q//2), rng.randint(0, Q))))
    for i in (1, 3, 5, -1, -3, -5):
        for cost in (0, 1):
            cases.append(("ties", (Q//4, Q//4-i, Q//4+i, Q//4, Q//4, cost)))
    for index in range(6):
        upper = Q//2 if index == 4 else Q
        for invalid in (-(2**63), -1, upper+1, 2**63-1):
            values = [Q//4]*4+[Q//8, Q//16]
            values[index] = invalid
            cases.append(("refusal", tuple(values)))
    cases += [("normalization-refusal", (0, 0, 0, 0, 0, 0)),
              ("normalization-refusal", (Q, Q, Q, Q, 0, 0))]
    valid, refused, max_error = 0, 0, F(0)
    for label, values in cases:
        expected = reference(values)
        actual = [kernel.invoke(values), kernel.invoke(values)]
        require(actual == [expected, expected], "joint native disagrees with integer contract")
        row = dict(label=label, values=values, expected=expected, native=actual)
        if expected == REJECT:
            refused += 1
        else:
            w = [F(v, Q) for v in values[:4]]
            e, c = [F(v, Q) for v in values[4:]]
            direct = enumerate_joint(w, e, c)
            require(direct == formula(w, e, c), "general joint formula differs from enumeration")
            error = abs(F(expected, Q)-direct)
            require(error <= F(1, 2*Q), "represented joint rounding bound violated")
            require(-Q <= expected <= Q//2, "joint result outside proved range")
            row.update(exact_net=rational(direct), rounding_error=rational(error))
            max_error = max(max_error, error)
            valid += 1
        records.append(row)
    return dict(valid=valid, refused=refused, maximum_represented_error=float(max_error))


def quantization(kernel, records):
    rng, cases = random.Random(SEED+1), []
    for _ in range(1024):
        raw = [rng.randint(0, 10**7) for _ in range(4)]
        if not sum(raw):
            raw[0] = 1
        denominator = rng.randint(1000, 10**8)
        cases.append(([F(v, sum(raw)) for v in raw], F(rng.randint(0, denominator), 2*denominator),
                      F(rng.randint(0, denominator), denominator)))
    for offset in (-3, -1, 0, 1, 3):
        for w in ((F(1, 2), F(1, 2), F(0), F(0)), (F(0), F(0), F(1, 2), F(1, 2))):
            cases.append((w, F(0), F(1, 2)+F(offset, 4*Q)))
    mismatches, max_error = 0, F(0)
    for index, (w, e, c) in enumerate(cases):
        represented = quantize_joint(w)+[round(e*Q), round(c*Q)]
        require(sum(represented[:4]) == Q and all(abs(F(v,Q)-original) < F(1,Q)
                for v, original in zip(represented[:4], w)), "joint quantizer contract differs")
        expected, actual = enumerate_joint(w, e, c), kernel.invoke(represented)
        require(actual != REJECT, "valid represented joint table refused")
        error = abs(F(actual, Q)-expected)
        require(error <= F(11, 2*Q), "joint total quantization bound violated")
        mismatch = (expected > 0) != (actual > 0)
        if mismatch:
            require(abs(expected) <= F(11, 2*Q), "joint decision differs outside error band")
        mismatches += mismatch
        max_error = max(max_error, error)
        records.append(dict(label="original-joint", index=index, weights=list(map(rational, w)),
            noise=rational(e), cost=rational(c), represented=represented, exact_net=rational(expected),
            native=actual, decision_mismatch=mismatch))
    require(mismatches > 0, "joint decision boundary was not exercised")
    return dict(cases=len(cases), decision_mismatches=mismatches, maximum_error=float(max_error),
                proved_error_bound=float(F(11, 2*Q)))


def bounds(records):
    count, independence = 0, 0
    for q, p, e, c in itertools.product([F(i,8) for i in range(9)], [F(i,8) for i in range(9)],
                                       [F(i,8) for i in range(5)], [F(0), F(1,8), F(1)]):
        lo, hi = max(F(0), q+p-1), min(q, p)
        tzero = min(hi, max(lo, -(1-2*q-2*p)/4))
        ts = [lo, hi, tzero]+[lo+(hi-lo)*F(i,4) for i in range(5)]
        sampled = [enumerate_joint((1-q-p+t, p-t, q-t, t), e, c) for t in ts]
        lower, upper = association_bounds(q, p, e, c)
        require(min(sampled) == lower and max(sampled) == upper, "association bounds not attained")
        product = ((1-q)*(1-p), (1-q)*p, q*(1-p), q*p)
        require(enumerate_joint(product, e, c) == enumerate_value(q, p, e, c), "product special case differs")
        records.append(dict(label="association-bound", q=rational(q), p=rational(p), noise=rational(e),
                            cost=rational(c), lower=rational(lower), upper=rational(upper)))
        count += 1
        independence += 1
    correlated = (F(0), F(1,4), F(1,2), F(1,4))
    false_product = enumerate_value(F(3,4), F(1,2), F(0), F(1,8))
    actual = enumerate_joint(correlated, F(0), F(1,8))
    require(false_product == F(1,8) and actual == -F(1,8), "association counterexample differs")
    return dict(sharp_bound_cases=count, exact_independence_special_cases=independence,
                same_marginal_counterexample={"product_net": float(false_product), "correlated_net": float(actual)})


def wrapper(kernel):
    bad = [[], [0]*5, [0]*7, [True]+[0]*5, [0.0]+[0]*5, [None]+[0]*5,
           [2**63]+[0]*5, [-(2**63)-1]+[0]*5]
    before = kernel.calls
    for values in bad:
        try:
            kernel.invoke(values)
        except ValueError:
            continue
        raise ValueError("joint wrapper accepted malformed ABI values")
    require(kernel.calls == before, "joint wrapper rejection executed native")
    return dict(cases=len(bad), native_calls=0)
