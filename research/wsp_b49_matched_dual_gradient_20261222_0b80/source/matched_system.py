"""Source-only conversion of the one sealed system into two fixed proposals.

The guarded arm changes proposal RHS only; original exact-row acceptance is
unchanged. The numerical guard is derived solely from original parent/domain,
not from the direct solver's active indices, multipliers or repaired candidate.
"""
import math
from fractions import Fraction as F
from body_geometry import exact_beta, RHO_SQUARED

ROWS = 1977
SUPPORT = 1236
DIMENSION = 49
STRICT_MARGIN = F(1, 1 << 40)


def need(condition, code):
    if not condition:
        raise ValueError(code)


def inward_guard(parent,work,budget):
    need(len(parent)==DIMENSION and all(type(x) is F for x in parent), 'exact parent49 guard')
    errors=[]
    for value in parent:
        budget();bound=work.add(abs(value),F(1))
        errors.append(work.add(work.mul(F(1,1<<53),bound),F(1,1<<1075)))
    error=work.sum(errors);guard=work.mul(F(2),error)
    return guard,error,errors


def build_frozen_arms(system, parent_raw, np, work, budget):
    budget()
    need(system['schema'] == 'hepta.b49-shared-logit-system.v1'
         and system['support_rows'] == SUPPORT
         and system['parameter_dimension'] == DIMENSION
         and system['strict_margin'] == str(STRICT_MARGIN), 'ORIGINAL_SYSTEM_AXIS')
    rows, features = system['inequalities'], system['features']
    need(len(rows) == ROWS and len(features) == SUPPORT, 'COMPLETE_1977_ROWS')
    parent = exact_beta(parent_raw, work)
    need(len(parent) == DIMENSION and 0 < RHO_SQUARED < 1,
         'ORIGINAL_BALL_IS_WITHIN_UNIT_COORDINATE_DISPLACEMENT')
    guard,error,errors = inward_guard(parent,work,budget)
    need(guard > 0, 'POSITIVE_PARENT_DOMAIN_SERIALIZATION_GUARD')
    matrix = np.empty((ROWS, DIMENSION), dtype=np.float64)
    original, guarded = [], []
    rounded = {'original_rhs': 0, 'shared_numeric_guard_rhs': 0}
    for i, row in enumerate(rows):
        budget()
        feature, sign, rhs = row['feature'], row['sign'], row['bound']
        need(type(feature) is int and 0 <= feature < SUPPORT
             and type(sign) is int and sign in (-1, 1) and type(rhs) is F,
             'EXACT_ORIGINAL_COMPACT_ROW')
        phi = features[feature]
        need(len(phi) == DIMENSION and phi[-1] == 1
             and all(type(x) is F and abs(x) <= 1 for x in phi),
             'EXACT_BOUNDED_H48_PLUS_BIAS')
        words = []
        for value in phi:
            word = float(value)
            need(math.isfinite(word) and F.from_float(word) == value,
                 'ORIGINAL_F64_COEFFICIENT_ROUNDTRIP')
            words.append(sign * word)
        matrix[i] = words
        guarded_rhs = work.add(rhs, guard)
        converted = []
        for arm, exact in (('original_rhs', rhs),
                           ('shared_numeric_guard_rhs', guarded_rhs)):
            word = float(exact)
            need(math.isfinite(word) and (exact == 0 or word != 0.0),
                 'FINITE_PROPOSAL_BOUND_WITHOUT_NONZERO_TO_ZERO')
            rounded[arm] += F.from_float(word) != exact
            converted.append(word)
        original.append(converted[0]); guarded.append(converted[1])
    parent_words = np.asarray([float(x) for x in parent], dtype=np.float64)
    need(all(F.from_float(float(x)) == y for x, y in zip(parent_words, parent)),
         'ORIGINAL_PARENT_WORDS')
    return dict(matrix=matrix, parent=parent_words,
        bounds={'original_rhs': np.asarray(original, dtype=np.float64),
                'shared_numeric_guard_rhs': np.asarray(guarded, dtype=np.float64)},
        exact_acceptance_system=system,
        metadata=dict(rows=ROWS, support_rows=SUPPORT, dimension=DIMENSION,
            original_strict_margin=str(STRICT_MARGIN), original_radius_squared=str(RHO_SQUARED),
            guard=str(guard), rounding_error_sum=str(error),
            per_coordinate_error_bounds=[str(x) for x in errors],
            guard_formula='2*sum(2^-53*(abs(parent_j)+1)+2^-1075)',
            guard_scope='parameter serialization only; not a BLAS-forward error bound',
            proposal_rhs_roundings=rounded, exact_acceptance_rhs_unchanged=True,
            original_zero_equalities_not_relaxed=True,
            all_guarded_rows_shifted=True,
            zero_equalities_make_positive_all_row_guard_infeasible=
                bool(system['counts']['zero_equalities']),
            direct_active_indices_read=False, direct_multipliers_read=False,
            repaired_candidate_read=False, hyperparameters_selected_from_data=False))
