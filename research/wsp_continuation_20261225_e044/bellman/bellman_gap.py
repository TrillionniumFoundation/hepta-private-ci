"""Exact read-only action/state attribution on a finite acyclic policy graph.

No optimizer, parameter write, candidate generation, or policy selection is used.
The terminal action is fixed by the caller's existing machine decoder contract.
"""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json


def rational(value):
    return value if isinstance(value, F) else F(value)


def make_problem(world, terminal_choices, eta, multiplier=F(5), call_cost=F(1, 100)):
    """Adapt an existing LS159 world without altering its arrays or policies."""
    eta, multiplier, call_cost = map(rational, (eta, multiplier, call_cost))
    keys, edges = world['augmented']['keys'], world['augmented']['edges']
    assert len(keys) == len(terminal_choices) == len(edges)
    nodes = []
    for n, ((physical, fee), chosen_terminals) in enumerate(zip(keys, terminal_choices)):
        fee, p = rational(fee), rational(world['posterior'][physical])
        assert 0 <= p <= 1
        if isinstance(chosen_terminals, int):
            chosen_terminals = (chosen_terminals,)
        terminal_pmfs = {}
        for terminal in chosen_terminals:
            assert terminal in (0, 4, 5) and world['law']['masks'][physical][terminal]
            if terminal == 0:
                pmf = {-fee: F(1)}
            else:
                correct = p if terminal == 5 else 1-p
                pmf = {1-fee: correct, -1-fee: 1-correct}
            terminal_pmfs[int(terminal)] = {r: m for r, m in pmf.items() if m}
        assert terminal_pmfs
        continuations = {}
        for action in (1, 2, 3):
            if world['law']['masks'][physical][action]:
                row = [(rational(probability), int(child))
                       for probability, child, _ in edges[n][action]]
                assert sum((p for p, _ in row), F(0)) == 1
                assert all(p >= 0 and n < child < len(keys) for p, child in row)
                continuations[action] = row
        nodes.append({'physical': int(physical), 'fee': fee,
                      'tick': int(world['states'][physical]['tick']),
                      'terminal_pmfs': terminal_pmfs,
                      'continuations': continuations})
    return {'nodes': nodes, 'eta': eta, 'multiplier': multiplier,
            'call_cost': call_cost, 'tail_mass': F(1, 20)}


def terminal_support(node, problem, action):
    eta, multiplier = problem['eta'], problem['multiplier']
    return sum((mass*(reward-multiplier*max(-reward-eta, F(0)))
                for reward, mass in node['terminal_pmfs'][action].items()), F(0))


def teacher(problem):
    """Backward optimality under the already fixed terminal action set."""
    nodes, cost = problem['nodes'], problem['call_cost']
    values, q_values = [F(0)]*len(nodes), [None]*len(nodes)
    actions = bytearray(len(nodes))
    for n in range(len(nodes)-1, -1, -1):
        node = nodes[n]
        row = {action: terminal_support(node, problem, action)-cost
               for action in node['terminal_pmfs']}
        for action, branches in node['continuations'].items():
            row[action] = sum((probability*values[child]
                               for probability, child in branches), F(0))-cost
        action = min(row, key=lambda a: (-row[a], a))
        values[n], actions[n], q_values[n] = row[action], action, row
    return {'values': values, 'q_values': q_values, 'actions': bytes(actions)}


def pmf_metrics(problem, payoff, calls):
    """Exact pooled-PMF metrics; this does not average conditional CVaRs."""
    assert sum(payoff.values(), F(0)) == 1
    eta, multiplier, tail_mass = (problem[k] for k in ('eta', 'multiplier', 'tail_mass'))
    mean = sum((reward*mass for reward, mass in payoff.items()), F(0))
    hinge = sum((mass*max(-reward-eta, F(0)) for reward, mass in payoff.items()), F(0))
    remaining, tail = tail_mass, F(0)
    for reward, mass in sorted(payoff.items()):
        take = min(remaining, mass)
        tail -= take*reward
        remaining -= take
        if remaining == 0:
            break
    assert remaining == 0
    cvar = tail/tail_mass
    risk_weight = multiplier*tail_mass
    support = mean-multiplier*hinge-problem['call_cost']*calls
    f_eta = support-risk_weight*eta
    objective = mean-risk_weight*cvar-problem['call_cost']*calls
    assert objective >= f_eta
    return {'mean': mean, 'pooled_CVaR95': cvar, 'calls': calls,
            'support': support, 'F_eta': f_eta, 'J': objective,
            'eta_gap': objective-f_eta}


