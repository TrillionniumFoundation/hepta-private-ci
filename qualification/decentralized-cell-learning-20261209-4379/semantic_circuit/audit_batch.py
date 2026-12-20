"""Finite committed work queue: gain-gated transfer under arbitrary shift."""
from functools import cache
from math import comb
from random import Random
import json


@cache
def allowed(M, s, k):
    # Exactly s uniform probes among M distinct commitments; k observed errors.
    # Gain ticks = 7 per remaining case -16 per remaining error -2 per probe.
    # First bad total K (gain<=0). Tail under null decreases with K.
    if not (0 <= k <= s < M):
        raise ValueError('unsupported count')
    g = 7 * (M - s) - 2 * s
    if g <= 0:
        return False
    null = k + (g + 15) // 16
    count = sum(comb(null, j) * comb(M - null, s - j) for j in range(k + 1))
    return 120 * count <= comb(M, s)


@cache
def design(M):
    # First affordable all-pass test plus an equal-sized cushion for noisy labels.
    # One fixed draw. Never stop on observed success.
    minimum = next((s for s in range(1, M) if allowed(M, s, 0)), None)
    if minimum is None:
        return 0
    return 2 * minimum if 2 * minimum < M and allowed(M, 2 * minimum, 0) else minimum


def exact_checks():
    max_ratio = (0, 1)
    populations = 0
    for m in range(1, 257):
        s = design(m)
        for K in range(m + 1):
            populations += 1
            if s == 0:
                continue
            bad = sum(comb(K, k) * comb(m - K, s - k)
                      for k in range(max(0, s - m + K), min(s, K) + 1)
                      if allowed(m, s, k) and 7 * (m - s) - 16 * (K - k) - 2 * s <= 0)
            den = comb(m, s)
            assert 120 * bad <= den
            if bad * max_ratio[1] > den * max_ratio[0]:
                max_ratio = bad, den
    return {'population_sizes_and_bad_counts': populations, 'max_bad_acceptance_fraction': max_ratio}


def trial(seed, m, mode):
    rng = Random(seed)
    # Three candidate paired routes, six directed roles. All observations on
    # the common support agree, queued keys lie beyond that support. In the
    # changed regime, errors are clustered, not shuffled before inclusion.
    result = [0] * 10
    s = design(m)
    for role in range(6):
        if mode == 'stable':
            labels = [0] * m
        elif mode == 'independent':
            labels = [int(rng.randrange(4) != 0) for _ in range(m)]
        elif mode == 'mixed':
            labels = [int(rng.randrange(4) != 0) if role >= 3 else 0 for _ in range(m)]
        elif mode == 'clustered':
            labels = [0] * (m // 2) + [1] * (m - m // 2)
        else:
            raise ValueError(mode)
        K = sum(labels)
        sealed = rng.sample(range(m), s)
        k = sum(labels[j] for j in sealed)
        take = bool(s and allowed(m, s, k))
        gain = (7 * (m - s) - 16 * (K - k) if take else 0) - 2 * s
        # Prefix control has no statistical validity; measured to expose bias.
        kp = sum(labels[:s])
        prefix = bool(s and allowed(m, s, kp))
        prefix_gain = (7 * (m - s) - 16 * (K - kp) if prefix else 0) - 2 * s
        naive = 7 * m - 16 * K
        row = [naive, max(0, naive), s, int(take), (m - s) * int(take), gain,
               int(take and gain <= 0), prefix_gain, int(prefix and prefix_gain <= 0), int(s == 0)]
        result = [x + y for x, y in zip(result, row, strict=True)]
    return result


def main():
    print(json.dumps({'schema': 'hepta.finite-transfer-gate.v1', 'exact': exact_checks(),
                      'units': '1/8; abstain 0, success 1 or failure -1, cost 1/8 per use, 1/4 per probe',
                      'columns': ['naive', 'truth_oracle_without_probes', 'probes', 'adopted_roles',
                                  'released', 'net', 'nonpositive_adopted', 'prefix_net',
                                  'prefix_nonpositive_adopted', 'infeasible_roles']}))
    for gi, m in enumerate([8, 32, 128, 256]):
        for wi, mode in enumerate(['stable', 'independent', 'mixed', 'clustered']):
            base = 438050000 + gi * 10000 + wi * 1000
            runs = [trial(base + k, m, mode) for k in range(128)]
            print(json.dumps({'queued_per_role': m, 'mode': mode, 'seed_start': base, 's': design(m),
                              'totals': [sum(z) for z in zip(*runs, strict=True)],
                              'false_worlds': sum(row[6] > 0 for row in runs), 'rows': runs},
                             separators=(',', ':')))


if __name__ == '__main__':
    main()
