"""Worst-completion diagnostics. Bounds per deletion set, with no row-level exports."""
from route import Path, sys, Reach, Circuit, Pairs, np, norm, require, FLAT, log_softmax

import itertools
import json


def evidence(c):
    a = c.a
    ix = c.tst
    day = a.day[ix]
    y = a.y[ix].copy()
    z = a.z0[ix]
    x = a.Hcur[ix]
    banks = []
    adverse = y.copy()
    # For the unmodified row, take a same-day worst labelling once, before varying the row.
    for d in a.days[3:]:
        take = day == d
        m = np.flatnonzero(take & (y<0))
        patterns = []
        worst = -np.inf
        for ids in itertools.product(range(7),repeat=len(m)):
            labels = y.copy()
            labels[m] = ids
            pairs = Pairs(day[take], labels[take])
            margins = pairs.margin(z[take])
            gap = np.logaddexp(0., -margins).mean()-FLAT
            patterns.append(margins)
            if gap>worst:
                adverse[m], worst = ids, gap
        banks.append(patterns)
    pairs = Pairs(day, adverse)
    scan = Reach(c)
    scan.T, scan.m, scan.weight = pairs.margin(x), pairs.margin(x@a.w), pairs.weights
    # A single explicit counterexample suffices for an impossibility claim over every completion.
    u = np.zeros(768)
    for _ in range(12):
        _,g = scan.objective(u)
        u = -c.rmax*g/norm(g)
    loss,g = scan.objective(u)
    lower = loss - g@u - c.rmax*norm(g)
    require(lower > .0038, "raw counterexample")
    candidate = scan.dense()
    need = scan.need

    def worst_gap(t, drop):
        worst = [max((np.logaddexp(0.,-t*m).mean()-FLAT) for m in variants) for variants in banks]
        return np.mean(sorted(worst)[drop:])

    # Each expression is convex in t. At t=0 all are zero, so a sign bracket encloses the positive endpoint.
    frontier = []
    for drop in (0,1,2):
        lo,hi = 1.e-7,1.
        require(worst_gap(lo,drop)<0 and worst_gap(hi,drop)>0, "endpoint signs")
        for _ in range(40):
            mid = (lo+hi)/2
            if worst_gap(mid,drop)<0:
                lo = mid
            else:
                hi = mid
        frontier.append(dict(max_dropped_days=drop, endpoint_interval=[lo,hi],
                             at_quarter=worst_gap(.25,drop), at_eighth=worst_gap(.125,drop),
                             at_v8_coefficient=worst_gap(a.alpha,drop)))

    # Explicit witness for the anchored softmax family. Labels chosen at v=0 stay fixed for the bound.
    ref = c.fit & (a.y>=0)
    xc = x - a.Hcur[ref].mean(0)
    labels = y.copy()
    labels[y<0] = (xc[y<0]@a.w).argmin(1)
    slope = []
    for drop in (0,1,2):
        keep = day >= a.days[3+drop]
        X = xc[keep]
        target = labels[keep]
        g = (np.einsum("ijk,j->ik", X, c.hist) - X[np.arange(len(X)),target]).mean(0)
        slope.append(dict(drop_first=drop, input_count=len(X), center=g@a.w, coeff_norm=norm(g),
                          slope_lower=g@a.w-c.rmax*norm(g),
                          row_radius_necessary=max(0.,g@a.w/norm(g))))
    require(slope[1]["slope_lower"] > .0016, "anchored counterexample")
    return dict(completions_per_day=[len(x) for x in banks],
                global_completions=int(np.prod([len(x) for x in banks])),raw_lower=lower,
                raw_witness_min_radius_lower=need, raw_witness_real_feasible_radius=norm(candidate),
                scalar_frontier=frontier, anchor_nll=slope)


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    result = evidence(Circuit(Path(sys.argv[1])))
    (out/"robust.json").write_text(json.dumps(result, indent=2,allow_nan=False)+"\n")
    print(result)
