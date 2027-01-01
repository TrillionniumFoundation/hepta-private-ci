"""Exact small finite SMDP planner with complete primal and dual checks.

At most 3 states, 8 total actions and 2 rate resources. A common return
potential is checked on every column. This module never adopts parameters,
executes a Cell, calls a model, or grants action or settlement authority.
"""
from fractions import Fraction as F
from itertools import combinations

from rational_work import Refusal, encode, solve_square


def parse_model(raw, budget):
    if not isinstance(raw, dict) or set(raw) != {
        'name', 'states', 'regeneration_state', 'return_potential', 'budgets'
    }:
        raise Refusal('MODEL_SCHEMA', 'exact finite-model fields required')
    states = raw['states']
    if not isinstance(states, list) or not 1 <= len(states) <= 3:
        raise Refusal('MODEL_SIZE', '1 to 3 states required')
    n = len(states)
    rho = raw['regeneration_state']
    if type(rho) is not int or not 0 <= rho < n:
        raise Refusal('MODEL_SCHEMA', 'invalid regeneration state')
    if not isinstance(raw['name'], str) or not 1 <= len(raw['name']) <= 80:
        raise Refusal('MODEL_SCHEMA', 'bounded model name required')
    if not isinstance(raw['budgets'], list) or len(raw['budgets']) > 2:
        raise Refusal('MODEL_SIZE', 'at most two rate resources')
    bounds = [budget.parse(value) for value in raw['budgets']]
    if any(abs(value) > 4096 for value in bounds):
        raise Refusal('MODEL_RANGE', 'resource budget outside profile')
    if not isinstance(raw['return_potential'], list) or len(raw['return_potential']) != n:
        raise Refusal('MODEL_SCHEMA', 'complete return potential required')
    potential = [budget.parse(value) for value in raw['return_potential']]
    if potential[rho] != 0 or any(value < 0 or value > 1024 for value in potential):
        raise Refusal('RETURN_POTENTIAL', 'bounded nonnegative potential with V[rho]=0')
    actions, groups = [], []
    for state, entries in enumerate(states):
        if not isinstance(entries, list) or not entries:
            raise Refusal('MODEL_SIZE', 'every state needs a nonempty action set')
        group, names = [], set()
        for entry in entries:
            if len(actions) >= 8:
                raise Refusal('MODEL_SIZE', 'at most eight total action columns')
            if not isinstance(entry, dict) or set(entry) != {'name', 'p', 't', 'r', 'c'}:
                raise Refusal('COLUMN_SCHEMA', 'exact action-column fields required')
            name = entry['name']
            if not isinstance(name, str) or not 1 <= len(name) <= 80 or name in names:
                raise Refusal('COLUMN_SCHEMA', 'unique bounded action name required')
            names.add(name)
            if not isinstance(entry['p'], list) or len(entry['p']) != n:
                raise Refusal('DIMENSION', 'complete transition row required')
            if not isinstance(entry['c'], list) or len(entry['c']) != len(bounds):
                raise Refusal('DIMENSION', 'complete resource column required')
            p = [budget.parse(value) for value in entry['p']]
            t, r = budget.parse(entry['t']), budget.parse(entry['r'])
            c = [budget.parse(value) for value in entry['c']]
            if any(value < 0 or value > 1 for value in p) or sum(p, F(0)) != 1:
                raise Refusal('TRANSITION', 'transition row must be nonnegative and sum to one')
            if not F(1, 16) <= t <= 1024 or abs(r) > 4096 or any(
                value < 0 or value > 4096 for value in c
            ):
                raise Refusal('MODEL_RANGE', 'time/reward/resource outside profile')
            drift = budget.sub(potential[state], budget.dot(p, potential))
            if state != rho and drift < 1:
                raise Refusal('RETURN_POTENTIAL', 'common one-step return drift is unproved')
            group.append(len(actions))
            actions.append({'state': state, 'name': name, 'p': p, 't': t, 'r': r, 'c': c})
        groups.append(group)
    budget.tick('model_validation_finished')
    return {'name': raw['name'], 'n': n, 'rho': rho, 'actions': actions,
            'groups': groups, 'bounds': bounds, 'return_potential': potential}


