"""Small original algebra checks; no native execution, fitting data, or package tests."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import random


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def add(a, b, sign=1):
    return [[x + sign * y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def scale(a, factor):
    return [[x * factor for x in row] for row in a]


def product(a, b):
    return [[sum((x * y for x, y in zip(ar, bc)), F(0))
             for bc in transpose(b)] for ar in a]


def identity(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def solve(a, b):
    n, cols = len(a), len(b[0])
    work = [ar[:] + br[:] for ar, br in zip(a, b)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if work[i][j])
        work[j], work[pivot] = work[pivot], work[j]
        denom = work[j][j]
        work[j] = [x / denom for x in work[j]]
        for i in range(n):
            if i != j:
                factor = work[i][j]
                work[i] = [x - factor * y for x, y in zip(work[i], work[j])]
    return [row[n:n + cols] for row in work]


def maximum(a):
    return max(abs(x) for row in a for x in row)


def trunc_zero(value, denom):
    return value // denom if value >= 0 else -((-value) // denom)


def algebra_checks():
    retained = matrix([[1, 0, 1], [0, 1, 1], [1, 1, 1]])
    targets = matrix([[1, 0], [0, 1], [1, 1]])
    removed = matrix([[2, -1, 1], [-1, 2, 1]])
    removed_y = matrix([[2, -1], [-1, 2]])
    prior = matrix([[F(1, 4), 0], [0, F(-1, 4)], [F(1, 8), F(1, 8)]])
    lam = F(1, 3)
    mp = add(product(transpose(retained), retained), scale(identity(3), lam))
    np = add(product(transpose(retained), targets), scale(prior, lam))
    m = add(mp, product(transpose(removed), removed))
    n = add(np, product(transpose(removed), removed_y))
    u, up = solve(m, n), solve(mp, np)
    residual = add(removed_y, product(removed, u), -1)
    delta = add(up, u, -1)
    direct = scale(solve(mp, product(transpose(removed), residual)), -1)
    mx = solve(m, transpose(removed))
    block = add(identity(2), product(removed, mx), -1)
    low_rank = scale(product(mx, solve(block, residual)), -1)
    positive_inverse = add(identity(2), product(removed, solve(mp, transpose(removed))))
    assert delta == direct == low_rank
    assert product(block, positive_inverse) == identity(2)
    minors = [block[0][0], block[0][0] * block[1][1] - block[0][1] * block[1][0]]
    assert all(x > 0 for x in minors)

    x = matrix([[1, 2], [2, -1], [-1, 3]])
    y, transport = matrix([[1], [-1], [2]]), matrix([[2, 0], [0, 1]])
    z = product(x, transport)
    gram, rhs = product(transpose(x), x), product(transpose(x), y)
    moved_gram = product(product(transpose(transport), gram), transport)
    moved_rhs = product(transpose(transport), rhs)
    assert moved_gram == product(transpose(z), z)
    assert moved_rhs == product(transpose(z), y)
    lam, old_prior = F(1, 2), matrix([[F(1, 4)], [F(-1, 4)]])
    theta = solve(add(gram, scale(identity(2), lam)), add(rhs, scale(old_prior, lam)))
    new_prior = solve(transport, old_prior)
    metric = scale(product(transpose(transport), transport), lam)
    proper = solve(add(moved_gram, metric), add(moved_rhs, product(metric, new_prior)))
    naive = solve(add(moved_gram, scale(identity(2), lam)), add(moved_rhs, scale(new_prior, lam)))
    assert product(transport, proper) == theta
    naive_error = maximum(add(product(transport, naive), theta, -1))
    assert naive_error > 0
    error = matrix([[F(1, 10), 0], [0, F(-1, 20)], [F(1, 30), F(1, 40)]])
    true_z = add(z, error)
    true_gram, true_rhs = product(transpose(true_z), true_z), product(transpose(true_z), y)
    dg, db = add(true_gram, moved_gram, -1), add(true_rhs, moved_rhs, -1)
    expanded_dg = add(add(product(transpose(z), error), product(transpose(error), z)), product(transpose(error), error))
    assert dg == expanded_dg and db == product(transpose(error), y)
    true_matrix = add(true_gram, metric)
    true_fit = solve(true_matrix, add(true_rhs, product(metric, new_prior)))
    perturbation = solve(true_matrix, add(db, product(dg, proper), -1))
    assert add(true_fit, proper, -1) == perturbation
    anchor, t1, t2, unseen = matrix([[1, 0]]), matrix([[1], [0]]), matrix([[1], [3]]), matrix([[0, 1]])
    assert product(anchor, t1) == product(anchor, t2)
    assert product(unseen, add(t2, t1, -1)) == matrix([[3]])

    mean_old, new_old, target = matrix([[F(-1, 4), 2]]), matrix([[F(-1, 2), 3]]), matrix([[1, 0]])
    fraction = F(8) / (8 + F(1, 10))
    corrected = add(new_old, scale(add(target, mean_old, -1), fraction))
    claimed = add(add(new_old, mean_old, -1), scale(add(mean_old, target, -1), 1 - fraction))
    assert add(corrected, target, -1) == claimed
    assert corrected[0][1] > corrected[0][0]
    grams = {'in', 'sum', 'in sum'}
    old_table = {'a': {'sum'}, 'b': {'in', 'in order'}}
    reduced = {'a': {'sum'}, 'b': {'in order'}}
    old_hits = [a for a, phrases in old_table.items() if phrases & grams]
    new_hits = [a for a, phrases in reduced.items() if phrases & grams]
    assert len(old_hits) == 2 and new_hits == ['a']
    return {
        'deletion': {'exact_formula_error': maximum(add(delta, direct, -1)), 'block_formula_error': maximum(add(delta, low_rank, -1)), 'positive_block_leading_minors': minors},
        'transport': {'moment_identities_exact': True, 'transformed_metric_fit_exact': True, 'moment_perturbation_identity_exact': True, 'fit_perturbation_identity_exact': True, 'naive_isotropic_coefficient_error': naive_error, 'anchor_ambiguity_unseen_difference': 3, 'half_lattice_exact_gram_units': F(1, 4), 'half_lattice_quantized_gram_units': 1},
        'v3_correct_trigger_counterexample': {'exact_residual_identity': True, 'target_action_index': 0, 'candidate_scores': corrected[0], 'selected_action_index': 1},
        'antichain': {'old_matching_actions': old_hits, 'new_matching_actions': new_hits, 'exclusive_activation_can_expand': True},
    }


def integer_checks():
    s, d, actions = 1 << 24, 64, 8
    rng, cases, row_checks, largest = random.Random(731912), 0, 0, 0
    for draw in range(17):
        extreme = draw == 16
        features = [rng.choice([-8 * s, 8 * s]) if extreme else rng.randint(-s // 8, s // 8) for _ in range(d)]
        weights = [[rng.choice([-8 * s, 8 * s]) if extreme else rng.randint(-s // 16, s // 16) for _ in range(d)] for _ in range(actions + 2)]
        biases = [8 * s if extreme else rng.randint(-s // 4, s // 4) for _ in weights]
        if not extreme:
            weights[-1], biases[-1] = [0] * d, s // 8
        for choice in range(1 if extreme else 0, actions + 1):
            gate = int(choice > 0)
            h = [s * int(choice == a + 1) for a in range(actions)]
            expanded = features + [gate * x for x in features] + h + [gate * s]
            for row, (w, bias) in enumerate(zip(weights, biases)):
                packed = w + [-x for x in w] + [s * int(row == a) for a in range(actions)] + [-bias]
                accumulator = bias * s
                for value, coefficient in zip(expanded, packed):
                    accumulator += value * coefficient
                    largest = max(largest, abs(accumulator))
                    assert abs(accumulator) < (1 << 127)
                actual = trunc_zero(accumulator, s)
                old = trunc_zero(bias * s + sum(x * a for x, a in zip(features, w)), s)
                expected = old if not gate else (h[row] if row < actions else 0)
                assert actual == expected and abs(actual) <= 8 * s
                if row == actions + 1:
                    assert actual >= 0
                row_checks += 1
            cases += 1
    pairs = 0
    for a in range(-64, 65):
        for b in range(-64, 65):
            assert abs(trunc_zero(a, 16) - trunc_zero(b, 16)) <= (abs(a - b) + 15) // 16
            pairs += 1
    widths = [64]
    for _ in range(6):
        widths.append(2 * widths[-1] + actions + 1)
    assert widths == [(1 << t) * (64 + actions + 1) - (actions + 1) for t in range(7)]
    return {'scope': 'Python integer emulation of inspected native arithmetic; not a Rust execution', 'q24_scale': s, 'patch_cases': cases, 'patch_row_equalities': row_checks, 'maximum_observed_partial_accumulator': largest, 'universal_native_bound_below_2_pow_67': (8 + 64 * 4096) * s * s < (1 << 67), 'truncation_bound_exhaustive_small_scale_pairs': pairs, 'negative_one_native_division': trunc_zero(-1, s), 'negative_one_python_floor_division': -1 // s, 'dense_widths': widths, 'first_width_exceeding_4096_patch_index': 6}


def potential_checks():
    # Hypothetical values, not measurements; all units are declared toy utility.
    states = {'pooled': (F('0.60'), F('0.10'), F(0), 1), 'cheap': (F('0.60'), F('0.06'), F(0), 1), 'specialist': (F('0.70'), F('0.08'), F('0.01'), 2), 'bad_route': (F('0.59'), F('0.12'), F('0.02'), 2), 'too_large': (F('0.90'), F('0.20'), F(0), 3)}
    values = {name: quality - cpu - wire - F('0.01') * memory for name, (quality, cpu, wire, memory) in states.items()}
    feasible = {name for name, row in states.items() if row[-1] <= 2}
    route, eta, charge = ['pooled', 'cheap', 'specialist'], F('0.02'), F('0.005')
    for a, b in zip(route, route[1:]):
        assert b in feasible and values[b] - values[a] - charge >= eta
    steps = len(route) - 1
    assert values[route[-1]] - values[route[0]] >= steps * (eta + charge)
    bound = int((max(values[g] for g in feasible) - values[route[0]]) // eta)
    delta, rounds = F(1, 20), 1000
    spent = sum((delta / (t * (t + 1)) for t in range(1, rounds + 1)), F(0))
    assert spent + delta / (rounds + 1) == delta
    return {'scope': 'hypothetical finite-state mathematical example', 'values': values, 'capacity_rejected': ['too_large'], 'accepted_path': route, 'accepted_moves': steps, 'finite_improvement_bound': bound, 'summable_budget': {'delta': delta, 'prefix_rounds': rounds, 'prefix_spend': spent, 'remaining_tail': delta / (rounds + 1)}, 'quality_only_hoeffding_illustration': {'four_cluster_penalty': math.sqrt(2 * math.log(20) / 4), 'eight_cluster_penalty': math.sqrt(2 * math.log(20) / 8), 'v4_descriptive_accuracy_gain': 54 / 64, 'hypothetical_eight_cluster_lower_bound': 54 / 64 - math.sqrt(2 * math.log(20) / 8), 'iid_population_assumptions_established_for_v4': False}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new JSON path; existing files are never replaced')
    args = parser.parse_args()
    here, root = Path(__file__).resolve().parent, Path(__file__).resolve().parents[3]
    originals = [here / name for name in ['LEARNING_AND_WITHDRAWAL_THEORY.md', 'FINITE_ANCHOR_LIMITS.md', 'ANCHOR_PROTOCOL_V2.md', 'FEATURE_EXPANSION_PROTOCOL_V3.md', 'EXACT_PATCH_PROTOCOL_V4.md', 'anchor_edit_v2.py', 'feature_expansion_v3.py', 'exact_patch_v4.py']]
    originals += [root / 'codex-rs/hepta-neuron/src' / name for name in ['cell_head.rs', 'head_learning_contract.rs', 'head_ridge.rs', 'head_learning_ledger.rs', 'shared_encoder.rs']]
    result = {'schema': 'hepta.theory-formula-review.v1', 'python_version': platform.python_version(), 'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'reviewed_source_sha256': {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in originals}, 'algebra': algebra_checks(), 'integer': integer_checks(), 'potential': potential_checks(), 'all_assertions_passed': True}
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True, default=str)
        stream.write('\n')
    print(json.dumps({'all_assertions_passed': True, 'output': str(args.output), 'patch_cases': result['integer']['patch_cases'], 'output_bytes': args.output.stat().st_size}))


if __name__ == '__main__':
    main()
