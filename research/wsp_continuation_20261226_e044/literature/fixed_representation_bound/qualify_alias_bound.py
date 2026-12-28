"""One bounded exact qualification: toy occupancy certificates and static E6 words.

No scientific model imports, model prediction, data sampling, fitting or solver.
All arithmetic certificates use fractions of the supplied binary64 parameters.
"""
import argparse
import ast
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                       allow_nan=False, default=str) + '\n').encode()


def save(path, value):
    with path.open('xb') as stream:
        stream.write(canonical(value))


def check_primal(mu, transitions, classes, legal, bounds, x, z, integral=False):
    n = len(mu)
    pairs = {(s, a) for s in range(n) for a in legal[s]}
    class_pairs = {(classes[s], a) for s in range(n) for a in legal[s]}
    assert set(x) == set(transitions) == pairs and set(z) == class_pairs
    exact_values = list(mu) + list(bounds) + list(x.values()) + list(z.values())
    exact_values += [p for row in transitions.values() for p in row.values()]
    assert all(isinstance(value, (int, F)) for value in exact_values)
    assert all(value >= 0 for value in mu) and sum(mu) == 1
    assert len(classes) == len(bounds) == len(legal) == n
    for group in set(classes):
        members = [s for s in range(n) if classes[s] == group]
        actions = legal[members[0]]
        assert all(legal[s] == actions for s in members)
        assert sum(z[group, a] for a in actions) == 1
        assert all(z[group, a] >= 0 for a in actions)
        if integral:
            assert all(z[group, a] in (0, 1) for a in actions)
    for s in range(n):
        assert bounds[s] >= 0
        incoming = sum((p * x[t, b] for (t, b), row in transitions.items()
                        for target, p in row.items() if target == s), F(0))
        assert sum(x[s, a] for a in legal[s]) - incoming == mu[s]
        for a in legal[s]:
            assert 0 <= x[s, a] <= bounds[s] * z[classes[s], a]
            assert all(target > s and p >= 0 for target, p in transitions.get((s, a), {}).items())
            assert sum(transitions.get((s, a), {}).values()) <= 1
    return True


def check_dual(mu, transitions, classes, legal, bounds, costs, eta, beta, V, lam, u):
    pairs = {(s, a) for s in range(len(mu)) for a in legal[s]}
    assert set(costs) == set(lam) == set(transitions) == pairs and set(u) == set(classes)
    assert len(V) == len(mu) == len(bounds)
    values = list(mu) + list(bounds) + list(costs.values()) + list(lam.values()) + list(V) + list(u.values()) + [eta,beta]
    values += [p for row in transitions.values() for p in row.values()]
    assert all(isinstance(value, (int, F)) for value in values)
    assert all(bound >= 0 for bound in bounds)
    for s in range(len(mu)):
        for a in legal[s]:
            assert lam[s, a] >= 0
            remainder = V[s] - sum((p * V[t] for t, p in transitions.get((s, a), {}).items()), F(0))
            assert remainder + lam[s, a] >= costs[s, a]
    for group in set(classes):
        members = [s for s in range(len(mu)) if classes[s] == group]
        for a in legal[members[0]]:
            assert u[group] >= sum((bounds[s] * lam[s, a] for s in members), F(0))
    return sum((p * v for p, v in zip(mu, V)), F(0)) + sum(u.values()) - beta * eta


def policy_occupancy(mu, transitions, legal, actions):
    d = list(mu)
    x = {(s, a): F(0) for s in range(len(mu)) for a in legal[s]}
    for s, action in enumerate(actions):
        assert action in legal[s]
        x[s, action] = d[s]
        for t, probability in transitions.get((s, action), {}).items():
            assert t > s
            d[t] += probability * d[s]
    return x


def action_of_integral_z(classes, legal, z):
    return [next(a for a in legal[s] if z[classes[s], a] == 1) for s in range(len(classes))]


