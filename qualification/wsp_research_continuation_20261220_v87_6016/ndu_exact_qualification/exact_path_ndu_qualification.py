"""Exact finite examples; no model, datasets, RNG, network, or optimizer."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from collections import defaultdict
from pathlib import Path
import hashlib, json, os, resource, signal, sys, time

# A shared policy has three bits: both roots, left, right.
GRAPH = {
    'r0': {0: [(F(1), None, F(0))],
           1: [(F(1, 2), 'l', F(-1, 8)), (F(1, 2), 'r', F(-1, 4))]},
    'r1': {0: [(F(1), None, F(0))],
           1: [(F(3, 4), 'l', F(-1, 4)), (F(1, 4), 'r', F(0))]},
    'l': {0: [(F(1), None, F(0))],
          1: [(F(3, 4), None, F(1)), (F(1, 4), None, F(-1))]},
    'r': {0: [(F(1), None, F(0))],
          1: [(F(2, 5), None, F(1)), (F(3, 5), None, F(-1))]},
}
ROOTS = [('r0', F(1, 3)), ('r1', F(2, 3))]
AXIS = {'r0': 0, 'r1': 0, 'l': 1, 'r': 2}
POLICIES = list(product((0, 1), repeat=3))
ALPHA = F(3, 4)
KAPPAS = [F(0), F(1, 4), F(1), F(4)]
PRICES = [F(0), F(1, 20)]

def trajectories(policy):
    # Independent full path enumeration; no dynamic-program value reuse.
    rows = []
    def walk(s, reward, calls, mass):
        for p, target, delta in GRAPH[s][policy[AXIS[s]]]:
            r, n, w = reward + delta, calls + 1, mass * p
            if target is None:
                rows.append((w, r, n))
            else:
                walk(target, r, n, w)
    for root, mass in ROOTS:
        walk(root, F(0), 0, mass)
    assert sum(p for p, _, _ in rows) == 1
    return rows

def hinge_value(rows, eta, alpha):
    return eta + sum(p * max(-r - eta, F(0)) for p, r, _ in rows) / (1 - alpha)

def exact_tail(rows, alpha):
    # Tail fill differs from the hinge expression used to select/check eta.
    left, total = 1 - alpha, F(0)
    for p, r, _ in sorted(rows, key=lambda x: -x[1], reverse=True):
        used = min(left, p)
        total += used * (-r)
        left -= used
        if left == 0:
            return total / (1 - alpha)
    raise AssertionError('insufficient mass')

def eta_optimum(rows, alpha):
    candidates = sorted({-r for _, r, _ in rows})
    eta = min(candidates, key=lambda e: (hinge_value(rows, e, alpha), e))
    assert hinge_value(rows, eta, alpha) == exact_tail(rows, alpha)
    return eta

def objective(rows, kappa, price, alpha):
    return sum(p * r for p, r, _ in rows) - kappa * exact_tail(rows, alpha) - price * sum(p * n for p, _, n in rows)

def fixed_eta(rows, eta, kappa, price, alpha):
    return sum(p * r for p, r, _ in rows) - kappa * hinge_value(rows, eta, alpha) - price * sum(p * n for p, _, n in rows)

def occupancy_advantage(parent, candidate, eta, kappa, price):
    def terminal(reward):
        return reward - kappa * max(-reward - eta, F(0)) / (1 - ALPHA)
    @lru_cache(None)
    def value(s, prefix):
        return action_value(s, prefix, parent[AXIS[s]])
    def action_value(s, prefix, action):
        return sum(p * ((terminal(prefix + delta) if target is None else value(target, prefix + delta)) - price)
                   for p, target, delta in GRAPH[s][action])
    visits = defaultdict(F)
    def walk(s, prefix, mass):
        visits[s, prefix] += mass
        for p, target, delta in GRAPH[s][candidate[AXIS[s]]]:
            if target is not None:
                walk(target, prefix + delta, mass * p)
    for root, mass in ROOTS:
        walk(root, F(0), mass)
    return sum(mass * (action_value(s, prefix, candidate[AXIS[s]]) - value(s, prefix))
               for (s, prefix), mass in visits.items())

def checks():
    paths = {p: trajectories(p) for p in POLICIES}
    records = []
    for parent, candidate, kappa, price in product(POLICIES, POLICIES, KAPPAS, PRICES):
        old, new = paths[parent], paths[candidate]
        eta = eta_optimum(old, ALPHA)
        delta_fixed = fixed_eta(new, eta, kappa, price, ALPHA) - fixed_eta(old, eta, kappa, price, ALPHA)
        advantage = occupancy_advantage(parent, candidate, eta, kappa, price)
        delta_true = objective(new, kappa, price, ALPHA) - objective(old, kappa, price, ALPHA)
        assert advantage == delta_fixed and delta_true >= advantage
        if parent == candidate:
            assert delta_true == advantage == 0
        records.append({'parent': parent, 'candidate': candidate, 'kappa': str(kappa), 'price': str(price),
                        'eta': str(eta), 'occupancy_advantage': str(advantage),
                        'exact_J_difference': str(delta_true), 'identity': True, 'bound': True})
    return records

def witnesses():
    old = [(F(1), F(0), 0)]
    new = [(F(9, 10), F(1), 0), (F(1, 10), F(-5), 0)]
    eta, alpha = F(10), F(9, 10)
    delta = fixed_eta(new, eta, F(1), F(0), alpha) - fixed_eta(old, eta, F(1), F(0), alpha)
    actual = objective(new, F(1), F(0), alpha) - objective(old, F(1), F(0), alpha)
    error = objective(old, F(1), F(0), alpha) - fixed_eta(old, eta, F(1), F(0), alpha)
    assert (delta, actual, error) == (F(2, 5), F(-23, 5), F(10))
    assert actual >= delta - error
    result = {'approximate_eta': {'fixed_gain': str(delta), 'actual_gain': str(actual),
                                 'parent_eta_error': str(error), 'corrected_lower_bound': str(delta - error)}}
    eps, kappa = F(1, 16), F(4)
    exact = [(F(1), F(-2), 0)]
    shifted = [(F(1), F(-2) - eps, 0)]
    jloss = objective(exact, kappa, F(0), ALPHA) - objective(shifted, kappa, F(0), ALPHA)
    floss = fixed_eta(exact, F(0), kappa, F(0), ALPHA) - fixed_eta(shifted, F(0), kappa, F(0), ALPHA)
    assert jloss == (1 + kappa) * eps == F(5, 16)
    assert floss == (1 + kappa / (1 - ALPHA)) * eps == F(17, 16)
    result['tight_path_bounds'] = {'epsilon': str(eps), 'J_error': str(jloss), 'fixed_eta_error': str(floss)}
    precise = [(F(1, 2), F(0), 0), (F(1, 2), F(-1), 0)]
    collapsed = [(F(1), F(-1, 2), 0)]
    assert exact_tail(precise, F(1, 2)) == 1 and exact_tail(collapsed, F(1, 2)) == F(1, 2)
    result['fee_prefix_collapse'] = {'exact_CVaR': '1', 'collapsed_CVaR': '1/2', 'same_mean': '-1/2'}
    rows = [(F(1, 3), (F(1), F(0))), (F(2, 3), (F(0), F(1)))]
    losses = [sum(w * (1 - q[a]) for w, q in rows) for a in (0, 1)]
    assert losses == [F(2, 3), F(1, 3)]
    result['fixed_frontier_alias'] = {'action_losses': list(map(str, losses)), 'minimum': '1/3'}
    return result

def write_new(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()

def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
    signal.alarm(20)
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=False)
    source = Path(__file__).read_bytes()
    start = {'schema': 'wsp601614.exact-path-ndu.start.v1', 'source_sha256': hashlib.sha256(source).hexdigest(),
             'python': sys.version, 'model_calls': 0, 'new_worlds': 0, 'fixture_graphs': 1,
             'policy_count': 8, 'ordered_policy_pairs': 64, 'risk_prices': 4, 'call_prices': 2}
    write_new(output / 'START.json', encoded(start))
    try:
        records, examples = checks(), witnesses()
        assert len(records) == 512
        payload = ''.join(json.dumps(r, sort_keys=True) + '\n' for r in records).encode()
        write_new(output / 'CHECKS.jsonl', payload)
        result = {'schema': 'wsp601614.exact-path-ndu.result.v1', 'status': 'PASS_FIXED_FINITE_QUALIFICATION',
                  'exact_occupancy_identities': 512, 'global_eta_improvement_bounds': 512,
                  'witnesses': examples, 'source_sha256': start['source_sha256'],
                  'check_rows_sha256': hashlib.sha256(payload).hexdigest(),
                  'model_calls': 0, 'training_steps': 0, 'new_empirical_samples': 0,
                  'synthetic_fixture_graphs': 1, 'checkpoint_quality_claim': False}
        write_new(output / 'RESULT.json', encoded(result))
    except Exception as exc:
        write_new(output / 'FAILURE.json', encoded({'type': type(exc).__name__, 'message': str(exc),
                  'source_sha256': start['source_sha256']}))
        raise
    costs = {'schema': 'wsp601614.exact-path-ndu.costs.v1',
             'cpu_seconds_through_result_fsync': time.process_time() - started_cpu,
             'wall_seconds_through_result_fsync': time.monotonic() - started_wall,
             'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             'timing_excludes_interpreter_startup_and_imports': True}
    write_new(output / 'COSTS.json', encoded(costs))
    print(json.dumps({'status': result['status'], 'identities': 512, 'bounds': 512, 'costs': costs}), flush=True)

if __name__ == '__main__':
    main()
