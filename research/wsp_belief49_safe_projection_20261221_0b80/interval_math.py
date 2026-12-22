"""Parent-feasible logit intervals; the real F64 action gate remains mandatory."""
from fractions import Fraction as F
import math


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    need(type(value) is str and len(value) <= 20000, 'bounded advantage text')
    result = F(value)
    need(str(result) == value and max(abs(result.numerator).bit_length(),
         result.denominator.bit_length()) <= 32768, 'canonical bounded advantage')
    return result


def first(q, mask):
    valid = [i for i in range(6) if mask[i]]
    need(bool(valid), 'legal action exists')
    chosen = valid[0]
    for action in valid[1:]:
        if q[action] > q[chosen]:
            chosen = action
    return chosen


def interval(q, parent_logit, mask, advantage_texts, parent_action):
    need(len(q) == len(mask) == len(advantage_texts) == 6 and
         all(type(x) is bool for x in mask) and mask[0], 'six-action axis with legal STOP')
    need(all(type(x) is float and math.isfinite(x) for x in q) and q[0] == 0. and
         -1. <= q[4] <= 1. and -1. <= q[5] <= 1. and
         type(parent_logit) is float and math.isfinite(parent_logit), 'finite original scores/logit')
    need(type(parent_action) is int and 0 <= parent_action < 6 and mask[parent_action] and
         first(q, mask) == parent_action, 'parent original first-index action')
    advantage = []
    for legal, value in zip(mask, advantage_texts):
        need((value is not None) == legal, 'advantage legal mask')
        advantage.append(rational(value) if legal else None)
    need(advantage[parent_action] == 0, 'exact parent anchor advantage')
    fixed = 0
    for action in range(1, 4):
        if mask[action] and q[action] > q[fixed]:
            fixed = action
    score, z0 = q[fixed], F(parent_logit)
    need(score >= 0, 'nonnegative fixed STOP/continuation maximum')
    fixed_safe = advantage[fixed] >= 0
    record = dict(fixed_action=fixed, fixed_score_hex=score.hex(), parent_action=parent_action,
                  parent_logit_hex=parent_logit.hex(), fixed_safe=fixed_safe,
                  lower=None, upper=None, threshold_hex=None, rows=[],
                  parent_center_adjusted=False, locked_parent_terminal_branch=False,
                  actual_machine_sigmoid_safety_proven=False)
    if score >= 1.:
        need(parent_action == fixed and fixed_safe, 'score>=1 fixed action must be parent')
        record['kind'] = 'FIXED_SCORE_AT_LEAST_ONE'
        return record
    threshold = math.log1p(score)-math.log1p(-score)
    need(math.isfinite(threshold) and threshold >= 0, 'finite nonnegative proposal threshold')
    t = F(threshold)
    record['threshold_hex'] = threshold.hex()
    lower = upper = None
    if fixed_safe:
        if mask[4] and advantage[4] < 0:
            lower = min(-t, z0)
            record['parent_center_adjusted'] |= lower != -t
        if mask[5] and advantage[5] < 0:
            upper = max(t, z0)
            record['parent_center_adjusted'] |= upper != t
        record['kind'] = 'SAFE_FIXED_ACTION'
    else:
        need(parent_action in (4, 5), 'unsafe fixed action requires safe terminal parent')
        record['locked_parent_terminal_branch'] = True
        record['kind'] = 'PARENT_TERMINAL_COMPONENT'
        if parent_action == 4:
            upper = max(z0, (z0-t)/2)
            record['parent_center_adjusted'] = z0 >= -t
        else:
            lower = min(z0, (z0+t)/2)
            record['parent_center_adjusted'] = z0 <= t
    need((lower is None or lower <= z0) and (upper is None or z0 <= upper),
         'parent-centered closed interval contains original parent')
    if lower is not None:
        record['lower'] = str(lower)
        record['rows'].append(dict(sign=1, bound=str(lower-z0)))
    if upper is not None:
        record['upper'] = str(upper)
        record['rows'].append(dict(sign=-1, bound=str(z0-upper)))
    for row in record['rows']:
        b = rational(row['bound'])
        need(b <= 0 and b.denominator & (b.denominator-1) == 0, 'parent-feasible dyadic row')
    need(len(record['rows']) <= 2, 'at most two interval halfspaces')
    return record
