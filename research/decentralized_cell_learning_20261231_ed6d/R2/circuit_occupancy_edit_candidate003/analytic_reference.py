"""Independent closed formulas for the frozen finite SMDP control cases.

No primary solver, Gauss-Jordan, LP enumeration, or primary result is imported.
Only the frozen two-state and deterministic return-cycle families are covered.
The driver imports this module after all primary case records are sealed.
"""
from collections import Counter
from fractions import Fraction as F
import re
import time


class ReferenceFailure(Exception):
    pass


class ReferenceWork:
    def __init__(self, limit=250000, deadline=None):
        self.limit = limit
        self.deadline = time.monotonic() + 5 if deadline is None else deadline
        self.attempted = 0
        self.completed = 0
        self.counts = Counter()

    def begin(self, name):
        self.attempted += 1
        if self.attempted > self.limit:
            raise ReferenceFailure('reference work limit')
        if time.monotonic() >= self.deadline:
            raise ReferenceFailure('original reference deadline')
        return name

    def end(self, name, value):
        self.completed += 1
        self.counts[name] += 1
        if isinstance(value, F) and max(value.numerator.bit_length(),
                                        value.denominator.bit_length()) > 4096:
            raise ReferenceFailure('reference rational-size limit')
        return value

    def tick(self, name):
        return self.end(self.begin(name), None)

    def q(self, value):
        name = self.begin('input_rational')
        if not isinstance(value, str) or len(value) > 160 or re.fullmatch(
            r'-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?', value
        ) is None:
            raise ReferenceFailure('noncanonical reference input')
        result = F(value)
        if str(result) != value:
            raise ReferenceFailure('noncanonical reference rational')
        return self.end(name, result)

    def add(self, a, b):
        return self.end(self.begin('add'), a + b)

    def sub(self, a, b):
        return self.end(self.begin('subtract'), a - b)

    def mul(self, a, b):
        return self.end(self.begin('multiply'), a * b)

    def div(self, a, b):
        name = self.begin('divide')
        if b == 0:
            raise ReferenceFailure('zero reference divisor')
        return self.end(name, a / b)

    def power(self, a, exponent):
        if type(exponent) is not int or not 0 <= exponent <= 64:
            raise ReferenceFailure('reference exponent outside frozen profile')
        self.tick('integer_power')
        result, factor, remaining = F(1), a, exponent
        while remaining:
            self.tick('power_loop')
            if remaining & 1:
                result = self.mul(result, factor)
            remaining //= 2
            if remaining:
                factor = self.mul(factor, factor)
        return result

    def total(self, values):
        answer = F(0)
        for value in values:
            answer = self.add(answer, value)
        return answer

    def dot(self, a, b):
        if len(a) != len(b):
            raise ReferenceFailure('reference dot dimensions')
        return self.total([self.mul(x, y) for x, y in zip(a, b)])

    def snapshot(self):
        return {'attempted': self.attempted, 'completed': self.completed,
                'operations': dict(sorted(self.counts.items())), 'limit': self.limit,
                'unmeasured_inside_primitive': ['integer arithmetic', 'GCD', 'allocation'],
                'unmeasured_control': ['Python comparison and container overhead'],
                'hardware_instructions': None}


def _nominal_domain(raw, two_resources=False):
    expected = [
        [('0fast', ['1/2', '1/2'], '1', '2', ['0']),
         ('0deep', ['1/4', '3/4'], '2', '5', ['1'])],
        [('1fast', ['3/4', '1/4'], '1', '1', ['0']),
         ('1deep', ['1/2', '1/2'], '3', '6', ['1'])],
    ]
    if two_resources:
        for i, group in enumerate(expected):
            for j, row in enumerate(group):
                group[j] = (*row[:4], row[4] + ['1' if i == 1 and j == 1 else '0'])
    observed = [[(a['name'], a['p'], a['t'], a['r'], a['c']) for a in group]
                for group in raw['states']]
    if observed != expected or raw['regeneration_state'] != 0 or raw[
        'return_potential'
    ] != ['0', '2']:
        raise ReferenceFailure('closed formula is not a general model oracle')


def _policy_from_flow(flow, work):
    result = []
    for first in (0, 2):
        mass = work.add(flow[first], flow[first + 1])
        result.append([work.div(flow[first], mass), work.div(flow[first + 1], mass)]
                      if mass else [F(1), F(0)])
    return result


