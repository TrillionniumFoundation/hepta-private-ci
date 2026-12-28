"""Outward integer verification for policy choices made on the synthetic evaluation panels."""
from functools import lru_cache
from math import factorial

from guard import (DEPTH, FEE, GAMMA, TOL, baseline, emit_table, instance, json, np,
                   require, rollout, solve, train, worst)

Z = 1 << 80
W = 1 << 60


def exp_loss(payoff):
    """Enclose Z*exp(-9 payoff/(5*1000*W)) with integers."""
    num, den = -9*payoff, 20_000*W
    require(abs(num) <= den and factorial(31) > 3*Z, "Taylor range")
    lo = hi = Z
    for k in range(30, 0, -1):
        a, b = sorted((num*lo, num*hi))
        lo, hi = Z + a//(den*k), Z - (-b//(den*k))
    lo, hi = lo-1, hi+1
    for _ in range(2):
        require(lo > 0, "positive exponential")
        lo, hi = lo**2//Z, -((-hi**2)//Z)
    return lo, hi


def blend(left, right, p, radius, extremum):
    ends = max(p-radius, 0), min(p+radius, 100)
    bounds = [extremum((100-r)*x+r*y for r in ends) for x, y in zip(left, right)]
    return bounds[0]//100, -((-bounds[1])//100)


def verify_row(i, proposed, committed, p, w):
    weights = [int(x*W) for x in w]
    require(all(x/W == y for x, y in zip(weights, w)), "weight grid")

    @lru_cache(None)
    def emit(d, tag):
        m, a = divmod(tag, 16)
        reward = sum(x*(1000 if m & (1 << j) else 270) for j, x in enumerate(weights) if a & (1 << j))
        reward += W*(150*((m & a & 10) == 10)-25*a.bit_count()-18*d)
        return exp_loss(reward)

    def action(pi, d, node):
        return -1 if d == DEPTH else int(pi[d][0][i, node])

    def alone(pi, d, node, radius, extremum):
        a = action(pi, d, node)
        if a == -1:
            return emit(d, int(pi[d][2][i, node]))
        return blend(*(alone(pi, d+1, 2*node+k, radius, extremum) for k in range(2)),
                     int(p[a]), radius, extremum)

    def paired(d, node, radius):
        a = action(proposed, d, node)
        if a == action(committed, d, node):
            if a == -1:
                require(proposed[d][2][i, node] == committed[d][2][i, node], "emission tie")
                return 0, 0
            return blend(paired(d+1, 2*node, radius), paired(d+1, 2*node+1, radius), int(p[a]), radius, max)
        l1, u1 = alone(proposed, d, node, radius, max)
        l2, u2 = alone(committed, d, node, radius, min)
        return l1-u2, u1-l2

    return [paired(0, 0, r) for r in (0, 5, 10)]


def panel(net, inp):
    pp, w, need = inp
    table = [emit_table(w, need, DEPTH-d) for d in range(DEPTH+1)]
    loss = [np.exp(-GAMMA*(v.max(-1)-d*FEE)) for d, v in enumerate(table)]
    # Tag each terminal by its realized state mask and chosen output mask.
    tags = [np.arange(16)[None, :]*16 + v.argmax(-1) for v in table]
    _, program = baseline(inp, loss)
    proposed = rollout(inp, tags, net)[0]
    fixed = rollout(inp, tags, program, fixed=True)[0]
    policies = [rollout(inp, loss, net)[0], rollout(inp, loss, program, fixed=True)[0]]
    approx = np.stack([worst(*policies, r/100)[-1] for r in (0, 5, 10)])
    pairs = [verify_row(i, proposed, fixed, pp[i], w[i]) for i in range(len(pp))]
    lower, upper = np.asarray(pairs, dtype=object).T
    require(np.all(lower <= upper), "order")
    require(np.all(upper[approx < -TOL] < 0), "unsafe accepted node")
    require(np.all(lower[approx > TOL] > 0), "false adverse example")
    selected = approx[1] < -TOL
    require(np.all((lower[2] > 0) == (approx[2] > TOL)), "ambiguous adverse count")
    return dict(selected=int(selected.sum()), worst_upper_units=int(upper[1, selected].max()),
                adverse_at_10pp=int((lower[2, selected] > 0).sum()))


if __name__ == "__main__":
    checks = []
    for seed in (81231, 91321, 147131):
        net = train(solve(instance(768, seed))[1], seed+1)
        for shift in [False, True]:
            stats = panel(net, instance(1024, seed + 2 + shift, shift))
            checks.append(dict(seed=seed, split="wider" if shift else "iid", **stats))
    print(json.dumps(dict(units=str(Z), panels=checks), indent=2))
