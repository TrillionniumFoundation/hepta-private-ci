"""SOURCE_ONLY: complete rational vertices of K contained in a <=4 simplex.

No risk/H/model/solver-library call. A refusal is not an infeasibility proof.
The host retains inputs, this journal, and the full surrounding state contract.
"""
from fractions import Fraction as Q
from itertools import combinations
from math import comb

MAX_DIMENSION = 4
MAX_EQUALITIES = 4
MAX_EXTRA_INEQUALITIES = 8
MAX_BASES = 220
INPUT_BITS = 128
WORK_BITS = 8192


class RoutingRefusal(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise RoutingRefusal(reason)


def rational(x, external=False):
    need(type(x) is Q, "explicit Fraction")
    limit = INPUT_BITS if external else WORK_BITS
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= limit,
         "rational bit cap")
    return x


def add(a, b):
    return rational(rational(a) + rational(b))


def sub(a, b):
    return rational(rational(a) - rational(b))


def mul(a, b):
    return rational(rational(a) * rational(b))


def div(a, b):
    need(rational(b) != 0, "nonzero exact pivot")
    return rational(rational(a) / b)


def total(xs):
    result = Q(0)
    for x in xs:
        result = add(result, x)
    return result


def dot(a, b):
    need(len(a) == len(b), "matching linear dimension")
    return total(mul(x, y) for x, y in zip(a, b))


def row(x, n):
    need(type(x) is tuple and len(x) == 2, "linear row tuple")
    coefficients, rhs = x
    need(type(coefficients) is tuple and len(coefficients) == n,
         "complete linear coefficients")
    return tuple(rational(q, True) for q in coefficients), rational(rhs, True)


def rref(augmented, n):
    """Exact RREF; singularity is a value result, never a numerical tolerance."""
    matrix = [list(rational(x) for x in line) for line in augmented]
    need(all(len(line) == n + 1 for line in matrix), "augmented shape")
    pivots = []
    for column in range(n):
        target = len(pivots)
        chosen = next((i for i in range(target, len(matrix))
                       if matrix[i][column] != 0), None)
        if chosen is None:
            continue
        matrix[target], matrix[chosen] = matrix[chosen], matrix[target]
        divisor = matrix[target][column]
        matrix[target] = [div(x, divisor) for x in matrix[target]]
        for i in range(len(matrix)):
            if i == target or matrix[i][column] == 0:
                continue
            factor = matrix[i][column]
            matrix[i] = [sub(x, mul(factor, y))
                         for x, y in zip(matrix[i], matrix[target])]
        pivots.append(column)
    inconsistent = any(all(x == 0 for x in line[:n]) and line[n] != 0
                       for line in matrix)
    return tuple(tuple(line) for line in matrix), tuple(pivots), inconsistent


def enumerate_vertices(dimension, equalities, inequalities, journal):
    """Include sum(p)=1 and -p_i<=0; enumerate all additional active bases.

    equalities/inequalities are tuples of (coefficient_tuple, rhs).
    MAX_BASES bounds the whole menu before it begins.
    """
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", bases_started=0, bases_completed=0,
                   basis_rows=[], first_error=None,
                   risk_calls=0, H_calls=0, model_calls=0, parameter_writes=0)
    try:
        need(type(dimension) is int and 1 <= dimension <= MAX_DIMENSION,
             "one through four legal continue actions")
        n = dimension
        need(type(equalities) is tuple and len(equalities) <= MAX_EQUALITIES,
             "bounded equality rows")
        need(type(inequalities) is tuple
             and len(inequalities) <= MAX_EXTRA_INEQUALITIES,
             "bounded inequality rows")
        supplied_eq = tuple(row(x, n) for x in equalities)
        supplied_le = tuple(row(x, n) for x in inequalities)
        eq = ((tuple(Q(1) for _ in range(n)), Q(1)),) + supplied_eq
        nonnegative = tuple(
            (tuple(Q(-int(i == j)) for i in range(n)), Q(0))
            for j in range(n)
        )
        le = nonnegative + supplied_le
        journal.update(dimension=n, original_equalities=eq,
                       original_inequalities=le,
                       nonnegative_rows_precede_supplied_inequalities=True)
        reduced, pivots, inconsistent = rref(
            tuple(coeff + (rhs,) for coeff, rhs in eq), n)
        journal.update(equality_rref=reduced, equality_pivots=pivots)
        if inconsistent:
            journal.update(status="COMPLETE_EMPTY",
                           empty_reason="INCONSISTENT_EQUALITIES",
                           complete_enumeration_not_required_by_this_witness=True)
            return {"status": "COMPLETE_EMPTY", "vertices": (),
                    "reason": "INCONSISTENT_EQUALITIES"}
        rank = len(pivots)
        count = n - rank
        need(1 <= rank <= n and 0 <= count <= n-1, "simplex equality rank")
        menu_size = comb(len(le), count)
        need(menu_size <= MAX_BASES, "complete active-basis budget")
        journal.update(active_rows_per_basis=count, planned_bases=menu_size)
        independent_eq = reduced[:rank]
        vertices = set()
        for active in combinations(range(len(le)), count):
            attempt = {"active_inequalities": active, "status": "STARTED"}
            journal["basis_rows"].append(attempt)
            journal["bases_started"] += 1
            selected = tuple(le[j][0] + (le[j][1],) for j in active)
            matrix, basis_pivots, bad = rref(independent_eq + selected, n)
            attempt.update(reduced=matrix, pivots=basis_pivots)
            if bad or len(basis_pivots) != n:
                attempt.update(status="SINGULAR_OR_INCONSISTENT")
            else:
                point = tuple(rational(matrix[j][n]) for j in range(n))
                eq_fail = tuple(j for j, (a, b) in enumerate(eq)
                                if dot(a, point) != b)
                le_fail = tuple(j for j, (a, b) in enumerate(le)
                                if dot(a, point) > b)
                attempt.update(point=point, equality_violations=eq_fail,
                               inequality_violations=le_fail)
                if eq_fail or le_fail:
                    attempt.update(status="INFEASIBLE_CANDIDATE")
                else:
                    repeated = point in vertices
                    vertices.add(point)
                    attempt.update(status="DUPLICATE_VERTEX" if repeated else "VERTEX")
            journal["bases_completed"] += 1
        need(journal["bases_completed"] == menu_size, "all active bases completed")
        ordered = tuple(sorted(vertices))
        status = "COMPLETE_NONEMPTY" if ordered else "COMPLETE_EMPTY"
        journal.update(status=status, vertices=ordered,
                       empty_reason=None if ordered else
                       "NO_FEASIBLE_VERTEX_AFTER_COMPLETE_ENUMERATION")
        return {"status": status, "vertices": ordered,
                "all_constraints_preserved": True,
                "empty_only_after_complete_algebra_or_equality_witness": True}
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
