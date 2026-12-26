"""Independent exhaustive path oracle for synthetic first-hit theorem cases."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import resource
import sys
import time
from first_hit_bounds import Graph, Decision as D, Terminal as T, first_hit_bounds, four_gates, symmetric_budget


def trajectories(graph, policy, start=None):
    """Enumerate full paths directly, without DP or imported bound helpers."""
    result = []
    def walk(node_id, probability, visited):
        node = graph.nodes[node_id]
        if isinstance(node, T):
            result.append((probability, node, visited))
            return
        action = policy[node_id]
        for chance, child in node.actions[action]:
            walk(child, probability*chance, visited+((node_id, action),))
    for node_id, probability in (graph.roots.items() if start is None else ((start, F(1)),)):
        walk(node_id, probability, ())
    assert sum(p for p, _, _ in result) == 1
    return result


def means(paths, eta):
    result = [F(0)]*4
    for probability, node, _ in paths:
        row = (node.reward, node.completion, node.cost, max(F(0), -node.reward-eta))
        for j in range(4):
            result[j] += probability*row[j]
    return tuple(result)


def tail_average(pmf, beta):
    assert sum(pmf.values()) == 1 and 0 < beta <= 1
    left, value = beta, F(0)
    for loss in sorted(pmf, reverse=True):
        take = min(left, pmf[loss])
        value += take*loss
        left -= take
        if left == 0:
            return value/beta
    raise AssertionError('unfilled exact tail')


def risk(paths, beta):
    pmf = defaultdict(F)
    for probability, node, _ in paths:
        pmf[-node.reward] += probability
    return tail_average(pmf, beta)


def oracle_first_hit(paths, candidate):
    first = defaultdict(F)
    for probability, _, visited in paths:
        for node_id, action in visited:
            if candidate[node_id] != action:
                first[node_id] += probability
                break
    return dict(first)


def enumerated_case():
    return Graph({
        'r': D({0: ((F(1, 3), 'a'), (F(2, 3), 'b')), 1: ((F(1), 'c'),)}),
        'a': D({0: ((F(1), 'good'),), 1: ((F(1), 'c'),)}),
        'b': D({0: ((F(1), 'bad'),), 1: ((F(1), 'c'),)}),
        'c': D({0: ((F(1, 4), 't1'), (F(3, 4), 't2')), 1: ((F(1), 't0'),)}),
        'good': T(F(2), F(1), F(1)), 'bad': T(F(-3), F(0), F(1)),
        't0': T(F(0), F(1), F(2)), 't1': T(F(-1), F(1), F(3)),
        't2': T(F(2), F(1), F(3))}, {'r': F(1)})


def run():
    graph = enumerated_case()
    policies = [dict(zip(('r', 'a', 'b', 'c'), actions)) for actions in product((0, 1), repeat=4)]
    totals = {'policy_pairs': 0, 'eta_beta_cases': 0, 'sufficient_gate_passes': 0,
              'sufficient_gate_failures': 0, 'false_acceptances': 0, 'identity_channels_checked': 0}
    for teacher in policies:
        teacher_paths = trajectories(graph, teacher)
        for candidate in policies:
            candidate_paths = trajectories(graph, candidate)
            first = oracle_first_hit(teacher_paths, candidate)
            totals['policy_pairs'] += 1
            for eta in map(F, (-2, 0, 1, 3)):
                actual_parent, actual_candidate = means(teacher_paths, eta), means(candidate_paths, eta)
                for beta in (F(1), F(1, 2), F(1, 20)):
                    totals['eta_beta_cases'] += 1
                    bounds = first_hit_bounds(graph, teacher, candidate, eta, beta)
                    assert bounds['first_hit_mass'] == first
                    assert bounds['delta'] == sum(first.values(), F(0))
                    assert bounds['teacher'] == actual_parent
                    assert bounds['reward_lower'] <= actual_candidate[0]
                    assert bounds['completion_lower'] <= actual_candidate[1]
                    assert bounds['cost_upper'] >= actual_candidate[2]
                    assert bounds['hinge_upper'] >= actual_candidate[3]
                    assert bounds['risk_upper'] >= risk(candidate_paths, beta)
                    exact_delta = [F(0)]*4
                    for state, probability in first.items():
                        t = means(trajectories(graph, teacher, state), eta)
                        c = means(trajectories(graph, candidate, state), eta)
                        for j in range(4):
                            exact_delta[j] += probability*(c[j]-t[j])
                    assert tuple(exact_delta) == tuple(c-t for c, t in zip(actual_candidate, actual_parent))
                    totals['identity_channels_checked'] += 4
                    thresholds = (*actual_parent[:3], risk(teacher_paths, beta))
                    gates, passed = four_gates(bounds, thresholds)
                    if passed:
                        totals['sufficient_gate_passes'] += 1
                        assert actual_candidate[0] >= thresholds[0] and actual_candidate[1] >= thresholds[1]
                        assert actual_candidate[2] <= thresholds[2] and risk(candidate_paths, beta) <= thresholds[3]
                    else:
                        totals['sufficient_gate_failures'] += 1
    assert totals['policy_pairs'] == 256 and totals['eta_beta_cases'] == 3072
    return totals


def named_cases():
    result = {}
    beneficial = Graph({'root': D({0: ((F(1), 'old'),), 1: ((F(1), 'new'),)}),
                        'old': T(F(1), F(1), F(2)), 'new': T(F(2), F(1), F(1))}, {'root': F(1)})
    b = first_hit_bounds(beneficial, {'root': 0}, {'root': 1}, F(-1), F(1, 20))
    assert b['delta'] == 1 and four_gates(b, (1, 1, 2, -1))[1]
    assert symmetric_budget((0, 0, 0, 0), 1, 1, F(1, 20)) == 0
    result['active_constraints_allow_beneficial_disagreement'] = True
    chain = Graph({'r': D({0: ((F(1), 's'),), 1: ((F(1), 's'),)}),
                   's': D({0: ((F(1), 't'),), 1: ((F(1), 't'),)}),
                   't': T(F(0), F(1), F(2))}, {'r': F(1)})
    # Omitting candidate['s'] proves no post-first-hit candidate action is read.
    b = first_hit_bounds(chain, {'r': 0, 's': 0}, {'r': 1}, F(0), F(1, 20))
    assert b['first_hit_mass'] == {'r': F(1)} and b['candidate_queries'] == ('r',)
    result['first_hit_not_double_counted_or_queried_after_disagreement'] = True
    b = first_hit_bounds(chain, {'r': 0, 's': 0}, {'r': 0, 's': 0}, F(0), F(1, 20))
    assert b['delta'] == 0 and b['surviving_terminal_mass'] == 1
    assert (b['reward_lower'], b['completion_lower'], b['cost_upper'], b['hinge_upper']) == b['teacher']
    result['matching_support_gives_exact_equivalence'] = True
    p, q = {F(1): F(1)}, {F(0): F(99, 100), F(10): F(1, 100)}
    mixture = {F(0): F(99, 200), F(1): F(1, 2), F(10): F(1, 200)}
    assert tail_average(p, F(1, 10)) == tail_average(q, F(1, 10)) == 1
    assert tail_average(mixture, F(1, 10)) == F(29, 20)
    result['CVaR_feasible_probability_mixtures_are_not_convex'] = {'individual_risk': '1', 'mixture_risk': '29/20'}
    assert tail_average({F(0): F(1, 2), F(2): F(1, 2)}, F(1, 2)) == 2
    assert tail_average({F(1): F(1)}, F(1, 2)) == 1
    result['merging_fee_histories_into_mean_loses_tail_risk'] = True
    assert symmetric_budget((0, 1, 0, 0), 0, 0, F(1, 20)) == 1
    assert symmetric_budget((2, 1, 0, 2), 2, 0, F(1, 20)) == 1
    assert symmetric_budget((2, 1, 1, F(1, 2)), 2, 1, F(1, 20)) == F(1, 80)
    result['zero_width_and_saturated_risk_slack_branches'] = True
    invalid = [lambda: Graph({'r': D({0: ((F(1), 'r'),)})}, {'r': F(1)}),
               lambda: Graph({'t': T(F(0), F(1), F(1))}, {'t': F(1, 2)}),
               lambda: Graph({'t': T(0.0, F(1), F(1))}, {'t': F(1)})]
    for attempt in invalid:
        try:
            attempt()
        except ValueError:
            continue
        raise AssertionError('invalid exact graph accepted')
    result['cycle_unnormalized_and_float_inputs_rejected'] = True
    return result


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
    started_cpu, started_wall = time.process_time(), time.monotonic()
    root = Path(__file__).resolve().parent
    pins = {}
    for name in ('first_hit_bounds.py', 'qualify_first_hit_bounds.py', 'FOUR_CONSTRAINT_FIRST_DISAGREEMENT_ZH.md'):
        raw = (root/name).read_bytes()
        pins[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    result = {'schema': 'first-hit-four-constraint-synthetic-qualification-v1', 'complete': True,
              'inputs': pins, 'exhaustive': run(), 'named': named_cases(), 'new_Hepta_worlds': 0,
              'new_Actor_calls': 0, 'model_gradient_steps': 0, 'new_checkpoint_candidates': 0,
              'native_HIA_calls': 0, 'synthetic_only': True, 'python': sys.version}
    result.update(CPU_seconds=time.process_time()-started_cpu, wall_seconds=time.monotonic()-started_wall)
    output = root/'FIRST_HIT_QUALIFICATION_RESULT.json'
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
    raw = output.read_bytes()
    print(json.dumps({'path': str(output), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'exhaustive': result['exhaustive'], 'CPU_seconds': result['CPU_seconds'], 'wall_seconds': result['wall_seconds']}))
