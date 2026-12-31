"""Endpoint certificate for actual serialized models and actual native logits."""
from fractions import Fraction as F
from head_math import lift_bits, moments, BETA, PRECISION
from body_menu import PAYOFF, WEIGHTS, COST, DELTA


def evaluate_case(record, work):
    if BETA != F(1, 8) or PRECISION != 128 or COST != 0 or DELTA != 1:
        raise ValueError('fixed objective/clock/fee changed')
    if work.get('endpoint_case_attempts', 0) >= 54:
        raise ValueError('fixed endpoint law count exceeded')
    work['endpoint_case_attempts'] = work.get('endpoint_case_attempts', 0) + 1
    logits = [lift_bits(w) for w in record['logits_bits']]
    result = moments(logits, PAYOFF, False, work)
    lo, hi = result['risk_interval']
    width_cap = F(5, 32 * (1 << 128))
    if lo > hi or hi - lo > width_cap:
        raise ArithmeticError('exact endpoint interval width invariant')
    return {'case_id': record['case_id'], 'native_logits_bits': record['logits_bits'],
            'moments': result, 'value_interval': [lo, hi], 'width_cap': width_cap,
            'target': 'exact-real lift of actual native logits; not downstream floating evaluation'}


def aggregate(cases):
    if len(cases) != 6 or sum(WEIGHTS) != 1 or any(w < 0 for w in WEIGHTS):
        raise ValueError('six fixed nonnegative task weights')
    return [sum(w * row['value_interval'][side] for w, row in zip(WEIGHTS, cases))
            for side in (0, 1)]


def compare(base, candidate):
    left, right = aggregate(base), aggregate(candidate)
    raw = [right[0] - left[1], right[1] - left[0]]
    same = all([lift_bits(w) for w in a['native_logits_bits']] ==
               [lift_bits(w) for w in b['native_logits_bits']]
               for a, b in zip(base, candidate))
    if same:
        gain, status = [F(0), F(0)], 'EXACT_SAME_LOGITS_ZERO'
    else:
        gain = raw
        status = ('CERTIFIED_POSITIVE_ENDPOINT' if gain[0] > 0 else
                  'CERTIFIED_NEGATIVE_ENDPOINT' if gain[1] < 0 else
                  'EXACT_ZERO_INTERVAL' if gain == [0, 0] else 'UNRESOLVED')
    if raw[0] > raw[1] or raw[1] - raw[0] > F(5, 16 * (1 << 128)):
        raise ArithmeticError('fixed gain interval width')
    if same and not raw[0] <= 0 <= raw[1]:
        raise ArithmeticError('identical logits contradict interval')
    return {'status': status, 'baseline_value_interval': left, 'candidate_value_interval': right,
            'raw_subtracted_gain_interval': raw, 'gain_interval': gain,
            'identical_lifted_logits': same, 'eligible': gain[0] > 0,
            'adopted': False, 'same_target': True, 'whole_segment_or_global_claim': False}


def recommendation(rows):
    if len(rows) != 8 or any(row.get('status') != 'EVALUATED' for row in rows):
        return {'candidate_index': None, 'reason': 'incomplete or rejected fixed menu', 'adopted': False}
    eligible = [row for row in rows if row['comparison']['eligible']]
    if not eligible:
        return {'candidate_index': None, 'reason': 'no strict positive endpoint lower bound', 'adopted': False}
    chosen = max(eligible, key=lambda row: (row['comparison']['gain_interval'][0], -row['index']))
    return {'candidate_index': chosen['index'], 'reason': 'maximum certified lower bound; lowest index tie',
            'certified_gain_interval': chosen['comparison']['gain_interval'], 'adopted': False}
