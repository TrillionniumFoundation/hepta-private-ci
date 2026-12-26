"""Static E6 continuation edit. The LP has no reward or evaluation-law access."""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

for env in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[env] = "1"
import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
FIT = 717461095, 1024
TEST = 388209461, 4096
SMALL = (458073, 24), (839702, 36)
LIMIT = 23/64
PIN = "f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2"
if not __debug__:
    raise SystemExit("Pinned invariant checks require assertions.")


def load(evidence):
    global g, ctx, F
    assert sha256((evidence / "guard.py").read_bytes()).hexdigest() == PIN
    sys.path.insert(0, str(evidence.resolve()))
    import guard as g
    ctx, F = g.CTX, g.F


def actions(actor, public, state):
    p = actor.predict(public, state)
    q = np.asarray(p["q"])
    assert q.shape == (6,) and np.isfinite(q).all()
    return int(np.argmax(np.where(ctx.legal(public, state), q, -np.inf))), q


def inventory(public):
    """Enumerate parent-reachable states, including hypothetical failure branches."""
    rows = {}
    def visit(state):
        key = g.context.canonical(state)
        if key in rows:
            return rows[key][-1]
        a, q = actions(g.BASE, public, state)
        m, b, p = g.BASE.represent(public, state)
        net = g.BASE.network
        h = np.tanh(net["w1"] @ np.r_[p, m, b] + net["b1"])
        assert np.array_equal((net["w2"] @ h + net["b2"])[:3], q[1:4])
        dest = frozenset([a]) if a in g.TERMINAL else frozenset().union(
            *(visit(child) for child in g.children(public, state, a)))
        legal = ctx.legal(public, state)
        best = max((j for j in g.TERMINAL if legal[j]), key=lambda j: q[j])
        gap = float(q[a]-q[best])
        code = 0 if a in g.TERMINAL else (1 if dest == {best} else 2)
        assert gap >= 0
        rows[key] = state, np.r_[h, 1.], code, gap, a, best, q, dest
        return dest
    visit(ctx.initial(public))
    return rows


def training(public):
    return [(h, code, gap) for _, h, code, gap, *_ in inventory(public).values()]


def fit(rows):
    h, code, margin = map(np.asarray, zip(*rows))
    safe, protect = code == 1, code == 2
    z = int(safe.sum())
    assert z and protect.any() and h.shape == (len(rows), 49)
    eps = min(2.**-24, float(margin[protect].min())/4)
    cap = (5/8)/(7*np.sqrt(3)) * (1-2.**-32)
    report = {"safe": z, "protected": int(protect.sum()), "rows": len(rows),
              "eps": eps, "box_radius": float(cap)}
    if eps == 0:
        return np.zeros(49), dict(report, status="zero_margin_noop")
    upper = np.full(len(rows), LIMIT-eps)
    upper[protect] = np.minimum(upper[protect], margin[protect]-eps)
    left = sparse.csr_matrix(np.vstack([h, -h, -h[safe]]))
    right = sparse.vstack([sparse.csr_matrix((2*len(rows), z)), sparse.diags(margin[safe]+eps)])
    a = sparse.hstack((left, right), format="csr")
    b = np.r_[upper, np.full(len(rows), -eps), np.zeros(z)]
    objective = np.r_[np.zeros(49), -np.ones(z)]
    solution = linprog(objective, A_ub=a, b_ub=b, bounds=[(-cap, cap)]*49+[(0., 1.)]*z,
                       method="highs-ipm", options={"primal_feasibility_tolerance": 1e-9,
                                                  "dual_feasibility_tolerance": 1e-9,
                                                  "ipm_optimality_tolerance": 1e-10})
    if not solution.success:
        return np.zeros(49), dict(report, status="solver_noop", message=solution.message)
    v = solution.x[:49]
    d = h @ v
    assert d.min() >= 0 and d.max() <= LIMIT and np.all(d[protect] < margin[protect])
    assert np.linalg.norm(v)*np.sqrt(3) <= 5/8
    assert np.max(a @ solution.x-b) < 1e-8
    score = np.minimum(d[safe]/(margin[safe]+eps), 1).sum()
    assert abs(score+solution.fun) < 1e-4
    report.update(status="optimal_surrogate", objective=float(score), iterations=int(solution.nit),
                  max_constraint_residual=float(np.max(a @ solution.x-b)),
                  vector_sha256=sha256(v.astype("<f8").tobytes()).hexdigest(),
                  hidden_coefficients=int(np.count_nonzero(v[:-1])),
                  norm_all_rows=float(np.sqrt(3)*np.linalg.norm(v)),
                  reduction_range=[float(d.min()), float(d.max())])
    return v, report


def install(evidence, raw, vector):
    global selected, v
    load(evidence)
    v = vector
    model = g.codec.decode(raw)
    del model["nominal_raw"]
    selected = ctx.deploy["NumpyPolicy"](model)


def inspect(public, rows, actor, vector):
    counts = Counter()
    counts["worlds"] = 1
    actual = {}
    for key, (s, h, code, gap, a, best, q, closure) in rows.items():
        counts["states"] += 1
        counts[("parent_terminal", "safe", "unsafe")[code]] += 1
        chosen, after = actions(actor, public, s)
        assert np.array_equal(q[[0, 4, 5]], after[[0, 4, 5]])
        actual[key] = chosen
        d = float(h @ vector)
        diff = q[1:4]-after[1:4]
        assert np.max(np.abs(diff-d)) < 1e-11
        proxy = q.copy()
        proxy[1:4] -= d
        predicted = int(np.argmax(np.where(ctx.legal(public, s), proxy, -np.inf)))
        counts["proxy_mismatch"] += int(chosen != predicted)
        counts["actual_increase"] += int(diff.min() < 0)
        counts["outside_cap"] += int(d > LIMIT or d < 0)
        counts["unsafe_changed"] += int(code == 2 and chosen != a)
        counts["terminal_changed"] += int(code == 0 and chosen != a)
        counts["safe_switched"] += int(code == 1 and chosen == best)
        counts["changed_continuation"] += int(code != 0 and chosen != a and chosen not in g.TERMINAL)
        invalid = chosen != a and not (code == 1 and chosen == best and closure == {best})
        counts["violation"] += int(invalid)
    counts["worlds_with_violation"] = int(counts["violation"] > 0)
    counts["worlds_with_safe_switch"] = int(counts["safe_switched"] > 0)
    return counts, actual


