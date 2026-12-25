"""Develop, lock and score 64 marginal convex programs. Only development gradients choose weights."""
from pathlib import Path
import json
import os
import numpy as np
from scipy.optimize import minimize
from av_data import digest, dump
from ewt_score import corpus, rows, summary
from joint_dates import SEEDS
from resource_opt import require

FLOOR = 1./128.
BODIES = ("leak", "centered")


def solve(x):
    require(x.shape[1] == 3 and x.min() > 0. and x.max() <= 1., "true-class probabilities")
    def fg(w):
        score = x @ w
        return -float(np.log(score).mean()), -np.mean(x/score[:, None], 0)
    out = minimize(fg, np.ones(3)/3., method="SLSQP", jac=True, bounds=[(0., 1.)]*3,
             constraints=[dict(type="eq", fun=lambda z: z.sum()-1., jac=lambda z: np.ones(3))],
             options=dict(maxiter=500, ftol=1.e-14))
    w = out.x.clip(0., 1.)
    w /= w.sum()
    v, g = fg(w)
    gap = float(w @ g-g.min())
    require(out.success and -1.e-12 <= gap < 1.e-6, "linearized gap")
    return w, gap, v


def mix(w, p, c, n):
    raw = w[..., :1]*p+w[..., 1:2]*c+w[..., 2:]*n
    return (1.-FLOOR)*raw+FLOOR*p


def build(root):
    d = corpus()
    fits, base = [json.loads(Path("ewt-"+k+".json").read_bytes()) for k in ("fits", "count")]
    require(all(digest(k) == v for r in (fits, base) for k, v in r["sources"].items()), "source")
    def read(name, expected, part):
        path = root/(name+".npz")
        require(digest(path) == expected, "probability file")
        with np.load(path, allow_pickle=False) as z:
            return z[part]
    p = np.array(base["prior"])
    def operands(part, body):
        c = read("count", base["predictions"], part)
        n = []
        for seed in SEEDS:
            name = f"{body}_log_{seed}"
            n.append(read(name, fits["models"][name]["predictions"], part))
        return c, np.stack(n)
    book = {}
    for b in BODIES:
        c, n = operands("dev", b)
        y = d["dev"][:, 8:]
        w, gap, cost = np.empty((4, 8, 3)), np.empty((4, 8)), np.empty((4, 8))
        for t, i in np.ndindex(4, 8):
            a = np.arange(len(y))
            j = y[:, i]
            vals = [np.broadcast_to(v, (3, len(y))) for v in (p[i, j], c[a, t, i, j], n[:, a, t, i, j])]
            x = np.stack(vals, -1).reshape(-1, 3)
            w[t, i], gap[t, i], cost[t, i] = solve(x)
        book[b] = dict(weights=w.tolist(), bound=gap.tolist(), mean=w.mean((0, 1)).tolist(),
                       avg_dev=float(cost.mean()), max_gap=float(gap.max()))
    lock = dict(arms=book, eps=FLOOR, floor=float(p.min()*FLOOR), kl=float(-np.log(p.min()*FLOOR)),
                erosion=float(-np.log1p(-FLOOR)), sources={k: digest(k) for k in
                ("ewt_blend.py", "ewt-fits.json", "ewt-count.json", "FALLBACK.md", "ewt_score.py")})
    dump(Path("ewt-blend.json"), lock)
    report = {}
    for b in BODIES:
        w = np.array(book[b]["weights"])
        print(b, book[b]["mean"], book[b]["max_gap"])
        report[b] = {}
        for part in ("dev", "test"):
            c, n = operands(part, b)
            forecasts = mix(w, p, c, n)
            require(forecasts.min() >= lock["floor"], "floor")
            r = [rows(q, d[part][:, 8:]) for q in forecasts]
            averaged = {k: np.mean([a[k] for a in r], 0) for k in r[0]}
            if part == "dev":
                require(averaged["log"].mean() <= book[b]["avg_dev"]+lock["erosion"], "change")
            report[b][part] = summary(averaged, d[part+"_novel"])
            print(part, [r["means"] for r in report[b][part].values()])
    dump(Path("ewt-blend-eval.json"), dict(scores=report, source=digest("ewt-blend.json")))


if __name__ == "__main__":
    build(Path(os.environ["EWT_ROOT"]))
