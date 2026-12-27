"""Uniform false-link budgets, nested observation masks and an explicit shift control."""

from itertools import combinations
from random import Random
import json

EDGES = tuple(combinations(range(6), 2))
ARMS = ('any_agreement', 'mask_pack', 'persistent', 'oracle')
COLUMNS = ('correct', 'wrong', 'abstain', 'net', 'true_edges', 'false_edges',
           'any_false', 'conflicting_queries', 'false_transfers', 'eligible_edges')


def planned(stats, d):
    # DP over sparse exact integer costs. Maximize gross directed label
    # opportunities; do not use output agreement or the true matching.
    cap = 4**d // 20
    best = {0: (0, ())}
    for edge, (overlap, opportunity) in stats.items():
        charge = 4**(d - overlap)
        if not opportunity or charge > cap:
            continue
        nxt = best.copy()
        for cost, (value, prev) in best.items():
            updated = cost + charge
            if updated <= cap:
                option = (value + opportunity, prev + (edge,))
                if updated not in nxt or option[0] > nxt[updated][0]:
                    nxt[updated] = option
        best = nxt
    c = max(best, key=lambda t: (best[t][0], -t))
    edges = best[c][1]
    assert sum(4**(d - stats[e][0]) for e in edges) == c <= cap
    return set(edges)


def propose(training, d):
    masks = [set(t) for t in training]
    info = {(a, b): (len(masks[a] & masks[b]), len(masks[a] ^ masks[b])) for a, b in EDGES}
    plan = {'any_agreement': {e for e, (m, v) in info.items() if m and v},
            'mask_pack': planned(info, d),
            'persistent': {e for e, (m, v) in info.items() if 4**m >= 20 * len(EDGES) and v}}
    proposals = {}
    for arm, eligible in plan.items():
        accepted = {(a, b) for a, b in eligible if all(
            training[a][x] == training[b][x] for x in masks[a] & masks[b])}
        proposals[arm] = (accepted, len(eligible))
    return proposals


def score(training, truth, actual, edges, eligible):
    correct = wrong = abstain = conflict = contaminated = 0
    by_role = [[] for _ in training]
    for a, b in sorted(edges):
        by_role[a].append(b)
        by_role[b].append(a)
    for i in range(6):
        for symbol, y in enumerate(truth[i]):
            if symbol in training[i]:
                continue
            senders = [j for j in by_role[i] if symbol in training[j]]
            answers = {training[j][symbol] for j in senders}
            if len(answers) != 1:
                abstain += 1
                conflict += int(len(answers) > 1)
                continue
            contaminated += any(tuple(sorted((i, j))) not in actual for j in senders)
            if y in answers:
                correct += 1
            else:
                wrong += 1
    return [correct, wrong, abstain, correct - wrong, len(edges & actual),
            len(edges - actual), int(bool(edges - actual)), conflict, contaminated, eligible]


def simulate(seed, n, ds, mode):
    rng = Random(seed)
    ids = list(range(6))
    rng.shuffle(ids)
    pairs = 0 if mode == 'shift' else mode
    actual = {tuple(sorted(ids[j:j + 2])) for j in range(0, 2 * pairs, 2)}
    truth = [[rng.randrange(4) for _ in range(n)] for _ in range(6)]
    for a, b in actual:
        truth[b] = truth[a].copy()
    orders = [rng.sample(range(n), n) for _ in range(6)]
    if mode == 'shift':
        # All roles have a shared observed core, distinct remaining keys.
        # The structural target is globally shared roles, not common subdomains.
        core = n // 2
        for i in range(6):
            truth[i][:core] = truth[0][:core]
            orders[i] = list(range(core)) + rng.sample(range(core, n), n - core)
    results = []
    for d in ds:
        training = [{k: truth[i][k] for k in orders[i][:d]} for i in range(6)]
        props = propose(training, d)
        props['oracle'] = ({(a, b) for a, b in actual if training[a].keys() != training[b].keys()},
                           len(actual))
        scores = [score(training, truth, actual, *props[arm]) for arm in ARMS]
        assert all(sum(s[:3]) == 6 * (n - d) for s in scores)
        assert scores[-1][1] == 0 and scores[-1][5] == 0
        results.append(scores)
    return results


def main():
    print(json.dumps({'schema': 'hepta.role-edge-risk.v1', 'arms': ARMS, 'columns': COLUMNS,
                      'repetitions': 128, 'new_user_or_model_tasks': 0}))
    groups = [(6, [1, 2, 3, 4, 5]), (24, [4, 8, 12, 16, 20])]
    for gi, (size, ds) in enumerate(groups):
        for wi, mode in enumerate([0, 1, 2, 3, 'shift']):
            base = 437950000 + 10000 * gi + 1000 * wi
            runs = [simulate(base + k, size, ds, mode) for k in range(128)]
            totals = [[[sum(r[j][a][i] for r in runs) for i in range(len(COLUMNS))]
                       for a in range(len(ARMS))] for j in range(len(ds))]
            ever = [sum(any(s[a][6] for s in r) for r in runs) for a in range(len(ARMS))]
            print(json.dumps({'symbol_count': size, 'observed_per_role': ds, 'mode': mode,
                              'seed_start': base, 'totals_by_density': totals,
                              'worlds_with_any_false_across_snapshots': ever, 'rows': runs},
                             separators=(',', ':')))


if __name__ == '__main__':
    main()