def budget_optimum(raw, work):
    """Closed polygon optimum; no LP or primary candidate is consulted."""
    _nominal_domain(raw)
    if len(raw['budgets']) != 1:
        raise ReferenceFailure('one frozen resource required')
    b = work.q(raw['budgets'][0])
    if not 0 <= b <= F(1, 2):
        raise ReferenceFailure('budget outside reference family')
    work.tick('closed_budget_optimum')
    if b <= F(1, 4):
        u, v, segment = F(0), b, 1
    elif b <= F(5, 13):
        u = work.div(work.sub(work.mul(F(8), b), F(2)), F(7))
        v = work.div(work.sub(F(2), b), F(7))
        segment = 2
    else:
        u, v, segment = F(2, 13), F(3, 13), 3
    x0 = work.div(work.sub(work.sub(F(3), work.mul(F(9), u)), work.mul(F(7), v)), F(5))
    x1 = work.div(work.sub(work.sub(F(2), u), work.mul(F(8), v)), F(5))
    flow = [x0, u, x1, v]
    objective = work.add(F(8, 5), work.add(work.mul(F(6, 5), u), work.mul(F(8, 5), v)))
    return {'status': 'finite_model_optimum', 'x': flow,
            'policy': _policy_from_flow(flow, work), 'objective': objective,
            'resource_slack': [work.sub(b, work.add(u, v))], 'segment': segment}


def two_resource_optimum(raw, work):
    _nominal_domain(raw, two_resources=True)
    if raw['budgets'] != ['1/5', '1/10']:
        raise ReferenceFailure('only the frozen two-resource corner is covered')
    work.tick('closed_two_resource_optimum')
    flow = [F(7, 25), F(1, 10), F(11, 50), F(1, 10)]
    return {'status': 'finite_model_optimum', 'x': flow,
            'policy': _policy_from_flow(flow, work), 'objective': F(47, 25),
            'resource_slack': [F(0), F(0)], 'positive_actions': 4, 'positive_states': 2}


def two_state_policy(raw, policy, work, reward_role=-1):
    """Closed stationary distribution, rate, and gauge h0=0, without GJ."""
    work.tick('closed_two_state_evaluation')
    if len(raw['states']) != 2 or len(policy) != 2:
        raise ReferenceFailure('two-state oracle domain')
    transitions, times, rewards, costs = [], [], [], []
    for entries, probabilities in zip(raw['states'], policy):
        if len(entries) != len(probabilities) or work.total(probabilities) != 1:
            raise ReferenceFailure('complete normalized reference policy required')
        if any(value < 0 for value in probabilities):
            raise ReferenceFailure('negative reference probability')
        transitions.append([work.dot(probabilities, [work.q(a['p'][j]) for a in entries])
                            for j in range(2)])
        times.append(work.dot(probabilities, [work.q(a['t']) for a in entries]))
        rewards.append(work.dot(probabilities, [work.q(a['r'] if reward_role < 0
                                                       else a['c'][reward_role]) for a in entries]))
        costs.append([work.dot(probabilities, [work.q(a['c'][k]) for a in entries])
                      for k in range(len(raw['budgets']))])
    p, q = transitions[0][1], transitions[1][0]
    if p <= 0 or q <= 0 or any(work.total(row) != 1 for row in transitions):
        raise ReferenceFailure('reference off-diagonal regeneration domain')
    total = work.add(p, q)
    stationary = [work.div(q, total), work.div(p, total)]
    time_numerator = work.add(work.mul(q, times[0]), work.mul(p, times[1]))
    rate = work.div(work.add(work.mul(q, rewards[0]), work.mul(p, rewards[1])), time_numerator)
    mean_time = work.div(time_numerator, total)
    bias = [F(0), work.div(work.sub(work.mul(rate, times[0]), rewards[0]), p)]
    occupancy = []
    for mass, probabilities in zip(stationary, policy):
        for probability in probabilities:
            occupancy.append(work.div(work.mul(mass, probability), mean_time))
    cost_rates = [work.div(work.add(work.mul(q, costs[0][k]), work.mul(p, costs[1][k])),
                           time_numerator) for k in range(len(raw['budgets']))]
    return {'stationary': stationary, 'mean_time': mean_time, 'rate': rate,
            'cost_rates': cost_rates, 'bias': bias, 'occupancy': occupancy,
            'p': transitions, 't': times, 'r': rewards, 'c': costs}


