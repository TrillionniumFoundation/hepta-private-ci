"""NDU-only exact comparison of implemented endpoint words; report all H.

The optional four quality floors remain enforced in the unchanged older arms.
This new profile accepts only by whole J and the complete common origin gates.
"""
from fractions import Fraction
import math
import struct
import sw_contract as R


def compare(before, after, *, retain):
    import gc_contract as C
    if len(before) != 5 or len(after) != 5 or any(
            type(v) is not float or not math.isfinite(v) for v in tuple(before) + tuple(after)):
        raise ValueError('Five complete finite actual scalar values at both endpoints')
    deltas = tuple(Fraction.from_float(b) - Fraction.from_float(a) for a, b in zip(before, after))
    passed = deltas[0] > 0
    value = {'schema': 'ndu.shared-W.NDU-only-endpoint-decision.v1',
        'decision': 'ACCEPT_IMPLEMENTED_WORD_ENDPOINT' if passed else 'HOLD_ENDPOINT_COMPARISON',
        'columns': R.COLUMNS, 'before_words': tuple(struct.pack('<d', v).hex() for v in before),
        'after_words': tuple(struct.pack('<d', v).hex() for v in after),
        'exact_word_differences': tuple({'numerator': str(d.numerator), 'denominator': str(d.denominator)}
                                       for d in deltas),
        'strict_J_progress': deltas[0] > 0,
        'four_H_floors': tuple(d >= 0 for d in deltas[1:]),
        'quality_floor_reference': 'diagnostic fixed initial baseline only; no quality floor is required',
        'quality_floor_enforced_by_this_profile': False,
        'accepted_by_this_profile': bool(passed),
        'objective_semantics': R.SEMANTICS,
        'underlying_real_value_or_whole_IEEE_error_bound': None,
        'gradient_or_Armijo_acceptance_used': False,
        'full_actual_new_graph_required': True, 'external_model_adopted': False}
    C.keep(retain, 'sw.endpoint.complete_decision', value)
    return value
