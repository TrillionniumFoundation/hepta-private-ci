"""Independent exact-rational checks for anchored campaign withdrawal."""
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
import time


def add(a, b):
    return [[x + y for x, y in zip(u, v)] for u, v in zip(a, b)]


def neg(a):
    return [[-x for x in row] for row in a]


def mul(a, b):
    return [[sum((x * y for x, y in zip(row, column)), F(0))
             for column in zip(*b)] for row in a]


def transpose(a):
    return [list(row) for row in zip(*a)]


def inverse2(a):
    determinant = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    assert determinant > 0
    return [[a[1][1] / determinant, -a[0][1] / determinant],
            [-a[1][0] / determinant, a[0][0] / determinant]]


def norm2(a):
    return sum((x * x for row in a for x in row), F(0))


def scalar(a, value):
    return [[value * x for x in row] for row in a]


def trace(a):
    return sum((a[i][i] for i in range(len(a))), F(0))


def quantize_q24(value):
    quotient, remainder = divmod(value.numerator * (1 << 24), value.denominator)
    if 2 * remainder > value.denominator or (2 * remainder == value.denominator and quotient % 2):
        quotient += 1
    return F(quotient, 1 << 24)


def quantize(matrix):
    return [[quantize_q24(x) for x in row] for row in matrix]


ROWS = [([1, 0], [1, 0], F(1)), ([1, 1], [0, 1], F(2)),
        ([1, -1], [1, 1], F(3)), ([1, 2], [-1, 2], F(0))]
ANCHOR = [[F(1, 4), F(-1, 2)], [F(3, 4), F(1, 8)]]
IDENTITY = [[F(1), F(0)], [F(0), F(1)]]


def statistics(indices):
    g, b = scalar(IDENTITY, F(0)), scalar(IDENTITY, F(0))
    for i in indices:
        z, y, weight = ROWS[i]
        g = add(g, [[weight * F(u) * F(v) for v in z] for u in z])
        b = add(b, [[weight * F(u) * F(v) for v in y] for u in z])
    return g, b


def objective(w, indices, lam):
    total = lam * norm2(add(w, neg(ANCHOR)))
    for i in indices:
        z, y, weight = ROWS[i]
        total += weight * norm2(add(mul([[F(x) for x in z]], w), neg([[F(x) for x in y]])))
    return total


def run_checks():
    started = time.perf_counter()
    checked = []
    g, b = statistics(range(4))
    for lam in (F(1, 2), F(3, 2), F(5)):
        a = add(g, scalar(IDENTITY, lam))
        c = add(b, scalar(ANCHOR, lam))
        old = mul(inverse2(a), c)
        old_q = quantize(old)
        old_residual = add(mul(a, old_q), neg(c))
        old_error = add(old_q, neg(old))
        assert norm2(old_error) <= norm2(old_residual) / lam ** 2
        assert objective(old_q, range(4), lam) - objective(old, range(4), lam) == trace(
            mul(transpose(old_residual), mul(inverse2(a), old_residual)))
        for bits in itertools.product((0, 1), repeat=4):
            removed = [i for i, selected in enumerate(bits) if selected]
            retained = [i for i in range(4) if i not in removed]
            gr, br = statistics(removed)
            gn, bn = statistics(retained)
            an = add(gn, scalar(IDENTITY, lam))
            cn = add(bn, scalar(ANCHOR, lam))
            new = mul(inverse2(an), cn)
            new_q = quantize(new)
            residual = add(mul(an, new_q), neg(cn))
            rhs = add(mul(gr, old), neg(br))
            assert add(new, neg(old)) == mul(inverse2(an), rhs)
            assert norm2(add(new, neg(old))) <= norm2(rhs) / lam ** 2
            rhs_old_q = add(add(mul(gr, old_q), neg(br)), neg(old_residual))
            assert add(new, neg(old_q)) == mul(inverse2(an), rhs_old_q)
            rhs_both_q = add(rhs_old_q, residual)
            assert add(new_q, neg(old_q)) == mul(inverse2(an), rhs_both_q)
            assert norm2(add(new_q, neg(old_q))) <= norm2(rhs_both_q) / lam ** 2
            error = add(new_q, neg(new))
            gap = objective(new_q, retained, lam) - objective(new, retained, lam)
            identity = trace(mul(transpose(residual), mul(inverse2(an), residual)))
            assert gap == identity
            assert norm2(error) <= norm2(residual) / lam ** 2
            assert F(0) <= gap <= norm2(residual) / lam
            if not retained:
                assert new == ANCHOR and new_q == ANCHOR
            checked.append(dict(lam=str(lam), removed=removed, exact_withdrawal=True,
                                q24_residual_correction=True, error_bound=True,
                                objective_identity_and_bound=True))
    # Same lambda symbol with newly renormalized sample weights is a different objective.
    old, new = F(3, 4), F(1, 2)
    naive = (F(1, 2) * old - F(1)) / F(2)
    assert new - old == F(-1, 4) and naive == F(-5, 16)
    # A direction without lambda regularization need not satisfy A >= lambda I.
    lam = F(2)
    matrix = [[lam, F(0)], [F(0), F(1, 4)]]
    residual = [[F(0)], [F(1)]]
    error = mul(inverse2(matrix), residual)
    gap = trace(mul(transpose(residual), error))
    assert norm2(error) > norm2(residual) / lam ** 2
    assert gap > norm2(residual) / lam
    # Actual ties-to-even, including negative half steps.
    quantum = F(1, 1 << 24)
    for numerator, expected in [(1, 0), (3, 2), (-1, 0), (-3, -2)]:
        assert quantize_q24(F(numerator, 2) * quantum) == expected * quantum
    return dict(schema="hepta.campaign-withdrawal-independent-fraction.v1",
                passed=True, matrix_cases=len(checked), cases=checked,
                normalized_weight_counterexample=dict(actual_delta="-1/4", naive_delta="-5/16"),
                unregularized_direction_counterexample=dict(error_squared=str(norm2(error)),
                    invalid_bound=str(norm2(residual) / lam ** 2), objective_gap=str(gap)),
                q24_ties_to_even_controls=4, no_runtime_authorization_claim=True,
                no_native_overflow_coverage_claim=True,
                elapsed_seconds=time.perf_counter() - started)


if __name__ == "__main__":
    result = run_checks()
    output = Path(__file__).with_name("FRACTION_RESULTS.json")
    with output.open("x") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("passed", "matrix_cases", "elapsed_seconds")}))
