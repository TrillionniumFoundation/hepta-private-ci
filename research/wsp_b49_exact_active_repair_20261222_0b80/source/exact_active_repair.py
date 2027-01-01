"""One bounded rational projection onto the original saved active face.

This module has no I/O, imports no solver, and does nothing until called.
The caller fixes the original active indices before any new arithmetic.
"""
from fractions import Fraction as F

DIMENSION = 49
UNIT_ROUNDOFF = F(1, 1 << 53)
HALF_MIN_SUBNORMAL = F(1, 1 << 1075)
RHO_SQUARED = F(7473634191514381335401, 18889465931478580854784)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def dot(left, right, work):
    need(len(left) == len(right), 'complete exact dot axis')
    return work.sum(work.mul(a, b) for a, b in zip(left, right))


def inward_guard(parent, work):
    need(type(parent) in (tuple, list) and len(parent) == DIMENSION,
         'complete original parent49')
    for value in parent:
        work.value(value)
    domains = tuple(work.add(abs(value), F(1)) for value in parent)
    errors = tuple(work.add(work.mul(UNIT_ROUNDOFF, bound), HALF_MIN_SUBNORMAL)
                   for bound in domains)
    total = work.sum(errors)
    guard = work.mul(F(2), total)
    need(total > 0 and guard > total, 'positive fixed storage-rounding guard')
    return dict(coordinate_domains=domains, coordinate_error_bounds=errors,
                total_error=total, uniform_generation_guard=guard,
                rule='2*sum_j(2^-53*(abs(parent_j)+1)+2^-1075)',
                covers='parameter storage rounding in exact affine rows only',
                actual_BLAS_error_bound_claimed=False)


def solve_spd(matrix, rhs, work, budget):
    """Exact LDL^T, no pivot replacement or fallback after a nonpositive pivot."""
    n = len(rhs)
    need(type(matrix) is list and 1 <= n <= DIMENSION and len(matrix) == n,
         'bounded complete saved active Gram axis')
    need(all(type(row) is list and len(row) == n for row in matrix), 'square exact Gram matrix')
    for i, row in enumerate(matrix):
        work.value(rhs[i])
        for j, value in enumerate(row):
            work.value(value)
            need(value == matrix[j][i], 'exact symmetric Gram matrix')
    lower = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    diagonal = []
    for i in range(n):
        budget()
        for j in range(i):
            correction = work.sum(work.mul(work.mul(lower[i][k], lower[j][k]), diagonal[k])
                                  for k in range(j))
            lower[i][j] = work.div(work.sub(matrix[i][j], correction), diagonal[j])
        correction = work.sum(work.mul(work.mul(lower[i][k], lower[i][k]), diagonal[k])
                              for k in range(i))
        pivot = work.sub(matrix[i][i], correction)
        need(pivot > 0, 'original active Gram has a nonpositive exact LDL pivot')
        diagonal.append(pivot)
    forward = []
    for i in range(n):
        budget()
        forward.append(work.sub(rhs[i], work.sum(work.mul(lower[i][j], forward[j])
                                                for j in range(i))))
    scaled = [work.div(value, pivot) for value, pivot in zip(forward, diagonal)]
    solution = [F(0)] * n
    for i in range(n - 1, -1, -1):
        budget()
        solution[i] = work.sub(scaled[i], work.sum(work.mul(lower[j][i], solution[j])
                                                  for j in range(i + 1, n)))
    for i in range(n):
        budget()
        need(dot(matrix[i], solution, work) == rhs[i], 'independent exact Gram residual')
    return tuple(solution), tuple(diagonal)


def row_vector(row, features, work):
    need(type(row) is dict and type(row.get('feature')) is int and
         0 <= row['feature'] < len(features) and type(row.get('sign')) is int and
         row['sign'] in (-1, 1), 'original signed feature row')
    work.value(row['bound'])
    feature = features[row['feature']]
    need(type(feature) in (list, tuple) and len(feature) == DIMENSION and feature[-1] == F(1),
         'complete original hidden48 plus bias')
    for value in feature:
        work.value(value)
        need(abs(value) <= 1, 'original tanh/bias coefficient bound')
    return tuple(value if row['sign'] == 1 else -value for value in feature)