def analyze(problem, actions, reference=None):
    """Exact forward occupancy, Bellman attribution and independent PMF check."""
    reference = teacher(problem) if reference is None else reference
    nodes = problem['nodes']
    assert len(actions) == len(nodes)
    occupancy, payoff = [F(0)]*len(nodes), defaultdict(F)
    occupancy[0] = F(1)
    calls, total_gap, terminal_mass = F(0), F(0), F(0)
    grouped_action, grouped_tick, contributions = defaultdict(F), defaultdict(F), []
    for n, (node, action) in enumerate(zip(nodes, actions)):
        assert action in reference['q_values'][n], 'policy violates the fixed terminal contract'
        mass = occupancy[n]
        gap = reference['values'][n]-reference['q_values'][n][action]
        assert gap >= 0
        contribution = mass*gap
        calls += mass
        total_gap += contribution
        grouped_action[int(action)] += contribution
        grouped_tick[node['tick']] += contribution
        if contribution:
            contributions.append({'node': n, 'physical': node['physical'],
                'tick': node['tick'], 'fee': node['fee'], 'action': int(action),
                'teacher_action': reference['actions'][n], 'occupancy': mass,
                'local_Bellman_gap': gap, 'weighted_Bellman_gap': contribution})
        if action in node['terminal_pmfs']:
            terminal_mass += mass
            for reward, probability in node['terminal_pmfs'][action].items():
                payoff[reward] += mass*probability
        else:
            for probability, child in node['continuations'][action]:
                occupancy[child] += mass*probability
    assert terminal_mass == 1
    payoff = {r: p for r, p in payoff.items() if p}
    metrics = pmf_metrics(problem, payoff, calls)
    root_gap = reference['values'][0]-metrics['support']
    assert total_gap == root_gap, 'exact telescoping identity failed'
    return {'actions': bytes(actions), 'occupancy': occupancy, 'payoff': payoff,
            'metrics': metrics, 'teacher_root': reference['values'][0],
            'root_support_gap': root_gap, 'sum_weighted_Bellman_gap': total_gap,
            'gap_by_action': dict(grouped_action), 'gap_by_tick': dict(grouped_tick),
            'positive_gap_states': contributions,
            'telescoping_residual': root_gap-total_gap}


def compare(problem, actions, reference=None):
    reference = teacher(problem) if reference is None else reference
    candidate = analyze(problem, actions, reference)
    optimal = analyze(problem, reference['actions'], reference)
    difference = optimal['metrics']['J']-candidate['metrics']['J']
    eta_difference = optimal['metrics']['eta_gap']-candidate['metrics']['eta_gap']
    identity = candidate['sum_weighted_Bellman_gap']+eta_difference
    assert difference == identity, 'complete J decomposition failed'
    return {'candidate': candidate, 'teacher': optimal,
            'J_difference_teacher_minus_candidate': difference,
            'eta_gap_difference_teacher_minus_candidate': eta_difference,
            'J_decomposition_residual': difference-identity}


def _json_value(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, bytes):
        return {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(v) for v in value]
    return value


def summarize(result, maximum_states=20):
    """Bounded evidence with action/state attribution, never weight attribution."""
    answer = {k: v for k, v in result.items() if k not in ('candidate', 'teacher')}
    for label in ('candidate', 'teacher'):
        row = result[label]
        summary = {k: v for k, v in row.items()
                   if k not in ('occupancy', 'payoff', 'positive_gap_states')}
        entries = row['positive_gap_states']
        summary['positive_occupancy_states'] = sum(p > 0 for p in row['occupancy'])
        summary['positive_Bellman_gap_states'] = len(entries)
        summary['largest_contributions'] = sorted(entries,
            key=lambda x: (-x['weighted_Bellman_gap'], x['node']))[:maximum_states]
        summary['payoff_support_size'] = len(row['payoff'])
        answer[label] = summary
    return _json_value(answer)


def identity(problem):
    raw = json.dumps(_json_value(problem), sort_keys=True, separators=(',', ':')).encode()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
