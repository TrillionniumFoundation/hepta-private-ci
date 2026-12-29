"""Reuse the frozen exact Gram QP; do not implement a second QP."""
from fractions import Fraction as F
from bounded_rational import Trace, Work, matrix, vector, rational, require_psd
from feasible_direction import solve_gram

LABELS = ('H_T', 'H_I', 'H_A', 'H_V')


def j_priority(gram, quality_lower, *, retain):
    trace = Trace(retain)
    trace.emit('five_quality.request', {'gram': gram, 'quality_lower': quality_lower})
    try:
        # The inherited call validates exact types/PSD/bit limits and retains
        # every examined face, the complete return and every failure itself.
        old = solve_gram(gram, quality_lower, LABELS, retain=retain)
        value = {'original_solver_return': old,
            'objective': 'maximize J_slope minus one_half metric_norm_squared',
            'fixed_four_quality_rows': LABELS,
            'coefficients': old.get('lift_coefficients'),
            'strict_J_slope': old.get('strict_objective_slope', False),
            'zero_lower_cone_identity_only': all(x == 0 for x in quality_lower),
            'actual_gradient_binding_verified': False, 'hard_ascent_claimed': False}
        trace.emit('five_quality.return', value)
        return value
    except Exception as exc:
        trace.emit('five_quality.failure', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def minimum_norm_margins(gram, margins, radius_squared, *, retain):
    """Minimize ||d||^2/2 for J/H lower margins, then test an exact norm cap.

    The inherited solver receives a zero center followed by H_T,H_I,H_A,H_V,J.
    Its zero objective column is explicit. It is not the original J column.
    """
    trace, work = Trace(retain), Work()
    trace.emit('five_margins.request', {'gram': gram, 'margins': margins,
                                      'radius_squared': radius_squared})
    try:
        g = matrix(gram, 5); require_psd(g, work)
        b = vector(margins, 5); cap = rational(radius_squared)
        if b[0] <= 0 or cap < 0:
            raise ValueError('Explicit positive J margin and nonnegative squared radius')
        order = (1, 2, 3, 4, 0)
        augmented = ((F(0),) * 6,) + tuple((F(0),) + tuple(g[i][j] for j in order)
                                         for i in order)
        trace.emit('five_margins.augmented', {'gram': augmented,
            'rhs': tuple(b[i] for i in order), 'labels': LABELS + ('J_margin',),
            'center_gradient_is_zero': True})
        old = solve_gram(augmented, tuple(b[i] for i in order),
                         LABELS + ('J_margin',), retain=retain)
        if old.get('face') is None:
            value = {'status': 'HOLD_NO_KKT_FACE', 'original_solver_return': old,
                'infeasibility_claimed': False, 'farkas_witness_required': True}
        else:
            multipliers = old['face']['multipliers']
            coeff = (multipliers[4],) + multipliers[:4]
            slopes = tuple(work.dot(row, coeff) for row in g)
            norm2 = work.dot(coeff, slopes)
            if norm2 != old['face']['metric_norm_squared'] or any(s < t for s,t in zip(slopes,b)):
                raise ArithmeticError('Lift/reordering and all original margin rows')
            feasible = norm2 <= cap
            value = {'status': 'MARGINS_FEASIBLE_WITHIN_RADIUS' if feasible
                     else 'NO_MARGIN_FEASIBLE_VECTOR_WITHIN_RADIUS',
                'coefficients': coeff, 'slopes': slopes, 'norm_squared': norm2,
                'radius_squared': cap, 'within_radius': feasible,
                'original_solver_return': old,
                'scope': 'global optimum of the finite linearized minimum-norm problem',
                'nonlinear_or_hard_objective_optimality_claimed': False}
        trace.emit('five_margins.return', value)
        return value
    except Exception as exc:
        trace.emit('five_margins.failure', {'type': type(exc).__name__, 'message': str(exc)})
        raise