def evaluate_policy(model, policy, budget):
    n, actions, groups = model['n'], model['actions'], model['groups']
    if not isinstance(policy, list) or len(policy) != n:
        raise Refusal('POLICY_SCHEMA', 'all state rows required')
    transitions, times, rewards, costs = [], [], [], []
    for group, row in zip(groups, policy):
        if len(row) != len(group) or any(not isinstance(value, F) for value in row):
            raise Refusal('POLICY_SCHEMA', 'exact complete action probability row required')
        if any(value < 0 for value in row) or sum(row, F(0)) != 1:
            raise Refusal('POLICY_SCHEMA', 'policy row must be nonnegative and normalized')
        columns = [actions[index] for index in group]
        transitions.append([budget.dot(row, [a['p'][j] for a in columns]) for j in range(n)])
        times.append(budget.dot(row, [a['t'] for a in columns]))
        rewards.append(budget.dot(row, [a['r'] for a in columns]))
        costs.append([budget.dot(row, [a['c'][k] for a in columns])
                      for k in range(len(model['bounds']))])
    flow = [[budget.sub(F(i == j), transitions[i][j]) for i in range(n)]
            for j in range(n) if j != model['rho']]
    stationary = solve_square(flow + [[F(1)] * n], [F(0)] * (n - 1) + [F(1)], budget)
    if stationary is None or any(value < 0 for value in stationary):
        raise Refusal('STATIONARY', 'no unique nonnegative stationary solution')
    for j in range(n):
        if budget.dot(stationary, [transitions[i][j] for i in range(n)]) != stationary[j]:
            raise Refusal('STATIONARY', 'stationary residual is nonzero')
    mean_time = budget.dot(stationary, times)
    rate = budget.div(budget.dot(stationary, rewards), mean_time)
    cost_rates = [budget.div(budget.dot(stationary, [row[k] for row in costs]), mean_time)
                  for k in range(len(model['bounds']))]
    equations = [[budget.sub(F(i == j), transitions[i][j]) for j in range(n)]
                 for i in range(n) if i != model['rho']]
    equations.append([F(j == model['rho']) for j in range(n)])
    bias_rhs = [budget.sub(rewards[i], budget.mul(rate, times[i]))
                for i in range(n) if i != model['rho']] + [F(0)]
    bias = solve_square(equations, bias_rhs, budget)
    if bias is None:
        raise Refusal('POISSON', 'bias equation singular')
    residuals = [budget.sub(budget.sub(bias[i], budget.dot(transitions[i], bias)),
                            budget.sub(rewards[i], budget.mul(rate, times[i])))
                 for i in range(n)]
    if any(residuals):
        raise Refusal('POISSON', 'nonzero complete bias residual')
    occupancy = [F(0)] * len(actions)
    for i, group in enumerate(groups):
        for a, probability in zip(group, policy[i]):
            occupancy[a] = budget.div(budget.mul(stationary[i], probability), mean_time)
    return {'stationary': stationary, 'mean_time': mean_time, 'rate': rate,
            'cost_rates': cost_rates, 'bias': bias, 'bias_residuals': residuals,
            'occupancy': occupancy, 'p': transitions, 't': times,
            'r': rewards, 'c': costs}


