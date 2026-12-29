"""Closed-form updates from forty scalar observations, with no validation targets."""
from bisect import bisect_left
from decimal import Decimal as D, localcontext
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issuer import N, Q, S, GEOMETRY, canonical, digest, dot, feature, geometry, need, prior_row, save, test_dates


def inner(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def positive_solve(matrix, rhs):
    n = len(rhs)
    l = [[D(0)] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            r = matrix[i][j] - inner(l[i][:j], l[j][:j])
            l[i][j] = r.sqrt() if i == j else r / l[j][j]
    y = []
    for i in range(n):
        y.append((rhs[i] - inner(l[i][:i], y)) / l[i][i])
    x = [D(0)] * n
    for i in reversed(range(n)):
        x[i] = (y[i] - sum(l[j][i] * x[j] for j in range(i + 1, n))) / l[i][i]
    return x


class Design:
    def __init__(self, p, x, h, alpha):
        mass, m = sum(p), inner(p, h)
        ph = [a * b for a, b in zip(p, h)]
        moment = inner(ph, h)
        det = mass * moment - m * m
        need(det > 0 and alpha > 0, "rank")
        rows = []
        for row in x:
            u, v = inner(row, p), inner(row, ph)
            a, b = (moment * u - m * v) / det, (mass * v - m * u) / det
            rows.append([r - a - b * t for r, t in zip(row, h)])
        weighted = [[z * a for z, a in zip(row, p)] for row in rows]
        self.dual = list(zip(*weighted))
        self.matrix = [[inner(z, r) + (alpha if i == j else D(0))
                        for j, r in enumerate(rows)] for i, z in enumerate(weighted)]

    def solution(self, residual, w, cap):
        response = positive_solve(self.matrix, residual)
        delta = [inner(row, response) for row in self.dual]
        relative = max(abs(a / b) for a, b in zip(delta, w))
        scale = D("0.5") / relative if cap and relative > D("0.5") else D(1)
        total, previous, q = D(0), 0, []
        for i, (x, y) in enumerate(zip(w, delta)):
            total += x + scale * y
            now = round(total * Q) if i < N - 1 else Q
            q.append(now - previous)
            previous = now
        need(abs(total - 1) <= D("1e-34") and sum(q) == Q, "mass")
        need(not cap or min(q) > 0, "positive weights")
        return {"weights": q, "scale": str(scale), "peak_before_cap": str(relative)}


def predictions(g, responses, dates):
    prior = prior_row(g)
    w = [D(x) / Q for x in prior]
    train = g["train_dates"]
    x = [feature(g["rates"], t) for t in train]
    test = [feature(g["rates"], t) for t in dates]
    keep = [feature(g["rates"], t) for t in g["retained_dates"]]
    basis = [[D(v) / S for v in row] for row in x]
    h = [D(v) / S for v in keep[1]]
    engines = {
        "positive": Design(w, basis, h, D("1e-6")),
        "uniform": Design([D(1) / N] * N, basis, h, D("1e-6")),
        "ridge": Design([D(1)] * N, basis, h, D("1e-8")),
    }
    prior_train = [dot(prior, row) for row in x]
    base = [dot(prior, row) for row in test]
    rows = []
    for y in responses:
        need(len(y) == 40 and all(type(v) is int for v in y), "training rows")
        residual = [D(v) / S - inner(r, w) for r, v in zip(basis, y)]
        samples = sorted([(math.log(t), a - b) for t, a, b in zip(train, y, prior_train)]
                         + [(math.log(g["retained_dates"][1]), 0)])
        coords, offsets = zip(*samples)
        cheap = []
        for t, value in zip(dates, base):
            if t == 0:
                cheap.append(value)
                continue
            u = math.log(t)
            k = bisect_left(coords, u)
            if k == 0 or k == len(coords):
                adjustment = offsets[0 if k == 0 else -1]
            else:
                ratio = (u - coords[k-1]) / (coords[k] - coords[k-1])
                adjustment = round(offsets[k-1] + ratio * (offsets[k] - offsets[k-1]))
            cheap.append(value + adjustment)
        item = {"linear": {"predictions": cheap}}
        for name, engine in engines.items():
            fit = engine.solution(residual, w, name != "ridge")
            fit["predictions"] = [dot(fit["weights"], x) for x in test]
            item[name] = fit
        rows.append(item)
    return {"prior": {"weights": prior, "predictions": base}, "rows": rows}


def predict(g, feed):
    need(feed["geometry"] == GEOMETRY and feed["schema"] == "theta-hidden-v1"
         and len(feed["responses"]) == 24, "feed")
    dates = test_dates(feed["rows_sha256"])
    with localcontext() as ctx:
        ctx.prec = 54
        result = predictions(g, feed["responses"], dates)
    result.update(observation_sha256=digest(canonical(feed)), dates=dates)
    return result


if __name__ == "__main__":
    g = geometry(sys.argv[1])
    raw = Path(sys.argv[2]).read_bytes()
    need(digest(raw) == sys.argv[3], "committed observations")
    result = canonical(predict(g, json.loads(raw)))
    save(sys.argv[4], result)
    print("prediction SHA256", digest(result))