def universal_hit_bounds(mu, transitions, legal):
    bounds = []
    for target in range(len(mu)):
        hitting = [F(0)] * len(mu)
        for s in range(len(mu)-1, -1, -1):
            hitting[s] = F(1) if s == target else max(
                sum((p*hitting[t] for t,p in transitions[s,a].items()), F(0)) for a in legal[s])
        bounds.append(sum((mass*chance for mass,chance in zip(mu,hitting)), F(0)))
    return bounds


def cvar_loss(payoffs, tau):
    losses = sorted(-r for r, p in payoffs.items() if p > 0)
    return min(eta + sum((p * max(-r - eta, F(0)) for r, p in payoffs.items()), F(0)) / tau
               for eta in losses)


def metrics(payoffs, calls, beta, tau, cost):
    assert sum(payoffs.values()) == 1
    mean = sum((r * p for r, p in payoffs.items()), F(0))
    risk = cvar_loss(payoffs, tau)
    return {'mean': mean, 'CVaR': risk, 'calls': calls, 'J': mean - beta * risk - cost * calls}


def exact_rank(matrix):
    rows = [list(row) for row in matrix]
    original_rows = list(range(len(rows)))
    pivots = []
    chosen_rows = []
    pivot_row = 0
    for column in range(len(rows[0])):
        available = next((i for i in range(pivot_row, len(rows)) if rows[i][column]), None)
        if available is None:
            continue
        rows[pivot_row], rows[available] = rows[available], rows[pivot_row]
        original_rows[pivot_row], original_rows[available] = original_rows[available], original_rows[pivot_row]
        factor = rows[pivot_row][column]
        rows[pivot_row] = [x / factor for x in rows[pivot_row]]
        for i in range(pivot_row + 1, len(rows)):
            multiple = rows[i][column]
            if multiple:
                rows[i] = [a - multiple * b for a, b in zip(rows[i], rows[pivot_row])]
        pivots.append(column)
        chosen_rows.append(original_rows[pivot_row])
        pivot_row += 1
        if pivot_row == len(rows):
            break
    return len(pivots), pivots, chosen_rows


def determinant(matrix):
    rows = [list(row) for row in matrix]
    value = F(1)
    for column in range(len(rows)):
        pivot = next((i for i in range(column, len(rows)) if rows[i][column]), None)
        if pivot is None:
            return F(0)
        if pivot != column:
            rows[column], rows[pivot] = rows[pivot], rows[column]
            value = -value
        factor = rows[column][column]
        value *= factor
        for i in range(column + 1, len(rows)):
            multiple = rows[i][column] / factor
            for j in range(column + 1, len(rows)):
                rows[i][j] -= multiple * rows[column][j]
            rows[i][column] = F(0)
    return value