def solve_model(model, budget, on_provisional=None):
    n, actions = model['n'], model['actions']
    q, count = len(model['bounds']), len(actions)
    rows = [[budget.sub(F(a['state'] == j), a['p'][j]) for a in actions] + [F(0)] * q
            for j in range(n) if j != model['rho']]
    rows.append([a['t'] for a in actions] + [F(0)] * q)
    for k in range(q):
        rows.append([a['c'][k] for a in actions] + [F(k == j) for j in range(q)])
    rhs = [F(0)] * (n - 1) + [F(1)] + model['bounds']
    reward = [a['r'] for a in actions] + [F(0)] * q
    dimension, width = n + q, count + q
    feasible_bases, singular_bases, considered = 0, 0, 0
    for basis in combinations(range(width), dimension):
        budget.tick('basis_attempt')
        considered += 1
        square = [[row[j] for j in basis] for row in rows]
        value = solve_square(square, rhs, budget)
        if value is None:
            singular_bases += 1
            continue
        if any(x < 0 for x in value):
            continue
        feasible_bases += 1
        primal = [F(0)] * width
        for j, x in zip(basis, value):
            primal[j] = x
        primal_residuals = [budget.sub(budget.dot(row, primal), b) for row, b in zip(rows, rhs)]
        if any(primal_residuals):
            raise Refusal('PRIMAL_RESIDUAL', 'candidate equality residual is nonzero')
        objective = budget.dot(reward, primal)
        budget.provisional = encode({'basis': basis, 'x': primal[:count], 'objective': objective})
        if on_provisional is not None:
            on_provisional(budget.provisional)
        dual = solve_square(list(map(list, zip(*square))), [reward[j] for j in basis], budget)
        if dual is None:
            raise Refusal('DUAL_SINGULAR', 'invertible primal basis had singular transpose')
        slacks = [budget.sub(budget.dot(dual, [row[j] for row in rows]), reward[j])
                  for j in range(width)]
        if any(value < 0 for value in slacks):
            continue
        bound = budget.dot(dual, rhs)
        if bound != objective:
            raise Refusal('DUAL_GAP', 'exact primal-dual objective difference is nonzero')
        policy, positive_states, positive_actions = [], 0, 0
        for group in model['groups']:
            mass = sum((primal[j] for j in group), F(0))
            if mass:
                positive_states += 1
                positive_actions += sum(primal[j] > 0 for j in group)
                policy.append([budget.div(primal[j], mass) for j in group])
            else:
                policy.append([F(k == 0) for k in range(len(group))])
        actual = evaluate_policy(model, policy, budget)
        if actual['occupancy'] != primal[:count] or actual['rate'] != objective:
            raise Refusal('FLOW_POLICY_JOIN', 'materialized policy does not reproduce original flow')
        if any(c > b for c, b in zip(actual['cost_rates'], model['bounds'])):
            raise Refusal('RESOURCE', 'actual rational policy exceeds rate budget')
        potential = [F(0)] * n
        for j, u in zip([i for i in range(n) if i != model['rho']], dual[:n-1]):
            potential[j] = u
        budget.tick('final_candidate_check')
        return {'status': 'finite_model_optimum', 'x': primal[:count],
                'resource_slack': primal[count:], 'policy': policy,
                'objective': objective, 'dual_objective': bound,
                'dual_lambda': dual[n-1], 'dual_potential': potential,
                'dual_resource_prices': dual[n:], 'dual_column_slack': slacks[:count],
                'primal_residuals': primal_residuals, 'gap': budget.sub(bound, objective),
                'basis': basis, 'bases_considered': considered,
                'feasible_bases_seen': feasible_bases, 'singular_bases_seen': singular_bases,
                'positive_states': positive_states, 'positive_actions': positive_actions,
                'policy_readback': actual, 'production_adoption': False}
    budget.tick('exhaustive_no_candidate')
    if feasible_bases:
        raise Refusal('NO_DUAL_PAIR', 'feasible basis found without a verified optimal pair')
    return {'status': 'infeasible', 'bases_considered': considered,
            'singular_bases_seen': singular_bases, 'feasible_bases_seen': 0,
            'production_adoption': False}


def quantize_policy(policy, denominator, budget):
    if type(denominator) is not int or not 1 <= denominator <= 2 ** 32:
        raise Refusal('PROBABILITY_ENCODING', 'integer denominator in 1..2^32 required')
    encoded, rows = [], []
    for row in policy:
        raw, remainder = [], []
        for probability in row:
            scaled = budget.mul(probability, F(denominator))
            budget.tick('integer_floor')
            whole = scaled.numerator // scaled.denominator
            raw.append(whole)
            remainder.append(budget.sub(scaled, F(whole)))
        unallocated = denominator - sum(raw)
        order = []
        for j in range(len(row)):
            position = 0
            while position < len(order):
                budget.tick('remainder_order_comparison')
                if remainder[j] > remainder[order[position]]:
                    break
                position += 1
            order.insert(position, j)
        for j in order[:unallocated]:
            raw[j] += 1
        result = [budget.div(F(value), F(denominator)) for value in raw]
        if sum(result, F(0)) != 1 or any(value < 0 for value in result):
            raise Refusal('PROBABILITY_ENCODING', 'encoded row failed normalization')
        tv = budget.div(sum((abs(budget.sub(a, b)) for a, b in zip(row, result)), F(0)), F(2))
        rows.append({'integers': raw, 'denominator': denominator, 'tv': tv})
        encoded.append(result)
    return encoded, rows


def encoding_readback(model, result, denominator, budget):
    policy, rows = quantize_policy(result['policy'], denominator, budget)
    actual = evaluate_policy(model, policy, budget)
    old = result['policy_readback']
    errors = []
    for i, group in enumerate(model['groups']):
        gains = [budget.add(budget.sub(model['actions'][j]['r'],
                                      budget.mul(old['rate'], model['actions'][j]['t'])),
                            budget.dot(model['actions'][j]['p'], old['bias'])) for j in group]
        errors.append(budget.mul(rows[i]['tv'], budget.sub(max(gains), min(gains))))
    bound = budget.div(max(errors), min(action['t'] for action in model['actions']))
    if abs(budget.sub(actual['rate'], old['rate'])) > bound:
        raise Refusal('ENCODING_BOUND', 'actual rate difference exceeds proved encoding bound')
    fits = all(value <= bound for value, bound in zip(actual['cost_rates'], model['bounds']))
    budget.tick('final_encoding_check')
    return {'status': 'encoded_model_candidate' if fits else 'encoded_resource_rejected',
            'policy': policy, 'rows': rows, 'readback': actual,
            'rate_error_bound': bound, 'actual_rate_difference': budget.sub(actual['rate'], old['rate']),
            'all_rate_resources_fit': fits, 'production_adoption': False}


