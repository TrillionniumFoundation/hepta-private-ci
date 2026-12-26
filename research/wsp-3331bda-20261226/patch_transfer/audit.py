"""Paired score audit and sharp partial identification under unknown finish flags."""
from collections import Counter
from itertools import combinations
import json
import math

from release import RUNS, TASKS, canonical, from_disk, require

# Each tuple is (correct, cut, token_sum, no_answer_finished, ok_lenient).
# All bounds operate on integer counts in a single shard, never marginal rates.


def cut_right(n, row, aux=True):
    """Sharp range of (cut AND right), using optional one-sided grader facts."""
    ok, cut, _, missing, loose = row
    require(0 <= ok <= n and 0 <= cut <= n, "totals")
    a = missing if aux and missing is not None else 0
    d = loose - ok if aux and loose is not None and missing is not None else 0
    require(0 <= a <= min(n - ok, n - cut) and 0 <= d <= n - ok, "grader")
    lo = max(0, ok - (n - cut - a))
    hi = min(ok, cut - max(0, d - a))
    require(lo <= hi, "infeasible status counts")
    return lo, hi


def bounds(hist, k, src, dst, aux=True):
    """hist contains (base correct, target correct, multiplicity) for each item type."""
    n = sum(k * m for _, _, m in hist)
    b, c0 = src[:2]
    e, c1 = dst[:2]
    require(0 < n and all(0 <= x <= k and 0 <= y <= k and m > 0 for x, y, m in hist)
            and sum(x*m for x, _, m in hist) == b and sum(y*m for _, y, m in hist) == e, "histogram")
    l0, u0 = cut_right(n, src, aux)
    l1, u1 = cut_right(n, dst, aux)
    g = sum(max(y - x, 0) * m for x, y, m in hist)
    gmax = sum(min(y, k - x) * m for x, y, m in hist)
    loss = g - (e - b)
    lossmax = gmax - (e - b)
    # Max number of flips in a cut-to-finish transition, at minimal total flips.
    wg = min(g, c0 - l0, e - l1)
    wl = min(loss, u0, n - e - c1 + u1)
    via = min(c0, n - c1, wg + wl)
    return {
        "gain": [g, gmax], "loss": [loss, lossmax],
        "min_changes_outside_cut_to_finish": g + loss - via,
        "min_gains_outside_cut_to_finish": g - wg,
        "min_losses_outside_cut_to_finish": loss - wl,
        "both_finish_gain": [max(0, g - (c0 - l0) - u1), min(gmax, n - b - c0 + u0, e - l1)],
        "cut_is_wrong_delta": [e - u1 - b + l0, e - l1 - b + u0],
    }


def joint(block, k, arms):
    """Sharp number of distinct previously finished slots changed by any arm.

    Match each arm to source slots independently within an item. All arms share
    the same assignment of cut flags on those source slots. Each edit may
    permute its samples. A flip only concerns the binary grade.
    """
    source = block["stats"][0]
    b, c = source[:2]
    n = k * sum(h[-1] for h in block["hist"])
    lo, hi = cut_right(n, source)
    w = r = wmax = rmax = 0
    feasible = True
    for h in block["hist"]:
        x, m = h[0], h[-1]
        values = [h[j] for j in arms]
        w += max(0, max(values) - x) * m
        r += max(0, x - min(values)) * m
        wmax += min(k - x, sum(min(k - x, y) for y in values)) * m
        rmax += min(x, sum(min(x, k - y) for y in values)) * m
    low = max(0, w + r - c, w - c + lo, r - hi)
    high = min(wmax + rmax, n - c, wmax + b - lo, rmax + n - b - c + hi)
    require(0 <= low <= high <= n - c, "joint range")
    for j in arms:
        hist = [(h[0], h[j], h[-1]) for h in block["hist"]]
        pair = bounds(hist, k, source, block["stats"][j])
        feasible &= pair["min_changes_outside_cut_to_finish"] == 0
    return w + r, low, high, feasible and low == 0


def joint_summary(blocks, k):
    out = {}
    for num in (2, 3):
        for arms in combinations(range(1, 4), num):
            need, lo, hi, feas = zip(*(joint(b, k, arms) for b in blocks))
            out["+".join(RUNS[j] for j in arms)] = dict(
                min_distinct_flips=sum(need), changed_among_source_finished=[sum(lo), sum(hi)],
                only_cut_to_finish_compatible=all(feas))
    return out


def add_bounds(rows):
    return {key: ([sum(xs) for xs in zip(*(row[key] for row in rows))]
                  if isinstance(first, list) else sum(row[key] for row in rows))
            for key, first in rows[0].items()}