def toy_qualification(fixture):
    beta, tau, call_cost = map(F, (fixture['beta'], fixture['tail_probability'], fixture['call_cost']))
    mu = list(map(F, fixture['mu']))
    rewards = [list(map(F, row)) for row in fixture['payoffs']]
    eta_set = list(map(F, fixture['complete_loss_support']))
    assert eta_set == sorted({-r for row in rewards for r in row})
    classes = [0, 0]
    legal = [(0, 1), (0, 1)]
    transitions = {(s, a): {} for s in range(2) for a in legal[s]}
    assert universal_hit_bounds(mu, transitions, legal) == [F(1,2), F(1,2)]
    policies = []
    for actions in itertools.product((0, 1), repeat=2):
        x = policy_occupancy(mu, transitions, legal, actions)
        pmf = defaultdict(F)
        for s, action in enumerate(actions):
            pmf[rewards[s][action]] += mu[s]
        row = {'actions': actions, **metrics(pmf, F(1), beta, tau, call_cost)}
        row['alias_constant'] = actions[0] == actions[1]
        policies.append(row)
        if row['alias_constant']:
            z = {(0, a): F(int(a == actions[0])) for a in legal[0]}
            check_primal(mu, transitions, classes, legal, mu, x, z, integral=True)
            recovered = action_of_integral_z(classes, legal, z)
            assert tuple(recovered) == actions
            assert policy_occupancy(mu, transitions, legal, recovered) == x
    alias_opt = max(row['J'] for row in policies if row['alias_constant'])
    full_opt = max(row['J'] for row in policies)
    assert alias_opt == F(49, 100) and full_opt == F(31, 25)
    assert full_opt - alias_opt == F(3, 4)
    certificates = []
    omitted_term_rejected = False
    for eta in eta_set:
        costs = {(s, a): r - beta / tau * max(-r - eta, F(0)) - call_cost
                 for s, row in enumerate(rewards) for a, r in enumerate(row)}
        low, high = min(costs.values()), max(costs.values())
        delta = high - low
        z = {(0, a): F(1, 2) for a in legal[0]}
        tight_x = {(s, a): F(1, 4) for s in range(2) for a in legal[s]}
        tight_M = [F(1, 2), F(1, 2)]
        check_primal(mu, transitions, classes, legal, tight_M, tight_x, z)
        V = [low, low]
        lam = {(s, a): costs[s, a] - low for s in range(2) for a in legal[s]}
        u = {0: delta / 2}
        tight_dual = check_dual(mu, transitions, classes, legal, tight_M, costs, eta, beta, V, lam, u)
        tight_primal = sum((costs[k] * v for k, v in tight_x.items()), F(0)) - beta * eta
        assert tight_primal == tight_dual
        integral_value = max(sum((mu[s] * costs[s, action] for s in range(2)), F(0)) - beta * eta for action in legal[0])
        assert integral_value == tight_dual
        try:
            check_dual(mu, transitions, classes, legal, tight_M, costs, eta, beta, V, lam, {0: F(0)})
        except AssertionError:
            omitted_term_rejected = True
        else:
            raise AssertionError('invalid missing-class-penalty certificate was accepted')
        loose_x = {(0, 0): F(1, 2), (0, 1): F(0), (1, 0): F(0), (1, 1): F(1, 2)}
        loose_M = [F(1), F(1)]
        check_primal(mu, transitions, classes, legal, loose_M, loose_x, z)
        loose_primal = sum((costs[k] * v for k, v in loose_x.items()), F(0)) - beta * eta
        loose_lam = {key: F(0) for key in costs}
        loose_dual = check_dual(mu, transitions, classes, legal, loose_M, costs, eta, beta, [high, high], loose_lam, {0: F(0)})
        assert loose_primal == loose_dual
        assert all(loose_x[s, a] != mu[s] * z[0, a] for s in range(2) for a in legal[s])
        certificates.append({'eta': eta, 'tight_M': tight_M, 'costs': [[costs[s, a] for a in legal[s]] for s in range(2)],
            'tight_primal_x': [[tight_x[s, a] for a in legal[s]] for s in range(2)],
            'z': [z[0, a] for a in legal[0]], 'tight_dual_V': V,
            'tight_dual_lambda': [[lam[s, a] for a in legal[s]] for s in range(2)], 'tight_dual_u': u[0],
            'tight_primal': tight_primal, 'tight_dual': tight_dual, 'MILP_integer_optimum': integral_value,
            'loose_M': loose_M, 'loose_primal_x': [[loose_x[s, a] for a in legal[s]] for s in range(2)],
            'loose_dual_V': [high, high], 'loose_dual_lambda': [[F(0)]*2 for _ in range(2)], 'loose_dual_u': F(0),
            'loose_primal': loose_primal, 'loose_dual': loose_dual})
    assert max(c['tight_dual'] for c in certificates) == alias_opt
    assert max(c['loose_dual'] for c in certificates) == full_opt
    assert next(c['loose_dual'] for c in certificates if c['eta'] == 0) == F(99, 100) < full_opt

    # A two-decision DAG proves why baseline occupancy is not a universal M.
    m = [F(1), F(0)]
    cls = [0, 1]
    acts = [(0, 1), (0,)]
    edges = {(0, 0): {}, (0, 1): {1: F(1)}, (1, 0): {}}
    assert universal_hit_bounds(m, edges, acts) == [F(1),F(1)]
    old_actions = [0, 0]
    candidate_actions = [1, 0]
    old_x = policy_occupancy(m, edges, acts, old_actions)
    candidate_x = policy_occupancy(m, edges, acts, candidate_actions)
    old_M = [sum(old_x[s, a] for a in acts[s]) for s in range(2)]
    z = {(0, 0): F(0), (0, 1): F(1), (1, 0): F(1)}
    check_primal(m, edges, cls, acts, [F(1), F(1)], candidate_x, z, integral=True)
    rejected = False
    try:
        check_primal(m, edges, cls, acts, old_M, candidate_x, z, integral=True)
    except AssertionError:
        rejected = True
    assert rejected and old_M == [1, 0]
    assert policy_occupancy(m, edges, acts, action_of_integral_z(cls, acts, z)) == candidate_x
    return {'policies': policies, 'alias_policy_count': 2, 'full_state_policy_count': 4,
            'alias_optimal_J': alias_opt, 'full_state_optimal_J': full_opt, 'gap': full_opt-alias_opt,
            'fixed_eta_certificates': certificates, 'dual_missing_u_negative_control_rejected': omitted_term_rejected,
            'eta_support_omission_negative_control': {'eta_0_only_bound': F(99,100), 'actual_full_J': full_opt, 'is_valid_upper_bound': False},
            'old_occupancy_negative_control': {'baseline_occupancies': old_M, 'candidate_occupancies': [F(1),F(1)],
                'invalid_M_rejects_legal_policy': rejected, 'correct_bound_M': [F(1),F(1)]}}