def train_audit(public):
    return inspect(public, inventory(public), selected, v)[0]


def plan(public):
    _, plans, _ = g.plan(public)
    rows = inventory(public)
    assert all(plans["e6"][key] == row[4] for key, row in rows.items())
    static, choices = inspect(public, rows, selected, v)
    bias, _ = inspect(public, rows, g.EDITED, np.r_[np.zeros(48), LIMIT])
    chosen = {}
    def visit(s):
        key = g.context.canonical(s)
        if key in chosen:
            return
        if key in choices:
            a = choices[key]
            _, _, code, _, original, best, _, _ = rows[key]
            if a != original:
                static["visited_safe_switch" if code == 1 and a == best else "visited_violation"] += 1
        else:
            a = actions(selected, public, s)[0]
            static["external_state"] += 1
        chosen[key] = a
        if a not in g.TERMINAL:
            for child in g.children(public, s, a):
                visit(child)
    visit(ctx.initial(public))
    static["visited_bad_worlds"] = int(static["visited_violation"] > 0)
    # Reuse guard.score's five slots, renaming the replaced policy in the report.
    plans["deterministic"] = chosen
    return public, plans, (static, bias)


def probability(rows, label):
    successes = 0
    for row in rows:
        ok = True
        for law in g.ex.LAWS:
            a, b = row[law, "e6"], row[law, label]
            mean = lambda p: sum(x*m for x,m in p["payoff"].items())
            ok &= mean(b)-mean(a) >= F(1,200) and a["calls"]-b["calls"] >= F(1,2)
        successes += int(ok)
    bound = float(g.beta.ppf(.05, successes, len(rows)-successes+1)) if successes else 0.
    return dict(both_laws_event=successes, paired_event_probability_lower_95=bound)


def total(items):
    counts = Counter()
    for c in items:
        counts.update(c)
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=HERE.parent / "neuron_evidence")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--workers", default=3, type=int)
    args = parser.parse_args()
    load(args.evidence)
    fitdraw, testdraw = SMALL if args.smoke else (FIT, TEST)
    examples = g.worlds.sample(*fitdraw, "static-fit")
    with ProcessPoolExecutor(args.workers, initializer=load, initargs=(args.evidence,)) as pool:
        rows = [r for group in pool.map(training, examples, chunksize=8) for r in group]
    vector, study = fit(rows)
    raw, receipt = g.codec.apply(g.E6, -np.tile(vector, (3,1)), F(5,8))
    assert g.codec.restore(raw, g.E6, receipt) == g.E6
    frozen = sha256(raw).hexdigest()
    test = g.worlds.sample(*testdraw, "static-confirm")
    signature = lambda p: g.context.canonical({k: p[k] for k in g.worlds.DOMAIN})
    prior = [(g.SEED,g.N), (g.ex.SEEDS["train"],g.ex.TRAIN_N),
             (g.ex.SEEDS["test"],g.ex.TEST_N), (391600723,512), (981107352,2048),
             (109277361,16), (962153404,64), (412,2), (847,3), (16981,8)]
    if not args.smoke:
        prior.extend(SMALL)
    ids = set(map(signature, examples+test))
    assert len(ids) == len(examples)+len(test)
    assert not ids.intersection(signature(p) for seed,n in prior for p in g.worlds.sample(seed,n,"past"))
    with ProcessPoolExecutor(args.workers, initializer=install,
                             initargs=(args.evidence, raw, vector)) as pool:
        train = total(pool.map(train_audit, examples, chunksize=8))
        plans = list(pool.map(plan, test, chunksize=8))
    seal = sha256()
    for public, policies, _ in plans:
        seal.update((g.context.canonical([public, policies])+"\n").encode())
    with ProcessPoolExecutor(args.workers, initializer=g.eval_init) as pool:
        outputs = list(pool.map(g.score, plans, chunksize=12))
    scores = [o[0] for o in outputs]
    metrics, checks, guarded = g.analyze(scores)
    events = {k: probability(scores, k) for k in g.LABELS}
    assert events["guarded"]["both_laws_event"] == guarded["both_laws_event"]
    for table in [*metrics.values(), *checks.values(), events]:
        table["static"] = table.pop("deterministic")
        table["full_bias"] = table.pop("unguarded")
    assert frozen == sha256(raw).hexdigest() and g.codec.restore(raw, g.E6, receipt) == g.E6
    assert g.codec.restore(g.CANDIDATE, g.E6, g.RECEIPT) == g.E6
    print(json.dumps(dict(
        smoke=args.smoke, fit=fitdraw, test=testdraw, versions=[sys.version.split()[0], np.__version__, scipy.__version__],
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        protocol_sha256=sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest(),
        plan_sha256=seal.hexdigest(), guard_sha256=PIN, optimization=study, receipt=receipt,
        restored=True, adopted=False, train=train, static=total(p[2][0] for p in plans),
        full_bias=total(p[2][1] for p in plans), metrics=metrics, checks=checks, events=events
    ), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
