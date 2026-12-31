"""Post-hoc extension. Minimize energy subject to the actual prior L1 spend."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frozen import ROOT, UPSTREAM, SOURCE, check, sha, tasks, np, json, data
check(sha(UPSTREAM.read_bytes()) == SOURCE)
sys.path.insert(0, str(UPSTREAM.parent))
from joint_margin_dual import solve_joint_margin_edit
from scipy.optimize import minimize


def encode(x):
    return [[int(i), float(x[i]).hex()] for i in np.flatnonzero(x)]


def fit(p, k, t, eps, saving):
    v = p["W"][1] - p["W"][0]
    old = 2*(p["reference"][1].astype(float)-p["prior"][1])*p["r"]
    cap = np.abs(old).sum()-saving
    all_rows = p["X"]*p["y"][:, None]
    a = all_rows[:, k:]
    b = t*p["m"] + eps - all_rows@v
    seen, ids = set(), []
    for i in range(len(a)):
        key = tuple(np.r_[a[i], b[i]])
        if key not in seen:
            ids.append(i)
            seen.add(key)
    ids = np.array(ids)
    A, rhs = a[ids], b[ids]

    def objective(x):
        lam, nu = x[:-1], x[-1]
        g = A.T@lam
        soft = np.sign(g)*np.maximum(abs(g)-nu, 0.)
        return (soft@soft + nu*cap - rhs@lam,
                np.r_[2*A@soft - rhs, cap - 2*np.abs(soft).sum()])

    # This routine proposes the support and signs only. Preserve any failures.
    size = len(ids)+1
    z = minimize(objective, np.zeros(size), method="L-BFGS-B", bounds=[(0, None)]*size,
                 jac=True, options=dict(ftol=1e-18, gtol=1e-12, maxcor=25, maxiter=10000))
    lam, nu = z.x[:-1], z.x[-1]
    rows = np.flatnonzero(lam > 1e-9)
    g = A.T@lam
    cols = np.flatnonzero(abs(g) > nu + 1e-9)
    signs = np.sign(g[cols])
    # Positive margins required by the module. The shift cancels algebraically.
    C = np.vstack([A[rows][:, cols], -signs])
    d = np.r_[rhs[rows], -cap]
    u = np.linalg.lstsq(C, 1.e-4-d, rcond=None)[0]
    result = solve_joint_margin_edit(np.vstack([-.5*u, .5*u]), C,
                                     np.ones(len(d), dtype=int), d+C@u)
    x = np.zeros(60)
    x[k+cols] = 2*result.requested_delta[1]
    dual = np.zeros(len(d))
    dual[result.active_queries] = result.alpha
    actual = np.zeros(len(a))
    actual[ids[rows]] = dual[:-1]
    s = a.T@actual
    residual = np.max(abs(2*np.sign(s)*np.maximum(abs(s)-dual[-1], 0.) - x[k:]))
    # Convert the effective edit back to original units and serialize both classes.
    w = p["prior"].copy()
    w[1, k+cols] = (x[k+cols]/p["r"][k+cols]/2 + p["prior"][1, k+cols]).astype("<f4")
    w[0, k+cols] = -w[1, k+cols]
    info = result.diagnostics
    log = dict(unique_inputs=len(ids), support_guess_status=int(z.status),
               support_guess_message=str(z.message), support_guess_success=bool(z.success),
               support_guess_iterations=int(z.nit), dual_gradient_min=float(min(z.jac)),
               support_cols=(cols+k).tolist(), support_rows=ids[rows].tolist(),
               sign_proposal=signs.tolist(), kkt_max=float(residual),
               f64_margin_gap=float(min(a@x[k:]-b)), f64_budget_gap=float(cap-np.abs(x).sum()),
               qp={key: info[key] for key in ("numerical_status", "actual_storage_gates_pass",
                   "max_working_gram_condition", "actual_max_constraint_violation", "inner_solves")})
    return dict(lock=k, objective="capped_energy", multiplier=t, construction_extra=eps,
                construction_saving=saving, log=log, stored=data(w),
                dual=encode(actual), nu=float(dual[-1]).hex())


def main():
    out = {}
    for name, p in tasks():
        variants = {}
        for k in (0, 24):
            pre = "lock" + str(k)
            variants[pre+"_same"] = fit(p, k, 1., 1e-7, 1e-7)
            variants[pre+"_trim"] = fit(p, k, 1., 1e-7, .001)
        # With lock24 this stricter budget is provably infeasible (check_budget.py).
        variants["lock0_strict"] = fit(p, 0, 1.1, 0., 0.)
        out[name] = variants
        for key, rec in variants.items():
            lg = rec["log"]
            print(name, key, lg["support_guess_status"], lg["unique_inputs"],
                  lg["qp"]["numerical_status"], lg["kkt_max"], flush=True)
    raw = (json.dumps(dict(upstream=SOURCE, cases=out), sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode()
    dest = ROOT / "CAPPED.json"
    if sys.argv[1:] == ["--write"]:
        with dest.open("xb") as f:
            f.write(raw)
    else:
        check(not sys.argv[1:] and raw == dest.read_bytes(), "budget replay mismatch")
    print(dest.name, len(raw), sha(raw), flush=True)


if __name__ == "__main__":
    main()