def e6_structure(raw, source_raw):
    model = json.loads(gzip.decompress(raw))
    network = model['network']
    w1, b1, w2, b2 = (network[key] for key in ('w1', 'b1', 'w2', 'b2'))
    assert len(w1) == len(b1) == 48 and all(len(row) == 85 for row in w1)
    assert len(w2) == len(b2) == 4 and all(len(row) == 48 for row in w2)
    scalars = [v for row in w1 for v in row] + list(b1) + [v for row in w2 for v in row] + list(b2)
    assert len(scalars) == 4324 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in scalars)
    W1 = [list(map(F, map(float, row))) for row in w1]
    B1 = list(map(F, map(float, b1)))
    W2 = [list(map(F, map(float, row))) for row in w2]
    fee_zero = all(row[3] == 0 for row in W1)
    belief_zero_indices = [j for j, value in enumerate(W2[3]) if value == 0]
    all_head_zero_columns = [j for j in range(48) if all(W2[i][j] == 0 for i in range(4))]
    rank, pivots, pivot_rows = exact_rank(W2)
    minor = [[W2[i][j] for j in pivots] for i in pivot_rows]
    det = determinant(minor)
    leibniz = sum(((-1)**sum(order[i]>order[j] for i in range(rank) for j in range(i+1,rank)) *
                  math.prod((minor[i][order[i]] for i in range(rank)), start=F(1))
                  for order in itertools.permutations(range(rank))), F(0))
    assert det == leibniz
    assert 1 <= rank <= 4 and det != 0
    affine = [row + [bias] for row, bias in zip(W1, B1)]
    equal = []
    opposite = []
    word_equal = []
    for i, j in itertools.combinations(range(48), 2):
        if affine[i] == affine[j]: equal.append([i, j])
        if affine[i] == [-value for value in affine[j]]: opposite.append([i, j])
        left = b''.join(struct.pack('<d', float(v)) for v in w1[i] + [b1[i]])
        right = b''.join(struct.pack('<d', float(v)) for v in w1[j] + [b1[j]])
        if left == right: word_equal.append([i, j])
    constant_rows = [i for i, row in enumerate(W1) if all(value == 0 for value in row)]
    legacy = ast.parse(source_raw['legacy_task.py'])
    feature = next(node for node in legacy.body if isinstance(node, ast.FunctionDef) and node.name == 'public_features')
    assignment = next(node for node in feature.body if isinstance(node, ast.Assign) and any(isinstance(t,ast.Name) and t.id=='v' for t in node.targets))
    item = assignment.value.elts[3]
    assert isinstance(item, ast.Subscript) and isinstance(item.value, ast.Name) and item.value.id == 'state'
    assert isinstance(item.slice, ast.Constant) and item.slice.value == 'charges'
    assert fee_zero and not belief_zero_indices and not all_head_zero_columns
    return {'checkpoint': pin(raw), 'network_shape': {'w1':[48,85],'b1':[48],'w2':[4,48],'b2':[4]},
            'finite_network_parameter_words': 4324, 'w1_fee_column_index':3, 'w1_fee_column_all_exact_zero': fee_zero,
            'feature_index_3_is_charges_AST_verified': True, 'belief_w2_row_3_zero_indices': belief_zero_indices,
            'all_head_zero_columns': all_head_zero_columns, 'w2_exact_rational_rank':rank,
            'rank_witness_minor_columns':pivots,'rank_witness_minor_rows':pivot_rows,'rank_witness_minor_determinant':det,
            'rank_minor_gaussian_and_leibniz_equal':True,
            'hidden_affine_pair_count_checked':1128,'hidden_affine_exact_equal_pairs':equal,
            'hidden_affine_exact_opposite_pairs':opposite,'hidden_affine_binary64_word_equal_pairs':word_equal,
            'constant_hidden_affine_rows':constant_rows,'Actor_forward_calls':0,
            'limitations':'These static patterns do not establish complete functional irreducibility, a minimal network width, or actual reachable-state alias losses.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--result', type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (8,8))
    resource.setrlimit(resource.RLIMIT_AS, (256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    signal.alarm(15)
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == protocol['qualification_source']
    fixture_raw = args.fixture.read_bytes()
    assert pin(fixture_raw) == protocol['fixture']
    source_raw = {name:(args.source_root/name).read_bytes() for name in protocol['upstream_sources']}
    assert {name:pin(value) for name,value in source_raw.items()} == protocol['upstream_sources']
    raw = args.checkpoint.read_bytes()
    assert pin(raw) == protocol['checkpoint']
    toy = toy_qualification(json.loads(fixture_raw))
    structure = e6_structure(raw, source_raw)
    assert not any(name == key or name.startswith(key+'.') for name in sys.modules for key in ('numpy','scipy','torch','joint_deploy'))
    result = {'schema':'hepta-fixed-representation-upper-bound-exact-qualification-v1','status':'PASS',
              'protocol':pin(protocol_raw),'qualification_source':protocol['qualification_source'],
              'fixture':protocol['fixture'],'upstream_sources':protocol['upstream_sources'],
              'toy':toy,'E6_structure':structure,
              'counts':{'real_Actor_calls':0,'sampled_worlds':0,'fits':0,'LP_or_MILP_solver_calls':0,
                        'v6_TRAIN_reads':0,'v6_TEST_reads':0,'network_calls':0,'checkpoint_file_reads':1,
                        'toy_full_state_policies':4,'toy_alias_policies':2,'toy_eta_values':2},
              'limits_enforced':{'CPU_seconds':[8,8],'wall_alarm_seconds':15,'AS_bytes':256<<20,'FSIZE_bytes':2<<20},
              'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
              'max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'python':sys.version.split()[0],
              'scope':'Toy exact certificates and pinned static E6 weights only; no real-DAG upper bound or quality improvement measured.'}
    save(args.result,result)
    print(json.dumps({'status':'PASS','alias_J':str(toy['alias_optimal_J']),'full_J':str(toy['full_state_optimal_J']),
                      'gap':str(toy['gap']),'w2_rank':structure['w2_exact_rational_rank'],
                      'CPU_seconds':result['CPU_seconds'],'science_runs':0}),flush=True)
    signal.alarm(0)


if __name__ == '__main__':
    main()
