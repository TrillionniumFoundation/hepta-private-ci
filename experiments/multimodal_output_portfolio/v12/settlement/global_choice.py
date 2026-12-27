"""Joint code and continuous output selection with branch lower bounds."""
import json
import numpy as np
from scipy.special import softmax
from model import train, losses, predict, ETA, PRICE
from terminal import entropy_costs, optimize, log_prior
from consistent import solve
from trial import source, draw


def choose(p, centers, penalty=.5):
    if not 0 <= penalty <= 2:
        raise ValueError("penalty")
    n, states = p.shape
    relax, gap, _ = optimize(p, centers)
    raw = losses(relax, centers)
    lower = entropy_costs(p, raw) - np.maximum(gap, 0.)
    q = softmax(log_prior(p) + ETA*raw.mean(1), axis=1)
    shift = np.log1p((1-p)*np.expm1(ETA*penalty))/ETA
    bounds = np.maximum(shift, lower[:, None] + penalty*(1-q))
    idx = np.arange(n)
    y = p.argmax(1)

    def branch(rows, codes):
        prior = p[rows].copy()
        prior[np.arange(len(rows)), codes] *= np.exp(-ETA*penalty)
        prior /= prior.sum(1, keepdims=True)
        out, err, _ = solve(prior, centers, code=codes)
        value = entropy_costs(prior, losses(out, centers)) + shift[rows, codes]
        if np.any(bounds[rows, codes] > value+1e-10):
            raise ArithmeticError("invalid lower bound")
        return out, value, err

    actions, incumbent, gap = branch(idx, y)
    initial = incumbent.copy()
    bounds[idx, y] = incumbent - gap
    admissible = bounds <= incumbent[:, None]+1e-11
    admissible[idx, y] = False
    rows, codes = np.nonzero(admissible)
    for start in range(0, len(rows), 64):
        r, c = rows[start:start+64], codes[start:start+64]
        out, value, err = branch(r, c)
        bounds[r, c] = value-err
        for j, row in enumerate(r):
            if value[j] < incumbent[row]:
                incumbent[row] = value[j]
                y[row] = c[j]
                for a, b in zip(actions, out, strict=True):
                    a[row] = b[j]
    residual = incumbent-bounds.min(1)
    if np.max(residual) > 1.1e-9 or np.min(residual) < -1e-10:
        raise ArithmeticError("global gap")
    return y, actions, dict(examined=int(n+len(rows)), possible=n*states,
                            largest_gap=float(residual.max()),
                            changed=int((y!=p.argmax(1)).sum()),
                            conditional_reduction=float((initial-incumbent).mean()))


def run_global(seed=764420):
    tables = source()
    model = train(*draw(tables, 764414, 4096, False, False))
    out = {}
    for i, name in enumerate(["seen", "excluded", "seen_stress", "excluded_stress"]):
        x, _, ids = draw(tables, seed+i, 1024, i%2, i>=2)
        threshold = np.expm1(-ETA*(1-PRICE))/np.expm1(-ETA)
        p, _ = predict(x, model, ((0, 1, 3, 2), threshold))
        codes, actions, stats = choose(p, model[1])
        score = losses(actions, tables)
        decoded = score.argmin(-1)
        if not np.all(decoded == codes[:, None]):
            raise ArithmeticError("inconsistent external decoding")
        content = score.mean(1)[np.arange(len(p)), ids]
        total = content+.5*(codes != ids)
        stats.update(semantic=int((codes == ids).sum()), map_semantic=int((p.argmax(1)==ids).sum()),
                     content_risk=float(np.log(np.mean(np.exp(ETA*content)))/ETA),
                     total_risk=float(np.log(np.mean(np.exp(ETA*total)))/ETA))
        out[name] = stats
    return out


if __name__ == "__main__":
    print(json.dumps(run_global(), allow_nan=False, indent=2))
