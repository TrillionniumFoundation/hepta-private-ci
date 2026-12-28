"""One non-anticipating policy for several unknown, persistent channel regimes."""
from functools import lru_cache
from scipy.optimize import linprog
from law_control import ACCURACY, Model, ETA, np, math, json


def universe(models, feedback):
    # Every world branches on the same visible bit, not on the channel index.
    @lru_cache(None)
    def visit(mask, y):
        rows = [((), np.stack([m.stop[mask, y] for m in models]))]
        for j, lo, hi in models[0].children[mask, y]:
            for a, x in visit(*lo):
                for b, z in visit(*hi):
                    rows.append(((j, a, b), x + z))
        return rows
    if feedback:
        return zip(*visit(0, 0))
    return zip(*[(mask, np.stack([m.fixed[mask] for m in models])) for mask in models[0].fixed])


def optimize(models, feedback, cap=None, anchor=None):
    policies, rows = universe(models, feedback)
    raw = np.stack(rows)
    n = len(policies)
    assert np.allclose(raw[:, :, 1:17].sum(-1), 1.)
    error = raw[:, :, 1:17] - np.stack([m.target for m in models])
    values = raw[:, :, 0]
    A, b = [], []
    if cap is not None:
        for v in values.T:
            A.append(np.r_[v, -1.])
            b.append(0.)
    else:
        A.append(np.r_[np.zeros(n), -1.])
        b.append(0.)

    def measure(w):
        d = np.einsum("i,ijk->jk", w, error)
        return d, (d ** 2).sum(1), w @ values
    best, upper, lower = None, np.inf, -np.inf
    if anchor is not None:
        best = np.zeros(n)
        for key, weight in anchor["weights"]:
            best[policies.index(key)] += weight
        assert measure(best)[1].max() < cap - 1e-9
        upper = float((best @ values).max())
        interior = best.copy()
    for iteration in range(400):
        matrix = np.stack(A)
        lp = linprog(np.r_[np.zeros(n), 1.], A_ub=matrix, b_ub=b,
                     A_eq=np.r_[np.ones(n), 0.][None, :], b_eq=[1.],
                     bounds=[(0, None)] * n + [(None, None)], method="highs",
                     options={"primal_feasibility_tolerance": 1e-9,
                              "dual_feasibility_tolerance": 1e-9})
        if not lp.success:
            raise RuntimeError(lp.message)
        prices = np.maximum(0, -lp.ineqlin.marginals)
        prices /= -prices @ matrix[:, -1]
        # Always re-price the entire universe, never trust the LP status alone.
        lower = max(lower, float((prices @ matrix[:, :-1]).min() - prices @ b))
        w = np.maximum(0., lp.x[:-1])
        w /= w.sum()
        d, h, costs = measure(w)
        candidate = w
        if cap is not None and h.max() >= cap - 1e-11:
            if best is None:
                raise ValueError("strictly feasible starting point missing")
            t = min(1., (h.max() - cap + 1e-11)/(h.max() - measure(interior)[1].max()))
            candidate = (1-t)*w + t*interior
        _, hc, vc = measure(candidate)
        obj = (hc if cap is None else vc).max()
        if obj < upper:
            best, upper = candidate, float(obj)
        if upper - lower < 2e-7:
            break
        for j, direction in enumerate(d):
            if cap is not None and h[j] <= cap - 1e-11:
                continue
            # 2 <P_i-q, d> - |d|^2 <= |P_i-q|^2, also for arbitrary mixtures.
            A.append(np.r_[2 * error[:, j] @ direction, -float(cap is None)])
            b.append(float(h[j] + (0 if cap is None else cap)))
    else:
        raise ArithmeticError((upper, lower, iteration))
    dif, h, moments = measure(best)
    assert lower <= upper + 1e-9
    assert cap is None or h.max() <= cap
    return dict(count=n, iterations=iteration+1, lower=lower, upper=upper, h=h.tolist(),
                ce=(np.log(moments)/ETA).tolist(), work=(best @ raw[:, :, 17]).tolist(),
                weights=[[policies[i], float(best[i])] for i in np.flatnonzero(best > 0)])


def run_robust():
    worlds = [Model(accuracy=a) for a in
              (ACCURACY, [.73,.91,.72,.89], [.88,.73,.86,.71], [.77,.79,.75,.80])]
    result = {}
    for adaptive in (False, True):
        key = "feedback" if adaptive else "precommit"
        feasibility = optimize(worlds, adaptive)
        result[key] = {"feasibility": feasibility}
        for cap in [.03, .05, .065]:
            if feasibility["lower"] > cap:
                continue
            assert feasibility["upper"] < cap
            result[key][str(cap)] = optimize(worlds, adaptive, cap, feasibility)
    return result


if __name__ == "__main__":
    print(json.dumps(run_robust(), allow_nan=False, indent=2))