def encoded_budget_fifth(raw, denominator, work):
    _nominal_domain(raw)
    if raw['budgets'] != ['1/5'] or denominator not in (8, 16, 2 ** 32):
        raise ReferenceFailure('reference encoding family')
    work.tick('independent_two_action_rounding')
    # Complementary probabilities: largest remainder with first-index ties
    # equals nearest integer with upward ties for the first component.  This
    # avoids the primary insertion-sort remainder implementation.
    scaled = work.mul(F(2, 7), F(denominator))
    shifted = work.add(scaled, F(1, 2))
    work.tick('integer_floor')
    first = shifted.numerator // shifted.denominator
    policy = [[F(1), F(0)], [work.div(F(first), F(denominator)),
                             work.div(F(denominator - first), F(denominator))]]
    prior_policy = [[F(1), F(0)], [F(2, 7), F(5, 7)]]
    old = two_state_policy(raw, prior_policy, work)
    current = two_state_policy(raw, policy, work)
    rows, terms = [], []
    for i, (before, after, entries) in enumerate(zip(prior_policy, policy, raw['states'])):
        tv = work.div(work.total([abs(work.sub(x, y)) for x, y in zip(before, after)]), F(2))
        rows.append({'integers': [denominator, 0] if i == 0 else [first, denominator - first],
                     'denominator': denominator, 'tv': tv})
        scores = [work.add(work.sub(work.q(a['r']), work.mul(old['rate'], work.q(a['t']))),
                           work.dot([work.q(x) for x in a['p']], old['bias'])) for a in entries]
        terms.append(work.mul(tv, work.sub(max(scores), min(scores))))
    bound = work.div(max(terms), min(work.q(a['t']) for group in raw['states'] for a in group))
    fits = current['cost_rates'][0] <= F(1, 5)
    return {'status': 'encoded_model_candidate' if fits else 'encoded_resource_rejected',
            'policy': policy, 'rows': rows, 'readback': current,
            'rate_error_bound': bound,
            'actual_rate_difference': work.sub(current['rate'], old['rate']),
            'all_rate_resources_fit': fits}


def _model_error(nominal, actual, policy, work):
    summaries = []
    ordinary_old = two_state_policy(nominal, policy, work)
    ordinary_new = two_state_policy(actual, policy, work)
    for role in range(-1, len(nominal['budgets'])):
        old = ordinary_old if role == -1 else two_state_policy(nominal, policy, work, role)
        new = ordinary_new if role == -1 else two_state_policy(actual, policy, work, role)
        span = work.sub(max(old['bias']), min(old['bias']))
        errors, residuals = [], []
        for i in range(2):
            dr, dt = work.sub(new['r'][i], old['r'][i]), work.sub(new['t'][i], old['t'][i])
            dp = [work.sub(a, b) for a, b in zip(new['p'][i], old['p'][i])]
            # A two-state row difference sums to zero: TV is abs(dp[0]).
            if work.add(dp[0], dp[1]) != 0:
                raise ReferenceFailure('reference transition difference normalization')
            error = work.add(abs(dr), work.add(work.mul(abs(old['rate']), abs(dt)),
                                               work.mul(abs(dp[0]), span)))
            residuals.append(work.add(work.sub(dr, work.mul(old['rate'], dt)),
                                      work.dot(dp, old['bias'])))
            errors.append(error)
        bound = work.div(max(errors), min(new['t']))
        identity = work.div(work.dot(new['stationary'], residuals), new['mean_time'])
        difference = work.sub(new['rate'], old['rate'])
        if identity != difference or abs(difference) > bound:
            raise ReferenceFailure('independent Poisson identity did not hold')
        summaries.append({'role': 'reward' if role < 0 else 'resource_' + str(role),
                          'nominal_rate': old['rate'], 'actual_rate': new['rate'],
                          'difference': difference, 'bound': bound, 'bias': old['bias'],
                          'state_residuals': residuals, 'identity': identity,
                          'state_error_bounds': errors})
    return {'summaries': summaries, 'nominal': ordinary_old, 'actual': ordinary_new}


def margin_readback(nominal, actual, work):
    if nominal['budgets'] != ['19/100'] or actual['budgets'] != ['1/5']:
        raise ReferenceFailure('frozen model-error budgets required')
    optimum = budget_optimum(nominal, work)
    candidate = _model_error(nominal, actual, optimum['policy'], work)
    baseline = _model_error(nominal, actual, [[F(1), F(0)], [F(1), F(0)]], work)
    upper = [work.add(row['nominal_rate'], row['bound']) for row in candidate['summaries'][1:]]
    reward_lower = work.sub(work.sub(candidate['nominal']['rate'], baseline['nominal']['rate']),
                            work.add(candidate['summaries'][0]['bound'], baseline['summaries'][0]['bound']))
    actual_difference = work.sub(candidate['actual']['rate'], baseline['actual']['rate'])
    return {'candidate': candidate, 'baseline': baseline,
            'robust_resource_upper': upper, 'robust_improvement_lower': reward_lower,
            'actual_improvement': actual_difference,
            'robust_resource_pass': all(value <= work.q(cap) for value, cap in zip(upper, actual['budgets'])),
            'positive_robust_improvement': reward_lower > 0}


