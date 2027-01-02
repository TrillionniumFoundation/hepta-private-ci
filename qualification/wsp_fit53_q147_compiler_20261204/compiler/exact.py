"""Exact represented-word interval and finite-policy algebra."""
from fractions import Fraction as F
import math
import struct


def words(value):
    raw = bytes.fromhex(value)
    return [F.from_float(x) for x in struct.unpack('<' + 'd' * (len(raw) // 8), raw)]


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def mul(a, b):
    products = [x * y for x in a for y in b]
    return min(products), max(products)


def neg(a):
    return -a[1], -a[0]


def floor_f64(value):
    proposal = float(value)
    if F.from_float(proposal) > value:
        proposal = math.nextafter(proposal, -math.inf)
    assert F.from_float(proposal) <= value
    return proposal


def terminal_winner(row):
    scores = words(row['candidate_scores_f64_le_hex'])
    allowed = [a for a in (0, 4, 5) if row['legal'][a]]
    return max(allowed, key=lambda a: (scores[a], -a))


def q_values(row, values):
    endpoint = words(row['verifier_endpoint_f64_le_hex'])
    call = (2 * endpoint[0] - 1, 2 * endpoint[1] - 1)
    result = {0: (F(0), F(0)), 4: neg(call), 5: call}
    for a in range(1, 4):
        if not row['legal'][a]:
            continue
        total = (F(0), F(0))
        edges = [e for e in row['branches'] if e['action'] == a]
        assert edges
        for edge in edges:
            probability = tuple(words(edge['normalized_probability_f64_le_hex']))
            assert 0 <= probability[0] <= probability[1] <= 1
            fee, = words(edge['fee_f64_le_hex'])
            child = values[edge['next_native_state_index']]
            total = add(total, mul(probability, (child[0] - fee, child[1] - fee)))
        result[a] = total
    return {a: v for a, v in result.items() if row['legal'][a]}


def evaluate(rows, actions):
    assert len(rows) == len(actions)
    for row, action in zip(rows, actions):
        assert isinstance(action, int) and 0 <= action < 6 and row['legal'][action]
        for edge in row['branches']:
            child = edge['next_native_state_index']
            assert 0 <= child < len(rows)
            assert rows[child]['state']['tick'] > row['state']['tick']
    values = [None] * len(rows)
    order = sorted(range(len(rows)), key=lambda i: (rows[i]['state']['tick'], i), reverse=True)
    for i in order:
        values[i] = q_values(rows[i], values)[actions[i]]
    return values


def optimal(rows, restricted):
    values = [None] * len(rows)
    actions = [None] * len(rows)
    order = sorted(range(len(rows)), key=lambda i: (rows[i]['state']['tick'], i), reverse=True)
    for i in order:
        row = rows[i]
        for edge in row['branches']:
            assert rows[edge['next_native_state_index']]['state']['tick'] > row['state']['tick']
        q = q_values(row, values)
        if restricted:
            allowed = {terminal_winner(row)} | {a for a in range(1, 4) if row['legal'][a]}
            q = {a: v for a, v in q.items() if a in allowed}
        actions[i] = max(q, key=lambda a: (q[a][0], -a))
        values[i] = (max(v[0] for v in q.values()), max(v[1] for v in q.values()))
    return actions, values, evaluate(rows, actions)


def corrected_contradiction(matrix, rhs, multipliers, n):
    assert len(matrix) == len(rhs) == len(multipliers)
    assert n > 0
    assert all(isinstance(j, int) and 0 <= j < 2*n for row in matrix for j in row)
    assert all(y >= 0 for y in multipliers)
    s = [F(0)] * (2 * n)
    objective = F(0)
    for row, b, y in zip(matrix, rhs, multipliers):
        if not y:
            continue
        objective -= b * y
        for j, value in row.items():
            s[j] += value * y
    correction = -16 * sum(abs(x) for x in s[:n]) + 16 * sum(min(F(0), x) for x in s[n:])
    return objective + correction, objective, correction, s


def controls():
    checks = []
    def check(name, value):
        assert value, name
        checks.append(name)
    check('signed_interval_product', mul((F(-2), F(3)), (F(-4), F(5))) == (F(-12), F(15)))
    check('negation_order', neg((F(-2), F(3))) == (F(-3), F(2)))
    check('downward_positive', F.from_float(floor_f64(F(1, 10))) <= F(1, 10))
    check('downward_negative', F.from_float(floor_f64(F(-1, 10))) <= F(-1, 10))
    def encoded(values):
        return struct.pack('<' + 'd' * len(values), *values).hex()
    row = {'legal': [True] * 6, 'candidate_scores_f64_le_hex': encoded([0., 3., 2., 1., .4, -.4])}
    check('fixed_terminal_dominance', terminal_winner(row) == 4)
    row['candidate_scores_f64_le_hex'] = encoded([0.] * 6)
    check('lowest_index_terminal_tie', terminal_winner(row) == 0)
    r, _, _, _ = corrected_contradiction([{0:F(1)}, {0:F(-1)}], [F(-1), F(-1)], [F(1,2)] * 2, 1)
    check('infeasible_shared_feature_targets', r == 1)
    r, _, _, _ = corrected_contradiction([{0:F(1)}], [F(-1)], [F(1)], 1)
    check('residual_penalty_prevents_false_proof', r == -15)
    r, _, _, _ = corrected_contradiction([{1:F(-1)}], [F(-1)], [F(1)], 1)
    check('auxiliary_asymmetric_box', r == -15)
    terminal = {'state': {'tick': 1}, 'legal': [True, False, False, False, True, True],
                'candidate_scores_f64_le_hex': encoded([0., 0., 0., 0., -.4, .4]),
                'verifier_endpoint_f64_le_hex': encoded([.75, .75]), 'branches': []}
    initial = {'state': {'tick': 0}, 'legal': [True, True, False, False, True, True],
               'candidate_scores_f64_le_hex': encoded([0., 0., 0., 0., .1, -.1]),
               'verifier_endpoint_f64_le_hex': encoded([.5, .5]),
               'branches': [{'action': 1, 'next_native_state_index': 1,
                             'normalized_probability_f64_le_hex': encoded([1., 1.]),
                             'fee_f64_le_hex': encoded([.125])}]}
    a, bounds, actual = optimal([initial, terminal], True)
    check('constrained_bellman_and_policy', a == [1, 5] and bounds[0] == (F(3,8), F(3,8)) and actual == bounds)
    return checks
