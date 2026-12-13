"""调和 NDU 的双精度向外包围。只用单次加减乘除与精确的比较、索引。"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from nested import rc, tx, Rule, law
from fit_nested import train

if not __debug__:
    raise SystemExit("assertions required")

HERE = Path(__file__).resolve().parent
INPUT = HERE / "certify_input.json"
OUTPUT = HERE / "certify_result.json"


def down(x):
    return np.nextafter(x, -np.inf)


def up(x):
    return np.nextafter(x, np.inf)


def plus(a, b):
    return down(a[0] + b[0]), up(a[1] + b[1])


def minus(a, b):
    return down(a[0] - b[1]), up(a[1] - b[0])


def product(a, b):
    """a 非负，b 可正可负。"""
    assert np.all(a[0] >= 0)
    return (down(np.where(b[0] >= 0., a[0], a[1]) * b[0]),
            up(np.where(b[1] >= 0., a[1], a[0]) * b[1]))


def ratio(a, b):
    assert np.all(b[0] > 0)
    return (down(a[0] / np.where(a[0] >= 0., b[1], b[0])),
            up(a[1] / np.where(a[1] >= 0., b[0], b[1])))


def select(pair, key):
    return pair[0][key], pair[1][key]


def add_last(pair):
    """每次加法分别向外舍入，不能用可能改变结合次序的 sum。"""
    out = select(pair, (..., 0))
    for j in range(1, pair[0].shape[-1]):
        out = plus(out, select(pair, (..., j)))
    return out


def probs(p):
    b = rc.bits(p.shape[-1])
    e = p[..., None, :]
    lo = np.where(b, e, np.maximum(0., down(1. - e)))
    hi = np.where(b, e, np.minimum(1., up(1. - e)))
    a, z = lo[..., 0], hi[..., 0]
    for j in range(1, b.shape[1]):
        a = np.maximum(0., down(a * lo[..., j]))
        z = np.minimum(1., up(z * hi[..., j]))
    return a, z


def f(x):
    # d = 29/50 作为数学有理数。
    assert np.all(x[0] > 0)
    low_num = down(50. * x[0])
    low_den = up(29. + up(21. * x[0]))
    high_num = up(50. * x[1])
    high_den = down(29. + down(21. * x[1]))
    return down(low_num / low_den), up(high_num / high_den)


def slope(x):
    lo, hi = down(29. + down(21. * x[0])), up(29. + up(21. * x[1]))
    return down(1450. / up(hi * hi)), up(1450. / down(lo * lo))


def increment(base, delta):
    lo = down(29. + down(21. * base))
    hi = up(29. + up(21. * base))
    q = down(21. / hi), up(21. / lo)
    return ratio(delta, plus((1., 1.), product(q, delta)))


def min_late(costs, cap, bound):
    """两对独立加法后分别包围，前缀最小值通过比较得到，无求和误差。"""
    order, last = rc.layout(cap)
    a = bound(rc.pair_choices(costs[..., 0, :], costs[..., 1, :]))
    b = bound(rc.pair_choices(costs[..., 2, :], costs[..., 3, :]))
    prefix = np.minimum.accumulate(b[..., order], axis=-1)
    valid = last >= 0
    return bound((a[..., valid] + prefix[..., last[valid]]).min(-1))


def paths(tab, cap):
    e, m, l, p, q = tab
    n = len(e)
    bits = rc.bits(4)
    delta, weights = [], []
    for j in range(0, len(rc.combos(n, 4)), 32):
        t = rc.combos(n, 4)[j:j + 32, None, :]
        m0 = m[t, bits]
        early = add_last((m0, m0))
        cost = l[t[:, :, None, :], bits[:, None, :], bits[None, :, :]]
        opt = tuple(min_late(cost, cap, b) for b in (down, up))
        delta.append(ratio(minus(opt, select(early, (..., None))), (n, n)))
        weights.append(probs(q[t, bits]))
    join = lambda rows: tuple(np.concatenate(y) for y in zip(*rows))
    return join(delta), join(weights)


def base(tab, s):
    e, m = tab[:2]
    h, n = s.shape[-1], len(e)
    m0 = m[s[..., None, :], rc.bits(h)]
    e0 = e[s[..., None, :]]
    diff = minus((m0, m0), (e0, e0))
    return ratio(plus(add_last((e, e)), add_last(diff)), (n, n))


def endpoint(tab, h):
    e, m = tab[:2]
    n = len(e)
    lo = np.sort(down(m.min(-1) - e))[:h]
    hi = np.sort(up(m.max(-1) - e))[-h:]
    return ratio(plus(add_last((e, e)), add_last((lo, hi))), (n, n))


def lift(row, n, h):
    """逐一检验删除行的索引与观测位，然后才提升到下一层。"""
    for k in range(5, h + 1):
        ids, z = rc.parents(n, k)
        out = None
        for j in range(k):
            keep = np.arange(k) != j
            assert np.array_equal(rc.combos(n, k-1)[ids[:, j]], rc.combos(n, k)[:, keep])
            assert np.array_equal(rc.bits(k-1)[z[j]], rc.bits(k)[:, keep])
            a = row[ids[:, [j]], z[j]]
            if out is None:
                out = a
            else:
                np.minimum(out, a, out=out)
        row = out
    return row


def root_bounds(tab, h, dw):
    n = len(tab[0])
    delta, weight = dw
    smallest = min(v.min() for v in tab[:3])
    lo, hi = endpoint(tab, h)
    left = np.maximum(lo, down(smallest - delta[1].min(-1, keepdims=True)))
    low = add_last(product(weight, increment(left, delta)))[0]
    high = add_last(product(weight, increment(hi, delta)))[1]
    flat = add_last(product(weight, delta))
    nested = lift(low, n, h), lift(high, n, h)
    flat = lift(flat[0], n, h), lift(flat[1], n, h)
    sets = rc.combos(n, h)
    out = np.empty((2, len(sets)))
    old = np.empty_like(out)
    for j in range(0, len(sets), 192):
        sl = slice(j, j + 192)
        s = sets[sl]
        bp = probs(tab[3][s])
        baseline = base(tab, s)
        mid = plus(f(baseline), product(slope(baseline), select(nested, sl)))
        floor = f((smallest, smallest))[0]
        held = tuple(np.maximum(t, floor) for t in mid)
        out[:, sl] = f(add_last(product(bp, f(held))))
        old[:, sl] = add_last(product(bp, plus(baseline, select(flat, sl))))
    for result in (out, old):
        assert np.isfinite(result).all() and (0 < result).all()
        assert np.all(result[0] <= result[1])
    return out, old


def exact(tab, s, dw):
    n = len(tab[0])
    h = len(s)
    loc = rc.combos(h, 4)
    code = rc.bits(h)[:, loc] @ (1 << np.arange(4))
    lookup = {tuple(t): i for i, t in enumerate(rc.combos(n, 4))}
    ids = np.array([lookup[tuple(t)] for t in s[loc]])
    delta, w = [select(pair, (ids, code)) for pair in dw]
    current = select(base(tab, s), (..., None, None))
    mid = add_last(product(w, f(plus(current, delta))))
    flat = add_last(product(w, delta))
    bp = probs(tab[3][s])
    def finish(v):
        return f(add_last(product(bp, f(v))))
    def best(v):
        return v[0].min(-1), v[1].min(-1)
    def unresolved(v):
        return v[0] <= v[1].min(-1, keepdims=True)
    optimal = finish(best(mid))
    predetermined = best(f(add_last(product(bp, tuple(t.T for t in f(mid))))))
    # 若平坦策略存在并列，取所有可能最优者在真实目标下的最坏、最好回放。
    allowed = unresolved(flat)
    replay = finish((np.where(allowed, mid[0], np.inf).min(-1),
                     np.where(allowed, mid[1], -np.inf).max(-1)))
    possible = unresolved(mid)
    return dict(adaptive=optimal, fixed=predetermined, replay=replay,
                ambiguous_T=int((possible.sum(-1) > 1).sum()),
                ambiguous_flat=int((allowed.sum(-1) > 1).sum()),
                changed_T=int((~(possible & allowed).any(-1)).sum()))


def solve(tab, h=8, cap=772):
    rc.validate(*tab, cap, h)
    assert all(a.dtype == np.float64 for a in tab)
    assert min(a.min() for a in tab[:3]) > 0.
    dw = paths(tab, cap)
    bounds, flat = root_bounds(tab, h, dw)
    ss = rc.combos(len(tab[0]), h)
    cache = {}
    def get(i):
        if i not in cache:
            cache[i] = exact(tab, ss[i], dw)
            assert bounds[0, i] <= cache[i]["adaptive"][0]
            assert cache[i]["adaptive"][1] <= bounds[1, i]
        return cache[i]

    def narrow(name):
        chosen = int(bounds[1].argmin())
        pool = [chosen]
        for j in np.argsort(bounds[0]):
            if bounds[0, j] > get(chosen)[name][1]:
                break
            if j != pool[0]:
                pool.append(int(j))
                if get(j)[name][1] < get(chosen)[name][1]:
                    chosen = int(j)
        lower = bounds[0].copy()
        for j in pool:
            lower[j] = get(j)[name][0]
        runner = float(np.delete(lower, chosen).min())
        value = get(chosen)[name]
        assert runner > value[1]
        return dict(index=chosen, S=ss[chosen].tolist(), value=value,
                    runner_lower=runner, exact_roots=len(pool))

    optimum = narrow("adaptive")
    pre = narrow("fixed")
    old_id = int(flat[1].argmin())
    runner = np.delete(flat[0], old_id).min()
    assert flat[1, old_id] < runner
    old = dict(index=old_id, S=ss[old_id].tolist(), runner_lower=float(runner),
               flat_value=tuple(flat[:, old_id]), value=get(old_id)["replay"])
    def benefit(z):
        return minus(ratio((1., 1.), optimum["value"]), ratio((1., 1.), z["value"]))
    return dict(plans=len(ss), coarse=(bounds[0].min(), bounds[1].min()),
                adaptive=optimum, pre=pre, flat=old,
                gain_pre=benefit(pre), gain_flat=benefit(old),
                **{k: v for k, v in get(optimum["index"]).items() if isinstance(v, int)})


def trained():
    rule = Rule("harmonic")
    return law(train(9442, rule), *tx.population(16, 12442), rule)


if __name__ == "__main__":
    if sys.argv[1:] == ["--freeze"]:
        with INPUT.open("x") as file:
            file.write(json.dumps([t.tolist() for t in trained()], allow_nan=False) + "\n")
    else:
        assert sys.argv[1:] in ([], ["--retrain"])
        raw = INPUT.read_bytes()
        tab = tuple(np.array(t, dtype=np.float64) for t in json.loads(raw))
        if sys.argv[1:]:
            error = max(abs(a-b).max() for a, b in zip(tab, trained()))
            assert error < 1.e-10
            print("retrain", error)
        result = solve(tab)
        result["input_sha256"] = sha256(raw).hexdigest()
        print(result)
        OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
