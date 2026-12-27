"""Futility and two-stage selection with an exact finite-queue gate."""
from functools import cache
from math import comb
from random import Random
import json
from audit_batch import design, allowed


@cache
def screen(m, sunk, denom):
    # Minimum all-pass sample size, no error cushion. Charge all pilot costs,
    # also for rejected subgroups. One unique conditional draw.
    for s in range(1, m):
        g = 7 * (m - s) - 2 * s - sunk
        if g <= 0:
            break
        k0 = (g + 15) // 16
        if denom * comb(m - k0, s) <= comb(m, s):
            return s
    return 0


def run(groups, seed, strategy):
    rng = Random(seed)
    cost = probes = released = neg_roles = value = passed = bad = 0
    if strategy in ['per_role', 'futility']:
        for group in groups:
            size = len(group)
            s = design(size)
            if not s:
                continue
            threshold = max(j for j in range(s + 1) if allowed(size, s, j))
            draw = rng.sample(range(size), s)
            errors = used = 0
            for i in draw:
                used += 1
                errors += group[i]
                if strategy == 'futility' and errors > threshold:
                    break
            probes += used
            if used == s and allowed(size, s, errors):
                gain = 7 * (size - s) - 16 * (sum(group) - errors)
                value += gain
                passed += 1
                bad += int(gain <= 2 * s)
                neg_roles += int(gain < 0)
                released += size - s
    else:
        rest = []
        for i, group in enumerate(groups):
            pilot = 2 if strategy == 'pilot_pool' else 0
            draw = rng.sample(range(len(group)), pilot)
            probes += pilot
            if not any(group[h] for h in draw):
                rest.extend((i, value) for j, value in enumerate(group) if j not in draw)
        s = screen(len(rest), probes * 2, 20)
        if s:
            sample = rng.sample(range(len(rest)), s)
            for j in sample:
                probes += 1
                if rest[j][1]:
                    break
            else:
                passed = 1
                released = len(rest) - s
                by_role = [0] * len(groups)
                omit = set(sample)
                for j, (i, y) in enumerate(rest):
                    if j not in omit:
                        by_role[i] += 7 - 16 * y
                value = sum(by_role)
                bad = int(value <= 2 * probes)
                neg_roles = sum(v < 0 for v in by_role)
    cost = 2 * probes
    return [probes, released, value - cost, passed, bad, neg_roles]


def main():
    arms = ['per_role', 'futility', 'pool', 'pilot_pool']
    print(json.dumps({'arms': arms, 'columns': ['probes', 'released', 'net_ticks', 'accepted_units',
                                                'nonpositive_accepted_units', 'negative_gross_roles']}))
    for gi, size in enumerate([8, 32, 128, 256]):
        for wi, mode in enumerate(['stable', 'independent', 'mixed', 'clustered', 'one_bad', 'noisy']):
            base = 438150000 + gi * 10000 + wi * 1000
            rows = []
            for r in range(128):
                rng = Random(base + r)
                groups = []
                for role in range(6):
                    p = {'stable': 0, 'independent': 0.75, 'mixed': 0.75 if role >= 3 else 0,
                         'clustered': 0, 'one_bad': 0.75 if role == 5 else 0, 'noisy': 0.10}[mode]
                    labels = [int(rng.random() < p) for _ in range(size)]
                    if mode == 'clustered':
                        labels = [0] * (size // 2) + [1] * (size - size // 2)
                    groups.append(labels)
                draw_seed = base + r + 1000000
                scores = [run(groups, draw_seed, arm) for arm in arms]
                assert scores[0][1] == scores[1][1] and scores[0][3:] == scores[1][3:]
                assert scores[1][0] <= scores[0][0] and scores[1][2] >= scores[0][2]
                rows.append(scores)
            print(json.dumps({'mode': mode, 'size': size, 'seed_start': base, 'rows': rows,
                              'totals': [[sum(r[i][j] for r in rows) for j in range(6)]
                                         for i in range(4)]}, separators=(',', ':')))


if __name__ == '__main__':
    main()
