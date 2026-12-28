"""独立重放已选首批，全部合法掩码用整数，阶段聚合用 2⁻¹⁰⁰ 上下整格。"""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, product
import json
from math import prod
from pathlib import Path
import numpy as np

if not __debug__:
    raise SystemExit("assertions required")

HERE = Path(__file__).resolve().parent
D = 1 << 54
H = 1 << 100


def dyadic(row):
    if isinstance(row, list):
        return [dyadic(v) for v in row]
    num, den = row.as_integer_ratio()
    assert D % den == 0
    return num * (D // den)


def weight(probs, atoms):
    return prod(p if bit else D - p for p, bit in zip(probs, atoms, strict=True))


def f(num, den, high):
    a, b = 50 * num * H, 29 * den + 21 * num
    return (a + high * (b - 1)) // b


def replay():
    packet = json.loads((HERE / "certify_result.json").read_text())
    raw = (HERE / "certify_input.json").read_bytes()
    assert sha256(raw).hexdigest() == packet["input_sha256"]
    e, m, l, p, q = dyadic(json.loads(raw))
    s = tuple(packet["adaptive"]["S"])
    assert packet["flat"]["S"] == packet["pre"]["S"] == list(s)
    assert len(e) == 16 and len(set(s)) == 8
    assert all(0 <= v <= D for v in p) and all(0 <= v <= D for pair in q for v in pair)
    prices = (1, 65, 49, 113, 193, 257, 241, 305)
    legal = np.array([a for a in product(range(8), repeat=4) if sum(prices[k] for k in a) <= 772])
    assert len(legal) == 3163
    l = np.array(l, dtype=np.int64)
    assert l.min() > 0 and 4 * int(l.max()) < 2**63
    ts = list(combinations(s, 4))
    saved = {}
    for t in ts:
        for b in product((0, 1), repeat=4):
            atoms = []
            cp = [q[i][j] for i, j in zip(t, b)]
            for c in product((0, 1), repeat=4):
                late = sum(l[i, j, k, legal[:, a]] for a, (i, j, k) in enumerate(zip(t, b, c)))
                atoms.append((weight(cp, c), int(late.min())))
            assert sum(pc for pc, _ in atoms) == D**4
            saved[t, b] = atoms
    outside = sum(e[i] for i in range(16) if i not in s)
    adaptive = [0, 0]
    old = [0, 0]
    fixed = [[0, 0] for _ in ts]
    changed = mass = 0
    for b in product((0, 1), repeat=8):
        obs = dict(zip(s, b))
        pb = weight([p[i] for i in s], b)
        mass += pb
        now = []
        flat = []
        for j, t in enumerate(ts):
            baseline = outside + sum(m[i][z] for i, z in obs.items() if i not in t)
            sums = [(pc, baseline + value) for pc, value in saved[t, tuple(obs[i] for i in t)]]
            flat.append(sum(pc * x for pc, x in sums))
            interval = []
            for high in range(2):
                a = sum(pc * f(x, 16 * D, high) for pc, x in sums)
                y = f(a, (D**4) * H, high)
                fixed[j][high] += pb * y
                interval.append(y)
            now.append(interval)
        best = min(range(len(ts)), key=lambda i: now[i][1])
        linear = min(range(len(ts)), key=lambda i: flat[i])
        assert all(i == best or now[best][1] < a[0] for i, a in enumerate(now))
        assert flat.count(flat[linear]) == 1
        changed += int(best != linear)
        for high in range(2):
            adaptive[high] += pb * now[best][high]
            old[high] += pb * now[linear][high]
    assert mass == D**8
    assert changed == packet["changed_T"] == 36
    intervals = {}
    for name, row in (("adaptive", adaptive), ("flat", old),
                      ("pre", [min(t[i] for t in fixed) for i in (0, 1)])):
        lo, hi = (f(row[i], D**8 * H, i) for i in (0, 1))
        x, y = intervals[name] = Q(lo, H), Q(hi, H)
        a, b = map(Q, packet[name]["value"])
        assert 0 < a <= x <= y <= b
        if name != "flat":
            assert b < Q(packet[name]["runner_lower"])
    for key in ("pre", "flat"):
        lo, hi = intervals[key]
        a, b = intervals["adaptive"]
        p0, p1 = map(Q, packet[f"gain_{key}"])
        assert 0 < p0 <= 1/b - 1/lo <= 1/a - 1/hi <= p1
    return dict(changed=changed, integer_grid=H,
                values={k: [int(x*H), int(y*H)] for k, (x, y) in intervals.items()})


if __name__ == "__main__":
    print(replay())