def finite_window(raw, decisions, initial, work):
    policy = budget_optimum(raw, work)['policy']
    steady = two_state_policy(raw, policy, work)
    if decisions not in (1, 8) or initial != [F(1, 3), F(2, 3)]:
        raise ReferenceFailure('frozen random-initial window domain')
    work.tick('closed_finite_window')
    p, q = steady['p'][0][1], steady['p'][1][0]
    theta = work.sub(F(1), work.add(p, q))
    theta_n = work.power(theta, decisions)
    geometric = work.div(work.sub(F(1), theta_n), work.sub(F(1), theta))
    displacement = work.sub(initial[0], steady['stationary'][0])
    visits0 = work.add(work.mul(F(decisions), steady['stationary'][0]),
                       work.mul(displacement, geometric))
    visits1 = work.sub(F(decisions), visits0)
    final0 = work.add(steady['stationary'][0], work.mul(displacement, theta_n))
    final = [final0, work.sub(F(1), final0)]
    reward = work.add(work.mul(visits0, steady['r'][0]), work.mul(visits1, steady['r'][1]))
    duration = work.add(work.mul(visits0, steady['t'][0]), work.mul(visits1, steady['t'][1]))
    endpoint = work.sub(work.dot(initial, steady['bias']), work.dot(final, steady['bias']))
    residual = work.sub(reward, work.mul(steady['rate'], duration))
    if endpoint != residual:
        raise ReferenceFailure('independent finite-window identity')
    return {'decisions': decisions, 'initial': initial, 'final': final,
            'expected_reward': reward, 'expected_duration': duration,
            'ratio_of_expectations': work.div(reward, duration),
            'stationary_rate': steady['rate'], 'endpoint': endpoint,
            'reward_time_residual': residual,
            'rate_error_bound': work.div(work.sub(max(steady['bias']), min(steady['bias'])),
                                         work.mul(F(decisions), min(steady['t'])))}


def return_cycle_optimum(raw, work):
    """Enumerate explicit elementary return cycles, never LP bases."""
    n = len(raw['states'])
    if n not in (2, 3) or raw['regeneration_state'] != 0 or raw['budgets']:
        raise ReferenceFailure('return-cycle reference domain')
    for i in range(1, n):
        group = raw['states'][i]
        if len(group) != 1 or group[0]['p'] != ['1'] + ['0'] * (n - 1):
            raise ReferenceFailure('each branch must return directly to state zero')
    cycles = []
    for index, action in enumerate(raw['states'][0]):
        work.tick('closed_return_cycle')
        p = [work.q(x) for x in action['p']]
        targets = [i for i, x in enumerate(p) if x == 1]
        if len(targets) != 1 or targets[0] == 0 or work.total(p) != 1 or any(x < 0 for x in p):
            raise ReferenceFailure('deterministic outward branch required')
        destination = targets[0]
        back = raw['states'][destination][0]
        duration = work.add(work.q(action['t']), work.q(back['t']))
        reward = work.add(work.q(action['r']), work.q(back['r']))
        cycles.append({'index': index, 'destination': destination, 'time': duration,
                       'reward': reward, 'rate': work.div(reward, duration)})
    best = max(cycles, key=lambda row: (row['rate'], -row['index']))
    flow = [F(0)] * sum(len(group) for group in raw['states'])
    flow[best['index']] = work.div(F(1), best['time'])
    offset = len(raw['states'][0]) + best['destination'] - 1
    flow[offset] = flow[best['index']]
    return {'status': 'finite_model_optimum', 'objective': best['rate'], 'x': flow,
            'cycles': cycles, 'selected_cycle': best['index']}


def one_state_control(raw, work):
    if len(raw['states']) != 1 or raw['return_potential'] != ['0']:
        raise ReferenceFailure('one-state reference domain')
    work.tick('closed_one_state_control')
    entries = raw['states'][0]
    if any(action['p'] != ['1'] for action in entries):
        raise ReferenceFailure('one-state row')
    if raw['budgets'] == ['0'] and len(entries) == 1 and entries[0]['c'] == ['1']:
        if work.q(entries[0]['t']) <= 0:
            raise ReferenceFailure('positive holding time required')
        return {'status': 'infeasible'}
    if raw['budgets'] or len(entries) != 2:
        raise ReferenceFailure('frozen constant-objective control required')
    rates = [work.div(work.q(action['r']), work.q(action['t'])) for action in entries]
    if rates != [F(3), F(3)]:
        raise ReferenceFailure('constant objective profile changed')
    return {'status': 'finite_model_optimum', 'objective': F(3),
            'all_stationary_policies_have_same_rate': True}
