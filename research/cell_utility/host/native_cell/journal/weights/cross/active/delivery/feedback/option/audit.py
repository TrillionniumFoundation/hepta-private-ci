"""Independent finite-family audit with per-history losses and selective-price thresholds."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import json


def vectors():
    for group in combinations(range(6), 3):
        t = [sum((x >> i) & 1 for i in group) for x in range(64)]
        for rule in ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1)):
            for b in range(2):
                yield tuple(rule[v] ^ b for v in t)


TABLE = tuple(vectors())
INDICES = tuple(range(len(TABLE)))
TARGET = tuple([7]+sorted((x for x in range(64) if 3 <= x.bit_count() <= 5 and x != 7),
                         key=lambda x: (17*x+5) % 64))
MENU = tuple(x for x in range(64) if x not in TARGET)


def split(group, point):
    a, b = [], []
    for h in group:
        (a, b)[TABLE[h][point]].append(h)
    return tuple(a), tuple(b)


def verify(inputs, calendar):
    @lru_cache(maxsize=65536)
    def errors(i, group):
        # No remaining lesson. For each future target, group by its revealed prefix.
        if len(group) <= 1:
            return 0
        total = 0
        signatures = dict.fromkeys(group, 0)
        for j in range(i, len(inputs)):
            cells = defaultdict(lambda: [0, 0])
            for h in group:
                y = TABLE[h][inputs[j]]
                cells[signatures[h]][y] += 1
                if j in calendar:
                    signatures[h] = 2*signatures[h]+y
            total += sum(min(pair) for pair in cells.values())
        return total

    thresholds = {}
    policy = {}
    fixed = []
    remaining = errors(0, INDICES)

    def solve(i, group):
        if i >= len(inputs) or len(group) < 2:
            return 0, 0, 0
        parts = split(group, inputs[i]) if i in calendar else (group,)
        children = [solve(i+1, part) for part in parts if part]
        delayed = tuple(map(sum, zip(*children)))
        best = delayed+(1,)
        before = errors(i, group)
        for q in MENU:
            lo, hi = split(group, q)
            paid = len(group)+len(hi)
            avoided = before-errors(i, lo)-errors(i, hi)
            if i == 0:
                fixed.append((paid-avoided, paid, q))
            ratio = Fraction(avoided, paid)
            thresholds[i] = max(ratio, thresholds.get(i, Fraction(0)))
            best = max(best, (avoided-paid, -paid, -len(group), -q))
        if best[3] <= 0:
            policy[i, group] = -best[3]
        return best[:3]

    net, paid, n = solve(0, INDICES)
    delta, first, q = min(fixed)
    errors.cache_clear()
    return dict(natural=remaining, fixed=remaining+delta, fixed_input=q,
                fixed_reads=first, option=remaining-net, option_reads=-paid,
                option_tasks=-n, upfront_threshold=str(thresholds[0]),
                online_threshold=str(max(thresholds.values()))), policy


def stream(i, tasks, policy, fixed):
    chosen, total = None, 0
    group = INDICES
    for j, x in enumerate(tasks):
        if j == 0 and fixed is not None:
            chosen = (0, fixed)
        elif chosen is None and (j, group) in policy:
            chosen = (j, policy[j, group])
        if chosen is not None and chosen[0] == j:
            q = chosen[1]
            y = TABLE[i][q]
            group = split(group, q)[y]
            total += 1+y
        low, high = split(group, x)
        y = TABLE[i][x]
        total += 1+int((len(high) > len(low)) != y)
        if j < 3:
            group = (low, high)[y]
    return chosen, total


def analyze():
    tables, prices = {}, []
    for idx, xs in enumerate((TARGET[:20], TARGET[20:]), 1):
        result = tables[str(idx)] = {}
        for key, calendar in (("early", (0, 1, 2)), ("none", ()), ("first", (0,)),
                              ("spaced", range(0, len(xs), 4)), ("all", range(len(xs)))):
            row, lookup = verify(xs, calendar)
            result[key] = row
            if key == "early":
                when, questions, scores = Counter(), Counter(), []
                for i in INDICES:
                    q, online = stream(i, xs, lookup, None)
                    if q is not None:
                        when[str(q[0]+1)] += 1
                        questions[str(q[1])] += 1
                    fixed = stream(i, xs, {}, row["fixed_input"])[1]
                    natural = stream(i, xs, {}, None)[1]
                    scores.append((natural-online, fixed-online))
                prices.append(scores)
                row.update(when=when, questions=questions)
    combined = [tuple(map(sum, zip(*pair))) for pair in zip(*prices)]
    gains = {}
    for name, items in zip(("1", "2", "both"), prices+[combined]):
        for j, arm in enumerate(("natural", "fixed")):
            gains[arm+"_"+name] = Counter(str(pair[j]) for pair in items)
    return dict(prices=tables, gains=gains)


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
