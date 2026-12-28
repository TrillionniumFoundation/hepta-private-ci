"""Sufficient exact cell margins; supplied radii need independent validation.

The numeric input is the ACTUAL pre-rounding binary64 word. This does not
silently replace the implemented add/multiply by an ideal real expression.
No target, reward, codec, model or existing gate is invoked.
"""
from fractions import Fraction
from interval_split import f64, fraction, checked, saved


def text_ascii94(logit_words, perturbation_radius):
    if type(logit_words) not in (tuple, list) or len(logit_words) != 94:
        raise ValueError('The complete fixed ASCII33..126 logit support')
    radius = fraction(perturbation_radius)
    if radius < 0:
        raise ValueError('Nonnegative common infinity-norm radius')
    values = tuple(f64(x) for x in logit_words)
    maximum = max(values)
    winner = values.index(maximum)
    runner_up = max(v for i, v in enumerate(values) if i != winner)
    gap = checked(maximum - runner_up)
    return {'schema': 'ndu.codec-cell.ascii94.margin.v1',
        'winner_ascii': 33 + winner, 'first_index_tie_rule': True,
        'gap': saved(gap), 'supplied_radius': saved(radius),
        'strict_unique_cell_certified_if_radius_valid': gap > 2 * radius,
        'radius_origin_checked_here': False, 'target_accesses': 0,
        'endpoint_equality_used_as_neighborhood_proof': False}


def numeric_pre_round(pre_round_word, perturbation_radius):
    x, radius = f64(pre_round_word), fraction(perturbation_radius)
    if radius < 0 or not -32768 <= x <= 32768:
        raise ValueError('Bounded original quantizer coordinate and nonnegative radius')
    lower = x.numerator // x.denominator
    part = x - lower
    rounded = lower if part < Fraction(1, 2) else lower + 1
    if part == Fraction(1, 2):
        rounded = lower if lower % 2 == 0 else lower + 1
    distance = checked(abs(x - (Fraction(lower) + Fraction(1, 2))))
    return {'schema': 'ndu.codec-cell.pre-round.margin.v1',
        'actual_pre_round_f64_le': pre_round_word, 'ties_to_even_integer': rounded,
        'distance_to_nearest_half_integer': saved(distance),
        'supplied_actual_pre_round_radius': saved(radius),
        'strict_open_cell_certified_if_radius_valid': distance > radius,
        'radius_origin_checked_here': False, 'ideal_multiply_error_assumed_zero': False,
        'target_accesses': 0, 'endpoint_equality_used_as_neighborhood_proof': False}
