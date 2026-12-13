"""Retrospective, fixed-budget, single-arm visibility on a historical numeric panel."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import mean, pstdev
import csv
import json

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent / 'rust' / 'intent.tsv'
Q = 1 << 32
STATES = ('easy', 'hard')
SEEDS = range(128)


def read_panel():
    raw = PANEL.read_bytes()
    assert sha256(raw).hexdigest() == 'ef303564208a85527d2cc060a9275ee2e30f3787ae226c0d742eb0af516a3339'
    result = defaultdict(dict)
    for line in raw.decode('ascii').splitlines():
        family, split, state, a, b, occurrence = line.split()
        assert family in ('bank', 'clinc') and split in ('val', 'test') and state in STATES
        assert a in ('0', '1') and b in ('0', '1')
        bucket = result[family, split, state]
        if split == 'val':
            assert len(occurrence) == 64 and bytes.fromhex(occurrence).hex() == occurrence
        else:
            assert str(len(bucket)) == occurrence
        assert occurrence not in bucket
        bucket[occurrence] = int(a), int(b)
    assert len(result) == 8 and sum(map(len, result.values())) == 7762
    return result


def train(items):
    assert len(items) == 48
    scores = [round(F(sum((50 * pair[arm] - arm) * (Q // 50) for pair in items.values()), 48))
              for arm in (0, 1)]
    gap = scores[1] - scores[0]
    return dict(n=len(items), q32=scores, greedy=int(gap > 0),
                guarded=int(48 * (gap - 2) > 2 * Q))


def assign(family, state, ids, k, seed):
    # The allocation function cannot access labels.
    def score(key):
        return sha256(f'cell-r10-support-v1|{family}|{state}|{seed}|{key}'.encode()).digest()
    shifted = set(sorted(ids, key=score)[:k])
    return {key: int((state == 'hard') != (key in shifted)) for key in ids}


def observed_only(log):
    """Sharp bounds and the design-based HT estimate without paired labels."""
    lower = upper = chosen = read = 0
    estimate = F(0)
    counts = []
    for state in STATES:
        sample = log[state]
        n = len(sample)
        arms = [[], []]
        for action, value in sample:
            arms[action].append(value)
            read += action
            chosen += value
            lower += value - 1 if action else -value
            upper += value if action else 1 - value
        counts.append([len(arm) for arm in arms])
        if all(arms):
            estimate += n * (F(sum(arms[1]), len(arms[1])) - F(sum(arms[0]), len(arms[0])))
    total = sum(map(len, log.values()))
    assert upper - lower == total
    minimum = min(min(cell) for cell in counts)
    return dict(hits=chosen, paid=read, delta_bounds=[lower, upper], counts=counts,
                min_cell=minimum, HT=float(estimate) if minimum else None)


def evaluate(test, plan):
    log = {s: [(arm, test[s][key][arm]) for key, arm in plan[s].items()] for s in STATES}
    return observed_only(log)


def kish_by_arm(counts):
    total = sum(map(sum, counts))
    result = []
    for arm in (0, 1):
        denominator = sum(F(sum(cell)**2, cell[arm]) for cell in counts)
        result.append(round(float(total**2 / denominator), 6))
    return result


def stats(values):
    return dict(mean=round(mean(values), 6), std=round(pstdev(values), 6),
                minimum=round(min(values), 6), maximum=round(max(values), 6))


def audit(family, panel, writer):
    strata = {s: train(panel[family, 'val', s]) for s in STATES}
    test = {s: panel[family, 'test', s] for s in STATES}
    easy, hard = (len(test[s]) for s in STATES)
    n = easy + hard
    assert easy >= hard >= 96
    delta = {s: sum(b - a for a, b in test[s].values()) for s in STATES}
    cheap = sum(a for s in STATES for a, _ in test[s].values())
    baseline = {}
    for mode in ('greedy', 'guarded'):
        plan = {s: dict.fromkeys(test[s], strata[s][mode]) for s in STATES}
        baseline[mode] = evaluate(test, plan)
        assert baseline[mode]['HT'] is None
    assert [strata[s]['guarded'] for s in STATES] == [0, 1]
    ref = baseline['guarded']
    assert ref['paid'] == hard and delta['hard'] == ref['hits'] - cheap
    assert (n, cheap, ref['hits'], hard, baseline['greedy']['paid']) == {
        'bank': (3072, 2712, 2780, 564, 3072), 'clinc': (4498, 4103, 4155, 618, 618),
    }[family]
    support = [min(easy - k, k, k, hard - k) for k in range(hard + 1)]
    assert max(support) == hard // 2 and support.index(max(support)) == hard // 2
    assert next(k for k, value in enumerate(support) if value >= 48) == 48
    experiments = {}
    for k in (48, hard // 2):
        losses, estimates = [], []
        for seed in SEEDS:
            plan = {s: assign(family, s, list(test[s]), k, seed) for s in STATES}
            obs = evaluate(test, plan)
            assert obs['counts'] == [[easy - k, k], [k, hard - k]]
            assert obs['min_cell'] == k and obs['paid'] == ref['paid']
            lo, hi = obs['delta_bounds']
            assert lo <= sum(delta.values()) <= hi
            gain = obs['hits'] - ref['hits']
            assert abs(gain) <= 2 * k
            estimates.append(obs['HT'])
            losses.append(-gain)
            trace = bytes(plan[s][key] for s in STATES for key in test[s])
            writer.writerow([family, k, seed, obs['paid'], obs['hits'], gain, round(obs['HT'], 6),
                             lo, hi, sha256(trace).hexdigest()])
        expected = k * (F(delta['hard'], hard) - F(delta['easy'], easy))
        experiments[k] = dict(counts=obs['counts'], pooled_ess=kish_by_arm(obs['counts']),
                              expected_loss=round(float(expected), 6), loss=stats(losses),
                              HT_delta=stats(estimates), worst_case_loss=2 * k)
    return dict(val=strata, test_counts=[easy, hard], cheap=cheap, paired_delta=delta,
                delta=sum(delta.values()), observed=baseline, exchange=experiments)


if __name__ == '__main__':
    panel = read_panel()
    with (HERE / 'replicates.csv').open('w', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['family', 'swaps', 'seed', 'paid', 'hits', 'vs_guard', 'ht_delta',
                         'delta_lower', 'delta_upper', 'action_sha256'])
        results = {family: audit(family, panel, writer) for family in ('bank', 'clinc')}
    (HERE / 'support.json').write_text(json.dumps(results, indent=2, sort_keys=True) + '\n')
    for family, result in results.items():
        print(family, result)
