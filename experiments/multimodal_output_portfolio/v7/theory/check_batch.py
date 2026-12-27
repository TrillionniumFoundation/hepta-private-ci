"""Check request-wise and correlated 32-request portfolios using the standard library.
Optional arguments: paths to the v7 split.json and portfolio.json aggregates.
"""
import json
from itertools import product
from math import exp, fsum, log
from pathlib import Path
import sys

N, K = 32, 16


def take(gain, k):
    return set(sorted(range(len(gain)), key=lambda i: (-gain[i], i))[:k])


def request():
    # Each entry is an exponential moment. Text must be updated. Other bits
    # denote audio, image and video. A paid signal has two equiprobable values.
    masks = range(1, 16, 2)
    early = [90 + i % 3 for i in range(N)]

    def moment(i, y, m):
        desired = (1, 15)[y]
        sync = bool(m & 4) != bool(m & 8)
        return early[i] - i - 1 + 2 * (desired ^ m).bit_count() + 3 * sync

    def policy(perturb):
        base = [x + perturb * (-1)**i for i, x in enumerate(early)]
        choice, gains = [], []
        for i in range(N):
            def price(y, m):
                return moment(i, y, m) + perturb * (-1)**(i + m // 2)

            branch = [min(masks, key=lambda m: price(y, m)) for y in (0, 1)]
            choice.append(branch)
            gains.append(base[i] - sum(price(y, m) for y, m in enumerate(branch)) / 2)
        chosen = take(gains, K)
        realized = fsum(sum(moment(i, y, choice[i][y]) for y in (0, 1)) / 2
                        if i in chosen else early[i] for i in range(N))
        return chosen, gains, realized

    optimal, gain, best = policy(0)
    threshold = sorted(gain, reverse=True)[K - 1]
    dual = threshold * K + sum(max(0, x - threshold) for x in gain)
    assert sum(early) - best == dual
    # Force masks to be committed before observing the paid signal.
    committed = [early[i] - min((moment(i, 0, m) + moment(i, 1, m)) / 2
                               for m in masks) for i in range(N)]
    loss = sum(early) - sum(committed[i] for i in take(committed, K))
    noisy, _, achieved = policy(2)
    assert loss > best and 0 < achieved - best <= 4 * N and noisy != optimal
    # An all-head acquisition target and the optimal post-observation menu
    # need not agree about the best row. Each row has two possible signals.
    signals = [[(4, 5), (4, 5)], [(12, 1), (2, 14)]]
    fixed = [a - sum(m[0] for m in ys) / 2 for a, ys in zip((8, 10), signals)]
    live = [a - sum(min(m) for m in ys) / 2 for a, ys in zip((8, 10), signals)]
    assert take(fixed, 1) == {0} and take(live, 1) == {1}
    print("request sum of moments", best, "precommit", loss,
          "perturbed", achieved, "gain dual", dual)


def soft():
    def quota(z):
        lo, hi = min(z) - 50, max(z) + 50
        for _ in range(90):
            price = (lo + hi) / 2
            w = [1 / (1 + exp(price - s)) for s in z]
            if sum(w) > K:
                lo = price
            else:
                hi = price
        assert abs(sum(w) - K) < 1e-11
        return w

    z = [(i - 15.5) / 4 for i in range(N)]
    w = quota(z)
    d = [x * (1 - x) for x in w]
    delta = 1e-5
    worst = 0
    for j in range(N):
        up = quota([x + delta * (i == j) for i, x in enumerate(z)])
        dn = quota([x - delta * (i == j) for i, x in enumerate(z)])
        for i in range(N):
            analytic = d[i] * ((i == j) - d[j] / sum(d))
            worst = max(worst, abs(analytic - (up[i] - dn[i]) / (2 * delta)))
    regret = sum(z[i] for i in take(z, K)) - sum(x * y for x, y in zip(w, z))
    assert worst < 1e-9 and 0 < regret < N * log(2)
    print("quota Jacobian", N**2, "max error", worst, "soft regret", regret)


def solve(menu, k, power=2, prune=True):
    """Exact two-scenario DP. action 0 is free. Other actions each cost one."""
    states = [{(1, 1): ()}] + [{} for _ in range(k)]
    biggest = 0
    for row in menu:
        layer = [{} for _ in states]
        for count, entries in enumerate(states):
            for (u, v), path in entries.items():
                for mask, (s, t) in row.items():
                    after = count + int(mask != 0)
                    if after <= k:
                        layer[after].setdefault((u*s, v*t), path + (mask,))
        if prune:
            for j, entries in enumerate(layer):
                frontier = {}
                best = None
                for a, b in sorted(entries):
                    if best is None or b < best:
                        frontier[a, b] = entries[a, b]
                        best = b
                layer[j] = frontier
                biggest = max(biggest, len(frontier))
        states = layer
    value, path = min((a**power + b**power, p) for (a, b), p in states[k].items())
    assert sum(bool(m) for m in path) == k
    return value, path, biggest


def dependence():
    # Fifteen strict priorities and fourteen neutral rows embed a 2-way
    # selection and a common exposure into the production batch dimensions.
    force = {0: (100, 100), 1: (1, 1)}
    neutral = {0: (1, 1), 1: (1, 1)}
    a, b, c = {0: (9, 1), 1: (1, 1)}, {0: (1, 7), 1: (1, 1)}, {0: (1, 8), 1: (1, 8)}
    menu = [force] * 15 + [a, b, c] + [neutral] * 14
    selected = take([sum(row[0]) - sum(row[1]) for row in menu], K)
    assert selected == set(range(16))
    for power in (1, 2):
        optimum, path, _ = solve(menu, K, power)
        assert path[:17] == (1,) * 15 + (0, 1)
        assert optimum == 9**power + 8**power < 1 + 56**power
    # Ratio and difference can also disagree under independence.
    assert 5 - 3 > 2 - 1 and 5 / 3 < 2 / 1
    # Two different exact-quota couplings, all four marginals are 1/2.
    values = (9, 9, 1, 1)
    for pairs, target in [([(0, 1), (2, 3)], 41), ([(0, 2), (1, 3)], 9)]:
        assert sorted(i for pair in pairs for i in pair) == list(range(4))
        assert sum(values[i]*values[j] for i, j in pairs) / 2 == target
    # The continuous scenario-price relaxation can leave a strict gap.
    val, _, _ = solve([{0: (4, 1), 1: (1, 1)}, {0: (1, 4), 1: (1, 1)}], 1, 1)
    assert val / 2 == 2.5 > 2
    print("shared shock", "random request picks A, batch picks B", "couplings", 41, 9)


def coupled():
    # A 32-row test with 15 possible paid update masks and two common shocks.
    menus = []
    for i in range(N):
        entries = {0: (2**(7 + i % 3), 2**(8 + i % 4))}
        for m in range(1, 16):
            a = (7*i + 3*m + i*m) % 11
            b = (5*i + 2*m + i*m) % 13
            entries[m] = (2**a, 2**b)
        menus.append(entries)
    for n, k in [(4, 2), (6, 3)]:
        # Independent enumeration of all subsets and all mask assignments.
        from itertools import combinations
        from math import prod
        best = None
        for indices in combinations(range(n), k):
            for masks in product(range(1, 16), repeat=k):
                picked = dict(zip(indices, masks))
                v = sum(prod(menus[i][picked.get(i, 0)][s] for i in range(n))**2
                        for s in range(2))
                best = v if best is None else min(best, v)
        assert best == solve(menus[:n], k)[0]
    value, path, width = solve(menus, K)
    upper = log(value / 2)
    lower = -float("inf")
    for j in range(1, 100):
        t = j / 100
        priced = [{m: 2 * (t * log(a) + (1-t) * log(b)) for m, (a, b) in row.items()}
                  for row in menus]
        base = sum(row[0] for row in priced)
        gains = [row[0] - min(v for m, v in row.items() if m) for row in priced]
        bound = base - sum(gains[i] for i in take(gains, K))
        lower = max(lower, bound - t*log(2*t) - (1-t)*log(2*(1-t)))
    assert lower <= upper + 1e-11
    print("joint masks", len(set(path) - {0}), "max width", width,
          "log objective", upper, "scenario lower bound", lower)


def split(path):
    """Aggregate cross-check. Never access a media file or a target."""
    data = json.loads(Path(path).read_bytes())
    for label in ("fit", "external", "replica"):
        rows = data[label]
        gaps = []
        for seed in rows.values():
            candidate = seed["policy_locked"]
            oracle = seed["perfect_information_locked"]
            assert oracle[0] <= min(r[0] for k, r in seed.items() if k.endswith("_locked")) + 1e-9
            assert all(r[2:] == candidate[2:] for k, r in seed.items() if k.endswith("_locked"))
            gaps.append(candidate[0] - oracle[0])
        print(label, "retrospective clairvoyance gap", min(gaps), max(gaps))


def portfolio(path):
    groups = json.loads(Path(path).read_bytes())["cohorts"]
    for group, n in [("evaluation", 64), ("external", 128), ("replica", 256)]:
        deltas = []
        for panel in groups[group].values():
            start, end = panel["no_purchase"][0], panel["unlimited_all"][0]
            equal = log((exp(1.5 * start) + exp(1.5 * end)) / 2) / 1.5
            for order in ("packet", "hash"):
                detail = panel[order]
                assert abs(detail["uniform"]["all"][0] - equal) < 1.1e-9
                for policy, counts in detail["purchased_mask_counts"].items():
                    assert len(counts) == 16 and sum(counts) == n // 2
                    assert detail[policy]["text"][1] == detail[policy]["all"][1]
                    assert detail[policy]["text"][2:] == panel["no_purchase"][2:]
                row = detail["gain"]
                deltas.append(row["choose"][0] - row["all"][0])
        print(group, "gain choose-minus-all", min(deltas), max(deltas),
              "lower loss", sum(v < 0 for v in deltas), "of", len(deltas))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    request()
    soft()
    dependence()
    coupled()
    if len(sys.argv) >= 2:
        split(sys.argv[1])
    if len(sys.argv) == 3:
        portfolio(sys.argv[2])
