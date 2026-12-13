"""Finite-population calculations for two masks over the same purchases."""
from fractions import Fraction as F
from itertools import combinations, product
from math import sqrt
import csv
import json
from support import HERE, STATES, SEEDS, assign, read_panel, stats


def covariance(x, y):
    n = len(x)
    return (sum(a * b for a, b in zip(x, y)) - F(sum(x) * sum(y), n)) / (n - 1)


def variance(x):
    return covariance(x, x)


def beta(rows):
    cheap, paid = zip(*rows)
    v = variance(cheap)
    return max(F(0), min(F(1), covariance(cheap, paid) / v)) if v else F(0)


def theory(pairs, m, b):
    """Uniform sample of exactly m of n rows, conditional on this population."""
    n = len(pairs)
    x, y = zip(*pairs)
    if b is None:
        return n*n * (variance(y)/m + variance(x)/(n-m)
                      - variance([a-c for a, c in pairs])/n)
    residuals = [v-b*u for u, v in pairs]
    return n*n * variance(residuals) * (F(1, m)-F(1, n))


def estimate(visible, b):
    # Paid outcomes on unpurchased rows never enter this function.
    n = len(visible)
    audited = [(x, y) for x, y in visible if y is not None]
    m = len(audited)
    paid_total = F(n * sum(y for _, y in audited), m)
    if b is None:
        assert all(x is None for x, _ in audited)
        return paid_total - F(n * sum(x for x, y in visible if y is None), n-m)
    assert all(x is not None for x, _ in audited)
    return paid_total - b*F(n * sum(x for x, _ in audited), m) + (b-1)*sum(x for x, _ in visible)


def mask(pairs, selected, b):
    return [(x if not use or b is not None else None, y if use else None)
            for (x, y), use in zip(pairs, selected, strict=True)]


def exhaustive():
    checks = 0
    for n in range(2, 5):
        for pairs in product(((0, 0), (0, 1), (1, 0), (1, 1)), repeat=n):
            delta = sum(y-x for x, y in pairs)
            for m in range(1, n):
                for b in (None, F(0), F(1), F(2, 3)):
                    estimates = []
                    for subset in combinations(range(n), m):
                        visible = mask(pairs, [i in subset for i in range(n)], b)
                        estimates.append(estimate(visible, b))
                    assert sum(estimates) == delta * len(estimates)
                    assert sum((z-delta)**2 for z in estimates) / len(estimates) == theory(pairs, m, b)
                    checks += 1
    return checks


def run():
    panel = read_panel()
    output = dict(exhaustive=exhaustive())
    old = {}
    with (HERE/'replicates.csv').open() as f:
        for row in csv.DictReader(f):
            if row['swaps'] == '48':
                old[row['family'], int(row['seed'])] = float(row['ht_delta'])
    with (HERE/'visible.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['family', 'seed', 'selected_only', 'paired', 'control'])
        for family in ('bank', 'clinc'):
            test = {s: panel[family, 'test', s] for s in STATES}
            slopes = {s: beta(list(panel[family, 'val', s].values())) for s in STATES}
            methods = dict(selected_only=dict.fromkeys(STATES, None),
                           paired=dict.fromkeys(STATES, F(1)), control=slopes)
            values = {k: [] for k in methods}
            for seed in SEEDS:
                assigned = {s: assign(family, s, list(test[s]), 48, seed) for s in STATES}
                for name, slope in methods.items():
                    total = F(0)
                    for s in STATES:
                        visible = mask(test[s].values(), assigned[s].values(), slope[s])
                        total += estimate(visible, slope[s])
                    values[name].append(round(float(total), 6))
                assert old[family, seed] == values['selected_only'][-1]
                writer.writerow([family, seed, *(values[k][-1] for k in methods)])
            summary = dict(slopes={s: str(slopes[s]) for s in STATES})
            for name, slope in methods.items():
                v = sum(theory(list(test[s].values()), sum(assigned[s].values()), slope[s])
                        for s in STATES)
                summary[name] = dict(sd_exact=round(sqrt(v), 6), simulated=stats(values[name]),
                                     nonpositive=sum(x <= 0 for x in values[name]))
            output[family] = summary
    (HERE/'variance.json').write_text(json.dumps(output, indent=2, sort_keys=True)+'\n')
    return output


if __name__ == '__main__':
    print(run())