def signed_test(freq):
    """Exact two-sided conditional sign-flip test weighted by absolute counts."""
    d = abs(sum(x*m for x, m in freq.items()))
    if not d:
        return 1.0
    total = sum(abs(x)*m for x, m in freq.items())
    budget = (total - d) // 2
    ways = [1] + [0] * budget
    active = 0
    for x, m in freq.items():
        w = abs(x)
        if w:
            for _ in range(m):
                active += 1
                for j in range(budget, w-1, -1):
                    ways[j] += ways[j-w]
    # Exact integer count up to this final conversion.
    return (2 * sum(ways)) / (1 << active)


def holm(p):
    order = sorted(range(len(p)), key=lambda i: p[i])
    corrected = [0.] * len(p)
    running = 0.
    for rank, i in enumerate(order):
        running = max(running, (len(order) - rank) * p[i])
        corrected[i] = min(running, 1.)
    return corrected


def compare(blocks, k, i, j):
    items, shards = Counter(), Counter()
    bounds_aux, bounds_plain = [], []
    for block in blocks:
        hist = [(r[i], r[j], r[-1]) for r in block["hist"]]
        a, b = block["stats"][i], block["stats"][j]
        for x, y, m in hist:
            items[y - x] += m
        shards[b[0] - a[0]] += 1
        bounds_aux.append(bounds(hist, k, a, b))
        bounds_plain.append(bounds(hist, k, a, b, False))
    n = sum(items.values())
    delta = sum(d*m for d, m in items.items())
    up = sum(m for d, m in items.items() if d > 0)
    tie = items[0]
    saved = [sum(block["stats"][q][1] for block in blocks) for q in (i, j)]
    pair = dict(delta=delta, pp=round(100*delta/(n*k), 6), up_tie_down=[up, tie, n-up-tie],
                cut_delta=saved[1] - saved[0], item_p=signed_test(items), shard_p=signed_test(shards))
    pair.update(add_bounds(bounds_aux))
    raw = add_bounds(bounds_plain)
    pair["without_aux_if_different"] = {key: val for key, val in raw.items() if val != pair[key]}
    return pair


def totals(blocks, n):
    out = {}
    for index, run in enumerate(RUNS):
        o, c, t, m, l = zip(*(s["stats"][index] for s in blocks))
        out[run] = dict(ok=sum(o), cut=sum(c), tokens=sum(t), mean_tokens=round(sum(t)/n, 2),
                        auxiliary_shards=[len(m)-m.count(None), len(l)-l.count(None)],
                        loose=None if None in l else sum(l))
    return out


def analyze(data):
    rows, tests = {}, []
    for task, (_, size, k) in TASKS.items():
        blocks = data["tasks"][task]
        pairs = {}
        for i, j in combinations(range(4), 2):
            pair = compare(blocks, k, i, j)
            pairs[f"{RUNS[j]}-{RUNS[i]}"] = pair
            tests.append(pair)
        rows[task] = dict(problems=size, samples=size*k, runs=totals(blocks, size*k), pairs=pairs,
                          joint=joint_summary(blocks, k))
    for unit in ["item", "shard"]:
        p = [t[unit + "_p"] for t in tests]
        for t, adjusted in zip(tests, holm(p)):
            t[unit + "_holm"] = float(f"{adjusted:.9g}")
            t[unit + "_p"] = float(f"{t[unit + '_p']:.9g}")
    # A simultaneous Hoeffding sensitivity interval, item differences in [-1,1].
    for result in rows.values():
        radius = 100 * math.sqrt(2 * math.log(2*len(tests)/0.05) / result["problems"])
        result["iid_95_family_radius_pp"] = math.ceil(1e6*radius)/1e6
    return dict(files=data["files"], revision=data["revision"], judgments=sum(r["samples"] for r in rows.values())*4,
                models_rerun=False, tests_per_family=len(tests), tasks=rows)


def render(results):
    meta = {k: v for k, v in results.items() if k != "tasks"}
    lines = [json.dumps(meta, indent=2)[:-2] + ',\n  "tasks": {']
    sections = []
    for name, result in results["tasks"].items():
        attrs = {k: v for k, v in result.items() if k not in ("runs", "pairs", "joint")}
        entries = [f'      "{key}": {value}' for key, value in attrs.items()]
        for section in ("runs", "pairs", "joint"):
            inner = ',\n'.join(f'        "{key}": {canonical(value).decode()}'
                                 for key, value in result[section].items())
            entries.append(f'      "{section}": {{\n{inner}\n      }}')
        sections.append(f'    "{name}": {{\n' + ',\n'.join(entries) + '\n    }')
    return '\n'.join([*lines, ',\n'.join(sections), '  }', '}'])


if __name__ == "__main__":
    print(render(analyze(from_disk())))
