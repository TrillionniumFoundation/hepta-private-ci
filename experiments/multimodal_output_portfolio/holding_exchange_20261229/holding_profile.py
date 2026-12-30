"""A distinct integer fee profile; no model, native or execution authority."""
from fractions import Fraction as F

from exchange_core import integer, nonnegative, rational


MARGIN_TICKS = 256
EXPECTED_SOURCE_SHA = 'e54b7f4e8a6ec0642e66e32b5399935c532369eaa83581d8a14b6c65fb20b838'
EXPECTED_GRAPH_COUNTS = {1_000_000: (248, 521), 1_300_000: (971, 2000),
                         1_610_000: (2187, 5584)}


def ceil_fraction(value):
    value = rational(value)
    return -((-value.numerator) // value.denominator)


def margin_requirement(delta, rho, loss_upper, horizon, scale, margin):
    delta, rho = rational(delta), rational(rho)
    if delta <= 0 or rho <= 0:
        raise ValueError('positive delta and rho are required')
    loss_upper = nonnegative(loss_upper, 'control loss upper bound')
    integer(horizon, 2, 40, 'horizon')
    integer(scale, 1, 10_000_000_000, 'ticks per CU')
    integer(margin, 1, 1_000_000, 'margin ticks')
    threshold = scale * loss_upper * (1 + delta*rho)**horizon
    if not margin > threshold:
        raise ValueError('margin does not strictly cover the declared control loss')
    return threshold


def phase_weight(cost_ticks, delta, rho, margin=MARGIN_TICKS):
    integer(cost_ticks, 0, 40_000_000_000, 'action ticks')
    integer(margin, 1, 1_000_000, 'margin ticks')
    delta, rho = rational(delta), rational(rho)
    if delta <= 0 or rho <= 0:
        raise ValueError('positive delta and rho are required')
    return ceil_fraction(delta*rho*cost_ticks) + margin


def compile_profile(metadata):
    if metadata['source']['sha256'] != EXPECTED_SOURCE_SHA:
        raise ValueError('different source contract')
    m = metadata['constants']
    if (m['KINDS'], m['MAX_PROGRESS'], m['HORIZON'], m['TICKS_PER_CU']) != (
            ['text', 'image', 'speech'], [32, 2, 2], 36, 10_000_000_000):
        raise ValueError('different declared phase structure')
    parameters = {key: rational(value) for key, value in m['PROFILE'].items()}
    expected = dict(delta=1.0, rho=0.02, lambda_=0.005, beta=0.1, bound=4.0, reward_bound=0.02)
    if parameters != {key: rational(value) for key, value in expected.items()}:
        raise ValueError('different scalar profile')
    loss_upper = rational(m['POLICY_GAP_CU'])
    if loss_upper != rational(1e-8):
        raise ValueError('different deployed control loss gate')
    threshold = margin_requirement(parameters['delta'], parameters['rho'], loss_upper,
                                   m['HORIZON'], m['TICKS_PER_CU'], MARGIN_TICKS)
    actions, costs, weights = {}, {}, {}
    for kind, maximum in zip(m['KINDS'], m['MAX_PROGRESS']):
        actions[kind], costs[kind], weights[kind] = [], [], []
        for step in range(maximum):
            suffix = ('initialize' if step == 0 else
                      'readout' if kind != 'text' or step % 2 else 'advance')
            name = kind + '.' + suffix
            cost = sum(a*b for a, b in zip(m['NEXT_COST'][name], m['RESOURCE_PRICE_TICKS']))
            actions[kind].append(name)
            costs[kind].append(cost)
            weights[kind].append(phase_weight(cost, parameters['delta'], parameters['rho']))
    initial = sum(sum(row) for row in weights.values())
    maximum_fee = m['DISPATCH_TICKS'] + max(max(row) for row in costs.values()) + initial
    if F(maximum_fee, m['TICKS_PER_CU']) > parameters['reward_bound']:
        raise ValueError('new fee exceeds the unchanged scalar reward domain')
    return dict(parameters=parameters, loss_upper=loss_upper, horizon=m['HORIZON'],
                scale=m['TICKS_PER_CU'], dispatch=m['DISPATCH_TICKS'], actions=actions,
                costs=costs, weights=weights, initial_holding_ticks=initial,
                maximum_fee_ticks=maximum_fee, margin_requirement=threshold,
                margin_ticks=MARGIN_TICKS, kinds=tuple(m['KINDS']))


def holding_ticks(profile, progress):
    if type(progress) is not tuple or len(progress) != len(profile['kinds']):
        raise ValueError('invalid progress tuple')
    total = 0
    for kind, position in zip(profile['kinds'], progress):
        row = profile['weights'][kind]
        integer(position, 0, len(row), 'progress')
        total += sum(row[position:])
    return total


def fee_ticks(profile, progress, action):
    fee = profile['dispatch'] + holding_ticks(profile, progress)
    if action == 'wait':
        return fee
    for kind, position in zip(profile['kinds'], progress):
        if position < len(profile['actions'][kind]) and profile['actions'][kind][position] == action:
            return fee + profile['costs'][kind][position]
    raise ValueError('action is not the next declared phase')
