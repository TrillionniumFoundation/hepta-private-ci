"""Pairwise robust switching for a harmonic objective, with integer outward bounds."""
from fractions import Fraction as F
from functools import lru_cache

from guard import DEPTH, FEE, GAMMA, baseline, emit_table, instance, json, np, require, rollout, solve, train
from check_guard import W, Z, blend


def upper_gap(lo_c, hi_c, lo_f, hi_f, delta, scale):
    # g(x)=x/(1+x/b). The common secant slope is b^2/[(b+x)(b+y)].
    x, y = (lo_c, lo_f) if delta >= 0 else (hi_c, hi_f)
    return -((-delta*scale*scale)//((scale+x)*(scale+y)))


def example():
    # Root coin is fair. On its first branch a common action has success p.
    # Given its success or failure, the two policies make distinct terminal choices.
    g = lambda x: x/(1+x)
    def gap(p):
        c = (g(1+4*p)+1)/2
        f = (g(1+2*p)+F(271, 250))/2
        return g(c)-g(f)
    ends = [gap(F(0)), gap(F(1))]
    require(max(ends) < 0 < gap(F(3, 4)), "interior counterexample")
    # For 12 probability boxes, check the upper bound at 17 rational points each.
    for i in range(12):
        a, b = F(i, 12), F(i+1, 12)
        for direction in (-1, 1):
            bound = upper_gap(12+4*i, 16+4*i, 12+2*i, 14+2*i,
                              2*(i+1) if direction == 1 else -2*i, 12)
            for j in range(17):
                p = (a*(16-j)+b*j)/16
                require(direction*12*(g(1+4*p)-g(1+2*p)) <= bound, "slope bound")
    return [str(x) for x in ends + [gap(F(3, 4))]]


def verify(i, trees, p, w, radius):
    weights = [int(x*W) for x in w]
    require(all(x/W == y for x, y in zip(weights, w)), "exact physical weights")
    scale = 16*Z

    def action(t, d, j):
        return -1 if d == DEPTH else int(trees[t][d][0][i, j])

    @lru_cache(None)
    def invert(t, d, j):
        a = action(t, d, j)
        if a < 0:
            state, mask = divmod(int(trees[t][d][2][i, j]), 16)
            reward = sum(x*(1000 if state & (1 << k) else 270)
                         for k, x in enumerate(weights) if mask & (1 << k))
            reward += W*(150*((state & mask & 10) == 10) - 25*mask.bit_count() - 18*d)
            # Offset the 1/16 stage income so deterministic extra steps alone never pay.
            den = 1000*W*(16-d)//16 + reward
            require(den > 0, "terminal positivity")
            return (None, None), ((Z*1000*W)//den, -((-Z*1000*W)//den))
        args = (invert(t, d+1, 2*j)[1], invert(t, d+1, 2*j+1)[1], int(p[a]), radius)
        lo, hi = blend(*args, min)[0], blend(*args, max)[1]
        return (lo, hi), ((scale*lo)//(scale+lo), -((-scale*hi)//(scale+hi)))

    def coupled(d, j):
        a = action(0, d, j)
        x, c = invert(0, d, j)
        y, f = invert(1, d, j)
        separate = c[1] - f[0]
        if a != action(1, d, j):
            return separate
        if a < 0:
            require(trees[0][d][2][i, j] == trees[1][d][2][i, j], "common terminal")
            return 0
        u, v = (coupled(d+1, 2*j+k) for k in range(2))
        delta = blend((u, u), (v, v), int(p[a]), radius, max)[1]
        return min(separate, upper_gap(*x, *y, delta, scale))

    return coupled(0, 0), invert(0, 0, 0)[1][1] - invert(1, 0, 0)[1][0]


def panel(net, inp):
    pp, w, need = inp
    table = [emit_table(w, need, DEPTH-d) for d in range(DEPTH+1)]
    # Freeze the two policies from the original entropic experiment before changing utility.
    loss = [np.exp(-GAMMA*(v.max(-1)-d*FEE)) for d, v in enumerate(table)]
    tags = [np.arange(16)[None, :]*16 + v.argmax(-1) for v in table]
    _, program = baseline(inp, loss)
    trees = [rollout(inp, tags, net)[0], rollout(inp, tags, program, fixed=True)[0]]
    bounds = np.array([verify(i, trees, pp[i], w[i], 5) for i in range(len(pp))], dtype=object)
    return (bounds < 0).sum(0)


if __name__ == "__main__":
    report = dict(root_gaps=example(), radius_pp=5, fields=["paired", "separate"])
    for seed in (81231, 91321, 147131):
        net = train(solve(instance(768, seed))[1], seed+1)
        for shift in (False, True):
            report[str(seed)+("-wider" if shift else "-iid")] = panel(net, instance(1024, seed+2+shift, shift)).tolist()
    print(json.dumps(report, indent=2))
