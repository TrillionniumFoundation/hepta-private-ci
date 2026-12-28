"""Exact <=5-column convex hull and Farkas search. No model gradients are made."""
from fractions import Fraction as F
from itertools import combinations
from bounded_rational import Trace, Work, matrix, vector, require_psd, solve_nonsingular


def _domain(gram, work):
    if type(gram) is not tuple or not 1 <= len(gram) <= 5:
        raise ValueError('One to five exact columns')
    g = matrix(gram, len(gram))
    require_psd(g, work)
    return g


def _face(g, support, work):
    n, k = len(g), len(support)
    system = tuple(tuple(g[i][j] for j in support) + (F(-1),) for i in support)
    system += (tuple(F(1) for _ in support) + (F(0),),)
    solved = solve_nonsingular(system, (F(0),) * k + (F(1),), work)
    if solved is None:
        return {'support': support, 'status': 'SINGULAR_AFFINE_FACE', 'accepted': False}
    alpha = [F(0)] * n
    for i, x in zip(support, solved[:-1]):
        alpha[i] = x
    alpha = tuple(alpha)
    slopes = tuple(work.dot(row, alpha) for row in g)
    norm2 = work.dot(alpha, slopes)
    mass = work.dot(alpha, (F(1),) * n)
    conditions = {'simplex': mass == 1 and all(x >= 0 for x in alpha),
        'nonnegative_norm': norm2 >= 0,
        'affine_energy': solved[-1] == norm2,
        'global_supporting_plane': all(x >= norm2 for x in slopes),
        'complementarity': all(work.mul(a, work.sub(s, norm2)) == 0
                               for a, s in zip(alpha, slopes))}
    return {'support': support, 'status': 'KKT' if all(conditions.values()) else 'REJECTED_FACE',
        'alpha': alpha, 'slopes': slopes, 'norm_squared': norm2,
        'affine_multiplier': solved[-1], 'conditions': conditions,
        'accepted': all(conditions.values())}


def minimum_norm_hull(gram, *, retain):
    trace, work = Trace(retain), Work()
    trace.emit('five_hull.request', {'gram': gram})
    try:
        g = _domain(gram, work)
        trace.emit('five_hull.domain', {'columns': len(g), 'exact_psd': True,
            'actual_gradient_binding_verified': False})
        accepted, tested = None, 0
        for size in range(1, len(g) + 1):
            for support in combinations(range(len(g)), size):
                tested += 1
                face = _face(g, support, work)
                trace.emit('five_hull.face', face)
                if face['accepted']:
                    if accepted is None:
                        accepted = face
                    elif face['norm_squared'] != accepted['norm_squared']:
                        raise ArithmeticError('All exact projection witnesses have the same value')
        if accepted is None:
            raise ArithmeticError('No projection witness; never label this infeasibility')
        value = {'status': 'COMMON_STRICT_ASCENT' if accepted['norm_squared'] > 0
                 else 'NO_COMMON_STRICT_FIRST_ORDER_ASCENT',
            'coefficients': accepted['alpha'], 'slopes': accepted['slopes'],
            'norm_squared': accepted['norm_squared'], 'selected_face': accepted,
            'tested_faces': tested, 'arithmetic_operations': work.operations,
            'scope': 'only the supplied exact conditional-column Gram matrix',
            'hard_endpoint_improvement_claimed': False}
        trace.emit('five_hull.return', value)
        return value
    except Exception as exc:
        trace.emit('five_hull.failure', {'type': type(exc).__name__, 'message': str(exc),
            'arithmetic_operations': work.operations, 'infeasibility_claimed': False})
        raise


def find_farkas(gram, rhs, *, retain):
    """Find z>=0, sum z=1, z^T G z=0, z^T rhs>0; at most31 supports."""
    trace, work = Trace(retain), Work()
    trace.emit('five_farkas.request', {'gram': gram, 'rhs': rhs})
    try:
        g = _domain(gram, work); b = vector(rhs, len(g))
        trace.emit('five_farkas.domain', {'rows': len(g), 'exact_psd': True})
        witness, tested = None, 0
        for size in range(1, len(g) + 1):
            for support in combinations(range(len(g)), size):
                tested += 1; face = _face(g, support, work)
                contradiction = work.dot(face['alpha'], b) if 'alpha' in face else None
                candidate = (face['accepted'] and face['norm_squared'] == 0
                             and contradiction > 0)
                record = {'face': face, 'rhs_contradiction': contradiction,
                          'farkas_witness': candidate}
                trace.emit('five_farkas.face', record)
                if candidate and witness is None:
                    witness = {'coefficients': face['alpha'],
                        'weighted_normal_norm_squared': face['norm_squared'],
                        'rhs_contradiction': contradiction}
        value = {'status': 'LINEAR_SYSTEM_INFEASIBLE' if witness is not None
                 else 'NO_POSITIVE_FARKAS_WITNESS_FOUND', 'witness': witness,
            'tested_faces': tested, 'arithmetic_operations': work.operations,
            'no_witness_is_not_a_nonlinear_feasibility_claim': True,
            'scope': 'the supplied linear inequalities only'}
        trace.emit('five_farkas.return', value)
        return value
    except Exception as exc:
        trace.emit('five_farkas.failure', {'type': type(exc).__name__, 'message': str(exc),
            'arithmetic_operations': work.operations, 'infeasibility_claimed': False})
        raise
