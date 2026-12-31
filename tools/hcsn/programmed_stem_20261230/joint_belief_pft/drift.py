"""Minimax drift of the original 346 effective scores under a finite L1 budget."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import Audit, F, q, check, away, decode
from frozen import ROOT, sha, tasks, np, json, data


def encode(x):
    return [[int(i), float(x[i]).hex()] for i in np.flatnonzero(x)]


def minimize_drift(p, k, cap):
    from scipy.optimize import linprog
    # One scalar t bounds the absolute change of each old score.
    signed = p["X"] * p["y"][:, None]
    b = p["m"] + 1e-6 - signed@(p["W"][1] - p["W"][0])
    a = signed[:, k:]
    old = p["X"][p["old"], k:]
    h, n = old.shape
    matrix = np.vstack([
        np.column_stack([-a, a, np.zeros(len(b))]),
        np.column_stack([old, -old, -np.ones(h)]),
        np.column_stack([-old, old, -np.ones(h)]),
        np.r_[np.ones(2*n), 0.]])
    rhs = np.r_[-b, np.zeros(2*h), float(cap)-1e-6]
    res = linprog(np.r_[np.zeros(2*n), 1.], matrix, rhs, method="highs-ds",
                  options=dict(primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9))
    check(res.success, res.message)
    dx = res.x[:n] - res.x[n:2*n]
    pos = np.maximum(0., -res.ineqlin.marginals)
    u = pos[len(b):len(b)+h] - pos[len(b)+h:-1]
    w = p["prior"].copy()
    w[1, k:] = (dx/p["r"][k:]/2 + p["prior"][1, k:]).astype("<f4")
    w[0, k:] = -w[1, k:]
    return dict(lock=k, multiplier=1., objective="minimax", stored=data(w),
                dual=encode(pos[:len(b)]), combination=encode(u), value=res.fun)


def lower(a, k, v, cap):
    lam = decode(v["dual"], 354)
    check(min(lam.values()) >= 0)
    u = decode(v["combination"], 346)
    # Use the exact residual as the nonnegative budget multiplier.
    norm = max(F(1), sum(map(abs, u.values())))
    peak = F(0)
    for j in range(k, 60):
        x = sum(l*a.y[i]*a.h[i][j] for i, l in lam.items())
        y = sum(l*a.h[a.old[i]][j] for i, l in u.items())
        peak = max(peak, abs(x-y)/a.r[j])
    rhs = sum(l*(a.m[i]-a.y[i]*a.z[i]) for i, l in lam.items())
    return (rhs - cap*peak)/norm


def main():
    write = sys.argv[1:] == ["--write"]
    replay = sys.argv[1:] == ["--resolve"]
    check(not sys.argv[1:] or write or replay)
    ref = json.loads((ROOT / "EDITS.json").read_bytes())
    path = ROOT / "DRIFT.json"
    results = {} if write or replay else json.loads(path.read_bytes())
    for name, p in tasks():
        a = Audit(p)
        record = ref["cases"][name]["variants"]["reference_l1"]
        _, _, (base, _), _ = a.verify("reference_l1", record)
        case = results.setdefault(name, {})
        for k in (0, 24):
            for suffix, cap in (("same", base), ("full", F(4))):
                tag = "lock" + str(k) + "_" + suffix
                v = minimize_drift(p, k, cap) if write or replay else case[tag]["witness"]
                r, _, (cost, _), drift = a.verify(tag, v)
                lo = lower(a, k, v, cap)
                check(cost <= cap and r["valid_with_budget"] and 0 < lo <= drift)
                item = dict(witness=v, report=r, cap=str(cap), lower=away(lo, -1), upper=away(drift, 1),
                            gap=away(drift-lo, 1))
                if not (write or replay):
                    check(item == case[tag])
                case[tag] = item
                print(name, tag, item["lower"], item["upper"], item["gap"],
                      r["cost_l1"], r["excess_min"], flush=True)
    payload = (json.dumps(results, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if write:
        with path.open("xb") as f:
            f.write(payload)
    else:
        check(payload == path.read_bytes(), "drift replay mismatch")
    print(path.name, len(payload), sha(payload), flush=True)


if __name__ == "__main__":
    main()
