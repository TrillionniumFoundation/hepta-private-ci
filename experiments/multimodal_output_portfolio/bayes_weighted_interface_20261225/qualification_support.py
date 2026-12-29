"""Prospectively fixed finite inputs; no dataset or realized hidden target."""
import copy
from fractions import Fraction
from joint_forward import evaluate
from joint_types import ConditionalTerminal, EVENTS, JointLaw, from_logits


def fixture():
    targets, outputs = ('target0', 'target1', 'target2'), ('emit0', 'emit1', 'emit2')
    reward = (((.15, .35, .25), (.65, .20, .45), (.30, .50, .10)),
              ((.55, .75, .60), (.80, .45, .70), (.40, .65, .85)))
    return {'target_ids': targets, 'mode': 'softmax',
            'joint_logits': ((.2, -.4), (-.3, .5), (.1, -.2)),
            'mask': ((True, True),)*3,
            'children': tuple({'event_id': e, 'target_ids': targets, 'output_ids': outputs,
                              'logits': ((.2, -.1, .3), (-.2, .4, .1))[j],
                              'rewards': reward[j], 'future_fee': (.015, .025)[j]}
                             for j, e in enumerate(EVENTS)),
            'preference_features': (.2, -.3, .1, .25, -.2, .05, .15, -.1),
            'current_fee': .04}


def call(case):
    if case['mode'] == 'softmax':
        law = from_logits(case['target_ids'], case['joint_logits'], case['mask'])
    else:
        law = JointLaw(case['target_ids'], case['masses'])
    children = tuple(None if c is None else ConditionalTerminal(**c) for c in case['children'])
    return evaluate(law, children, case['preference_features'], case['current_fee'])


def mass_case(case, law):
    result = copy.deepcopy(case)
    result['mode'], result['masses'] = 'probabilities', law.masses
    return result


def changed(case, path, amount):
    """Pure structure editing used only inside the once-frozen qualification."""
    if not path:
        return case+amount
    key, rest = path[0], path[1:]
    if isinstance(case, dict):
        result = dict(case)
        result[key] = changed(case[key], rest, amount)
        return result
    result = list(case)
    result[key] = changed(case[key], rest, amount)
    return tuple(result)


def mass_direction(first, last, count=3):
    result = [[Fraction(0), Fraction(0)] for _ in range(count)]
    result[first//2][first % 2] = Fraction(1)
    result[last//2][last % 2] = Fraction(-1)
    return tuple(tuple(row) for row in result)


def public_snapshot(value):
    if isinstance(value, Fraction):
        return {'fraction': str(value)}
    if isinstance(value, dict):
        return {k: public_snapshot(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [public_snapshot(v) for v in value]
    return value
