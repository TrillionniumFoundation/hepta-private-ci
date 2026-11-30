"""Exact domain extension of the already certified fixed-B outer halfspaces."""
from fractions import Fraction
import math

WIDTH = 49
DIMENSION = 147
FACTOR = Fraction(57, 50)
U = Fraction(1, 1 << 53)
ETA = Fraction(1, 1 << 1074)
ROUNDINGS = 98
DENOMINATOR = 1 - ROUNDINGS * U
GAMMA = ROUNDINGS * U / DENOMINATOR
MAX_FINITE = Fraction.from_float(float.fromhex('0x1.fffffffffffffp+1023'))


def pair(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def sqrt_interval(value, digits=15):
    if not isinstance(value, Fraction) or value < 0:
        raise ValueError('nonnegative exact square required')
    scale = 10**digits
    lower_word = math.isqrt(value.numerator * scale**2 // value.denominator)
    lower, upper = Fraction(lower_word, scale), Fraction(lower_word+1, scale)
    if not lower**2 <= value < upper**2:
        raise ArithmeticError('exact square-root enclosure')
    return {'lower': pair(lower), 'upper': pair(upper),
            'lower_decimal': f'{lower_word//scale}.{lower_word%scale:0{digits}d}',
            'upper_decimal': f'{(lower_word+1)//scale}.{(lower_word+1)%scale:0{digits}d}'}


def certify(q_words, old_lower, old_radius_squared, budget=lambda: None):
    """Conditional on authenticated old A,b,lambda/necessity and the pinned source.

    No old multiplier is reconstructed. Only its already certified L is reused.
    This routine does not authenticate provenance, numerical mode or an actual head.
    """
    if len(q_words) != DIMENSION or any(type(v) is not float or not math.isfinite(v)
                                       for v in q_words):
        raise ValueError('147 finite represented binary64 parent coordinates')
    if not isinstance(old_lower, Fraction) or not isinstance(old_radius_squared, Fraction):
        raise ValueError('exact original certificate fractions required')
    q = []
    for value in q_words:
        budget(); q.append(Fraction.from_float(value))
    radius2 = sum((value*value for value in q), Fraction(0))/4
    coordinate_bound = sum(map(abs,q),Fraction(0))/2
    if radius2 <= 0 or radius2 != old_radius_squared:
        raise ValueError('nonzero original parent radius identity')
    test_radius2 = FACTOR**2 * radius2
    containment = test_radius2 <= coordinate_bound**2
    # The source has |H_i|<=1, so these dominate every original state-specific
    # product-magnitude and error bound, over the WHOLE original coordinate box.
    guards = []
    for row in range(3):
        budget()
        row_l1 = sum(map(abs,q[row*WIDTH:(row+1)*WIDTH]),Fraction(0))
        total_bound = row_l1 + coordinate_bound*WIDTH
        error = GAMMA*total_bound + ROUNDINGS*ETA/DENOMINATOR
        guards.append({'parent_row_l1':pair(row_l1),'total_bound':pair(total_bound),
            'rounding_error_bound':pair(error),
            'intermediates_finite':total_bound+error < MAX_FINITE})
    finite = all(row['intermediates_finite'] for row in guards)
    margin = 2*old_lower - test_radius2
    excluded = containment and finite and margin > 0
    # The same proof works for every smaller radius than sqrt(2L), without
    # testing more factors, provided that entire limiting ball is inside the box.
    critical_containment = old_lower > 0 and 2*old_lower <= coordinate_bound**2
    corollary = excluded and critical_containment
    return {
        'schema':'hepta.fixed-B-expanded-radius.exact-component.v1',
        'status':'FIXED_FACTOR_EXCLUDED' if excluded else 'NO_UPGRADE',
        'fixed_factor':pair(FACTOR),
        'original_radius_squared':pair(radius2),
        'original_coordinate_bound':pair(coordinate_bound),
        'original_coordinate_bound_squared':pair(coordinate_bound**2),
        'test_radius_squared':pair(test_radius2),
        'test_ball_inside_original_coordinate_envelope':containment,
        'all_hidden_rows_uniform_finite_guard':finite,
        'finite_guards':guards,
        'error_constants':{'roundings':ROUNDINGS,'u':pair(U),'eta':pair(ETA),
                           'gamma':pair(GAMMA)},
        'reused_dual_lower':pair(old_lower),
        'twice_lower_minus_test_radius_squared':pair(margin),
        'test_ball_excluded':excluded,
        'original_outer_rhs_valid_without_changing_words':containment and finite,
        'critical_ball_inside_original_coordinate_envelope':critical_containment,
        'all_radii_below_sqrt_2L_excluded':corollary,
        'source_family_necessary_radius_ratio':sqrt_interval(2*old_lower/radius2) if corollary else None,
        'source_family_necessary_radius':sqrt_interval(2*old_lower) if corollary else None,
        'feasibility_at_critical_or_larger_radius':False,
        'conditional_on_original_source_and_necessity_certificate':True,
        'source_authenticated':False,'numeric_profile_authenticated':False,
        'actual_head_validated':False,'production_authority':False,
        'new_dual_evaluations':0,'new_numeric_optimizer_calls':0,'new_graph_DPs':0,
        'model_forwards':0,'new_candidates':0,'radius_factor_search':False}