def check_all(rows, features, point, guard, work, budget):
    original_bad, guarded_bad = [], []
    original_min = guarded_min = None
    for index, row in enumerate(rows):
        budget()
        value = dot(row_vector(row, features, work), point, work)
        original_slack = work.sub(value, row['bound'])
        guarded_slack = work.sub(original_slack, guard)
        original_min = original_slack if original_min is None else min(original_min, original_slack)
        guarded_min = guarded_slack if guarded_min is None else min(guarded_min, guarded_slack)
        if original_slack < 0:
            original_bad.append(dict(row=index, feature=row['feature']))
        if guarded_slack < 0:
            guarded_bad.append(dict(row=index, feature=row['feature']))
    return dict(rows=len(rows), original_failures=original_bad, guarded_failures=guarded_bad,
                original_minimum=str(original_min), guarded_minimum=str(guarded_min),
                all_original_rows_pass=not original_bad, all_guarded_rows_pass=not guarded_bad)


def repair(system, parent, active, work, budget):
    """One specified rational candidate; caller alone decides whether to serialize."""
    rows, features = system['inequalities'], system['features']
    need(type(rows) is list and 1 <= len(rows) <= 2472 and
         type(features) is list and 1 <= len(features) <= 1236, 'bounded original complete system')
    need(type(active) in (list, tuple) and 1 <= len(active) <= DIMENSION and
         all(type(index) is int and 0 <= index < len(rows) for index in active) and
         len(set(active)) == len(active), 'unique original saved active row indices')
    rounding = inward_guard(parent, work)
    guard = rounding['uniform_generation_guard']
    vectors = [row_vector(rows[index], features, work) for index in active]
    n = len(active)
    gram = [[F(0) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        budget()
        for j in range(i + 1):
            value = dot(vectors[i], vectors[j], work)
            gram[i][j] = gram[j][i] = value
    rhs = [work.sub(work.add(rows[index]['bound'], guard), dot(vector, parent, work))
           for index, vector in zip(active, vectors)]
    multipliers, pivots = solve_spd(gram, rhs, work, budget)
    point = tuple(work.add(parent[j], work.sum(work.mul(vector[j], multiplier)
                                              for vector, multiplier in zip(vectors, multipliers)))
                  for j in range(DIMENSION))
    for index, vector in zip(active, vectors):
        budget()
        need(dot(vector, point, work) == work.add(rows[index]['bound'], guard),
             'exact saved-face equality')
    checks = check_all(rows, features, point, guard, work, budget)
    delta = tuple(work.sub(value, anchor) for value, anchor in zip(point, parent))
    squared = dot(delta, delta, work)
    domains_pass = all(abs(value) <= bound for value, bound in zip(point, rounding['coordinate_domains']))
    sphere_pass = squared <= RHO_SQUARED
    return dict(schema='hepta.b49.exact-saved-active-repair.v1',
                exact_point=point, active_row_indices=list(active), exact_multipliers=multipliers,
                exact_LDL_pivots=pivots, multipliers_nonnegative=all(value >= 0 for value in multipliers),
                rounding=rounding, exact_rows=checks, exact_squared_edit_norm=squared,
                original_rho_squared=RHO_SQUARED, exact_original_sphere_pass=sphere_pass,
                coordinate_domain_pass=domains_pass,
                one_serialization_eligible=checks['all_guarded_rows_pass'] and domains_pass and sphere_pass,
                exact_linear_solve_calls=1, QP_calls=0, fallback_candidates=0,
                original_infeasibility_claimed=False, original_QP_optimality_claimed=False,
                actual_producer_pass_claimed=False, original_acceptance_bounds_changed=False)