def model_error_readback(nominal, actual, policy, budget):
    if nominal['groups'] != actual['groups'] or nominal['n'] != actual['n']:
        raise Refusal('MODEL_JOIN', 'the same ordered state/action domain is required')
    old = evaluate_policy(nominal, policy, budget)
    new = evaluate_policy(actual, policy, budget)
    t_min = min(new['t'])
    summaries = []
    for role in range(-1, len(nominal['bounds'])):
        if role < 0:
            prior, current = old, new
        else:
            prior_model = {**nominal, 'actions': [
                {**action, 'r': action['c'][role]} for action in nominal['actions']]}
            current_model = {**actual, 'actions': [
                {**action, 'r': action['c'][role]} for action in actual['actions']]}
            prior = evaluate_policy(prior_model, policy, budget)
            current = evaluate_policy(current_model, policy, budget)
        span = budget.sub(max(prior['bias']), min(prior['bias']))
        errors, residual = [], []
        for i in range(nominal['n']):
            dr = budget.sub(current['r'][i], prior['r'][i])
            dt = budget.sub(current['t'][i], prior['t'][i])
            dp = [budget.sub(x, y) for x, y in zip(current['p'][i], prior['p'][i])]
            tv = budget.div(sum(map(abs, dp), F(0)), F(2))
            error = budget.add(abs(dr), budget.add(
                budget.mul(abs(prior['rate']), abs(dt)), budget.mul(tv, span)))
            errors.append(error)
            residual.append(budget.add(budget.sub(dr, budget.mul(prior['rate'], dt)),
                                       budget.dot(dp, prior['bias'])))
        bound = budget.div(max(errors), t_min)
        identity = budget.div(budget.dot(current['stationary'], residual), current['mean_time'])
        difference = budget.sub(current['rate'], prior['rate'])
        if identity != difference or abs(difference) > bound:
            raise Refusal('MODEL_ERROR_BOUND', 'Poisson identity or bound did not hold')
        summaries.append({'role': 'reward' if role < 0 else 'resource_' + str(role),
                          'nominal_rate': prior['rate'], 'actual_rate': current['rate'],
                          'difference': difference, 'bound': bound,
                          'bias': prior['bias'], 'state_residuals': residual,
                          'identity': identity, 'state_error_bounds': errors})
    budget.tick('model_error_final_check')
    return {'summaries': summaries, 'nominal': old, 'actual': new,
            'parameter_errors_are_frozen_synthetic_truth': True,
            'statistical_estimation_of_error_bounds': False}


def fixed_decision_window(model, policy, decisions, initial, budget):
    if type(decisions) is not int or not 1 <= decisions <= 64:
        raise Refusal('WINDOW', '1..64 fixed completed decisions required')
    if len(initial) != model['n'] or any(p < 0 for p in initial) or sum(initial, F(0)) != 1:
        raise Refusal('WINDOW', 'complete initial probability distribution required')
    stationary = evaluate_policy(model, policy, budget)
    distribution = list(initial)
    reward, duration = F(0), F(0)
    for _ in range(decisions):
        budget.tick('finite_window_step')
        reward = budget.add(reward, budget.dot(distribution, stationary['r']))
        duration = budget.add(duration, budget.dot(distribution, stationary['t']))
        distribution = [budget.dot(distribution, [row[j] for row in stationary['p']])
                        for j in range(model['n'])]
    endpoint = budget.sub(budget.dot(initial, stationary['bias']),
                          budget.dot(distribution, stationary['bias']))
    residual = budget.sub(reward, budget.mul(stationary['rate'], duration))
    if endpoint != residual:
        raise Refusal('WINDOW_IDENTITY', 'fixed-decision telescoping identity failed')
    bound = budget.div(budget.sub(max(stationary['bias']), min(stationary['bias'])),
                       budget.mul(F(decisions), min(stationary['t'])))
    ratio = budget.div(reward, duration)
    if abs(budget.sub(ratio, stationary['rate'])) > bound:
        raise Refusal('WINDOW_BOUND', 'ratio of expectations exceeded endpoint bound')
    budget.tick('fixed_window_final_check')
    return {'decisions': decisions, 'initial': initial, 'final': distribution,
            'expected_reward': reward, 'expected_duration': duration,
            'ratio_of_expectations': ratio, 'stationary_rate': stationary['rate'],
            'endpoint': endpoint, 'reward_time_residual': residual, 'rate_error_bound': bound,
            'expectation_of_ratio_computed': False, 'fixed_wall_clock_window_computed': False}
