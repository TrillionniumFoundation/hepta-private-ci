"""Rigorous finite hard-payoff relaxation, using rational interval arithmetic.

The law is the exact real interpretation of each retained F64 innovation p
and its exact complement 1-p. It is not the old rounded-log-word law. The
policy class permits independent floored-simplex choices at every context
and node; it contains the ideal real-arithmetic shared actor72 class.

This module reads no model, target or cache and makes no adoption decision.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
import argparse
import json
from pathlib import Path
import struct

SCHEMA = 'ndu.hard-payoff.finite-relaxation.v1'
BITS = 96
GRID = 1 << BITS
FLOOR = F(1, 16)
ETA = F(4)
PATHS = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1)) + tuple(
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1)
    for b in (1, 2) for t in (-1, 1))
ACTIVE = tuple(p for p in PATHS if len(p) < 2)
INNOVATIONS = tuple((p, a) for p in ACTIVE for a in (1, 2))


def rational(x, label='rational input'):
    if type(x) is not F or max(x.numerator.bit_length(), x.denominator.bit_length()) > 4096:
        raise TypeError(label + ' must be a bounded exact Fraction')
    return x


def down(x):
    return F((x.numerator * GRID) // x.denominator, GRID)


def up(x):
    return F(-((-x.numerator * GRID) // x.denominator), GRID)


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F or self.lo > self.hi:
            raise ValueError('Ordered rational interval')

    def as_json(self):
        return {'lower': encode_q(self.lo), 'upper': encode_q(self.hi),
                'lower_float_display_only': float(self.lo),
                'upper_float_display_only': float(self.hi),
                'width_float_display_only': float(self.hi - self.lo)}


def enclosing(lo, hi):
    return Interval(down(lo), up(hi))


def add(*values):
    return enclosing(sum((v.lo for v in values), F(0)), sum((v.hi for v in values), F(0)))


def scale(value, coefficient):
    if coefficient >= 0:
        return enclosing(coefficient * value.lo, coefficient * value.hi)
    return enclosing(coefficient * value.hi, coefficient * value.lo)


@lru_cache(maxsize=2048)
def exp_bounds(x):
    """Enclose exp(x), |x|<=16, with an exact positive Taylor tail bound."""
    rational(x)
    if abs(x) > 16:
        raise ValueError('Fixed exponential range [-16,16]')
    if x == 0:
        return Interval(F(1), F(1))
    negative = x < 0
    t = abs(x)
    squares = 0
    while t > F(1, 8):
        t /= 2
        squares += 1
    term = F(1)
    partial = F(1)
    for k in range(1, 33):
        term *= t / k
        partial += term
    next_term = term * t / 33
    tail = next_term / (1 - t / 34)
    value = enclosing(partial, partial + tail)
    for _ in range(squares):
        value = enclosing(value.lo * value.lo, value.hi * value.hi)
    if negative:
        value = enclosing(1 / value.hi, 1 / value.lo)
    if value.lo <= 0:
        raise ArithmeticError('Positive exponential lower endpoint')
    return value


@lru_cache(maxsize=2048)
def _log_one_two(x):
    if not 1 <= x <= 2:
        raise ValueError('Logarithm reduced domain [1,2]')
    if x == 1:
        return Interval(F(0), F(0))
    y = (x - 1) / (x + 1)
    power = y
    partial = F(0)
    for k in range(96):
        partial += power / (2 * k + 1)
        power *= y * y
    tail = 2 * power / (193 * (1 - y * y))
    return enclosing(2 * partial, 2 * partial + tail)


def log_bounds(x):
    """Enclose a positive rational logarithm; no platform log is called."""
    rational(x)
    if x <= 0:
        raise ValueError('Strictly positive logarithm argument')
    reduced, shift = x, 0
    while reduced > 2:
        reduced /= 2
        shift += 1
        if shift > 128:
            raise ValueError('Fixed logarithm reduction cap')
    while reduced < 1:
        reduced *= 2
        shift -= 1
        if shift < -128:
            raise ValueError('Fixed logarithm reduction cap')
    return add(_log_one_two(reduced), scale(_log_one_two(F(2)), F(shift)))


def validate_law(plus):
    if type(plus) is not dict or set(plus) != set(INNOVATIONS):
        raise ValueError('Complete five active nodes times two innovation laws')
    for p in plus.values():
        rational(p, 'innovation p')
        if not 0 <= p <= 1:
            raise ValueError('Innovation probability in [0,1]')


def relaxed_row(moments, plus, *, floor=FLOOR):
    """Backward induction for an independent floored policy at each node.

    M_s already contains the complete path cost of stopping at s. No edge
    cost is added again here. Internal innovation weights sum to exactly 1.
    """
    rational(floor, 'action floor')
    if not 0 <= floor <= F(1, 3):
        raise ValueError('Three-action floor requires 0<=floor<=1/3')
    if type(moments) is not dict or set(moments) != set(PATHS):
        raise ValueError('Exactly 21 complete stopping moments')
    if any(type(v) is not Interval or v.lo <= 0 for v in moments.values()):
        raise ValueError('Positive terminal moment intervals')
    validate_law(plus)
    values, rows = {}, {}
    residual = 1 - 3 * floor
    for path in reversed(PATHS):
        if len(path) == 2:
            values[path] = moments[path]
            rows[path] = {'forced_emit': True, 'value': values[path].as_json()}
            continue
        q = [moments[path]]
        for action in (1, 2):
            p = plus[path, action]
            q.append(add(scale(values[path + ((action, -1),)], 1-p),
                         scale(values[path + ((action, 1),)], p)))
        least = Interval(min(v.lo for v in q), min(v.hi for v in q))
        values[path] = add(scale(add(*q), floor), scale(least, residual))
        chosen = min(range(3), key=lambda a: (q[a].hi, a))
        unique = all(q[chosen].hi < q[a].lo for a in range(3) if a != chosen)
        policy = [floor + (residual if a == chosen else 0) for a in range(3)]
        rows[path] = {'forced_emit': False, 'action_moments': [v.as_json() for v in q],
                      'value': values[path].as_json(), 'upper_witness_action': chosen,
                      'unique_minimizer_proved': unique,
                      'relaxed_vertex_policy': [encode_q(p) for p in policy]}
    return values[()], rows


def exact_payoff_row(net, plus, static_net, extra_fee):
    if type(net) is not dict or set(net) != set(PATHS):
        raise ValueError('Complete exact net payoff table')
    rational(static_net, 'static net payoff')
    rational(extra_fee, 'one root fee')
    if not 0 <= extra_fee <= 1:
        raise ValueError('Nonnegative bounded root fee')
    for value in net.values():
        rational(value, 'exact saved net payoff')
        if not -2 <= value <= 1:
            raise ValueError('Declared hard reward range')
    if not -2 <= static_net <= 1:
        raise ValueError('Declared static reward range')
    dynamic = {path: exp_bounds(-ETA * (value-extra_fee)) for path, value in net.items()}
    static = exp_bounds(-ETA * (static_net-extra_fee))
    value, nodes = relaxed_row(dynamic, plus)
    return {'dynamic_moment': value, 'static_moment': static, 'nodes': nodes}


def compare_two_rows(rows):
    if type(rows) is not list or len(rows) != 2:
        raise ValueError('This profile has exactly two equally weighted retained contexts')
    solved = [exact_payoff_row(**row) for row in rows]
    dynamic = scale(add(*(row['dynamic_moment'] for row in solved)), F(1, 2))
    static = scale(add(*(row['static_moment'] for row in solved)), F(1, 2))
    gap = enclosing(log_bounds(static.lo / dynamic.hi).lo / ETA,
                    log_bounds(static.hi / dynamic.lo).hi / ETA)
    if gap.hi < 0:
        conclusion = 'all_ideal_actor72_policies_strictly_worse_than_same_owner_static'
    elif gap.lo > 0:
        conclusion = 'relaxed_nodewise_policy_can_improve_shared_actor_reachability_unproved'
    else:
        conclusion = 'comparison_not_separated_by_fixed_interval_precision'
    return {'schema': SCHEMA, 'precision_bits': BITS,
            'law': 'exact retained F64 p with exact complement 1-p; normalized real floored simplex',
            'eta': encode_q(ETA), 'floor': encode_q(FLOOR),
            'context_prior': [encode_q(F(1, 2)), encode_q(F(1, 2))],
            'relaxed_dynamic_moment': dynamic.as_json(), 'same_owner_static_moment': static.as_json(),
            'relaxed_CE_minus_static_CE': gap.as_json(), 'conclusion': conclusion,
            'rows': [{'dynamic_moment': row['dynamic_moment'].as_json(),
                      'static_moment': row['static_moment'].as_json(),
                      'nodes': [{'path': [list(x) for x in path], **row['nodes'][path]} for path in PATHS]}
                     for row in solved],
            'new_model_target_native_codec_or_gradient_calls': 0,
            'new_training_or_adoption': False, 'general_recursive_NDU_bound_claimed': False,
            'IEEE_logword_policy_law_bound_claimed': False,
            'shared_bounded_actor_attainment_claimed': False,
            'unseen_or_population_gain_claimed': False}


def encode_q(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def decode_q(x):
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        raise ValueError('Exact rational object')
    for value in x.values():
        if type(value) is not str or len(value) > 1235:
            raise ValueError('Bounded decimal integer text')
    return rational(F(int(x['numerator']), int(x['denominator'])))


def decode_path(x):
    if type(x) is not list or len(x) > 2:
        raise ValueError('Bounded path list')
    for pair in x:
        if (type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int
                or type(pair[1]) is not int or pair[0] not in (1, 2) or pair[1] not in (-1, 1)):
            raise ValueError('Exact action and sign pair')
    return tuple(tuple(pair) for pair in x)


def decode_input(value):
    if (type(value) is not dict or value.get('schema') != SCHEMA + ':input'
            or type(value.get('rows')) is not list or len(value['rows']) != 2
            or value.get('source_kind') not in ('synthetic_verification', 'admitted_actual_hard_generation')):
        raise ValueError('Explicit two-context source declaration')
    rows = []
    for row in value['rows']:
        net, plus = {}, {}
        for item in row['terminals']:
            path = decode_path(item['path'])
            if path in net:
                raise ValueError('No duplicate terminal')
            net[path] = decode_q(item['external_net_reward'])
        for item in row['innovations']:
            path, action = decode_path(item['path']), item['action']
            raw = item['probability_plus_f64_be']
            if (type(action) is not int or action not in (1, 2)
                    or type(raw) is not str or len(raw) != 16):
                raise ValueError('F64 innovation record')
            key = path, action
            if key in plus:
                raise ValueError('No duplicate innovation')
            p = struct.unpack('>d', bytes.fromhex(raw))[0]
            plus[key] = F.from_float(p)
        rows.append({'net': net, 'plus': plus, 'static_net': decode_q(row['static_external_net_reward']),
                     'extra_fee': decode_q(row['extra_root_fee_exact'])})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    if len(raw) > 262144:
        raise ValueError('Bounded complete input table')
    value = json.loads(raw)
    result = compare_two_rows(decode_input(value))
    result['source_kind'] = value['source_kind']
    result['provenance'] = value.get('provenance')
    result['provenance_is_not_independently_authenticated_by_this_math_module'] = True
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'schema': SCHEMA, 'conclusion': result['conclusion'],
                      'gap': result['relaxed_CE_minus_static_CE']}))


if __name__ == '__main__':
    main()
