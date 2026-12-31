"""TRAIN only. Invoke the actual upstream QP, never alter its domain checks."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frozen import ROOT, UPSTREAM, SOURCE, check, sha, tasks, rank_report, np, json, data
check(sha(UPSTREAM.read_bytes()) == SOURCE, "upstream solver digest")
sys.path.insert(0, str(UPSTREAM.parent))
import joint_margin_dual as qp
from scipy.optimize import linprog

check(Path(qp.__file__).resolve() == UPSTREAM)
ALL = np.arange(354)
BUFFERS = (1., 1.0001, 1.1)


def encode(x):
    return [[int(i), float(x[i]).hex()] for i in np.flatnonzero(x)]


def record(w, p, k, t, obj, dual, logs):
    field = (w / p["r"]).astype("<f4")
    check(np.array_equal(field[0], -field[1]))
    # For locked coordinates also enforce the original signed zero bytes.
    check(np.array_equal(field[:, :k], p["prior"][:, :k]))
    field[:, :k] = p["prior"][:, :k]
    return dict(stored=data(field), lock=k, multiplier=t, objective=obj, dual=encode(dual), log=logs)


def call(p, k, ids, w, t):
    return qp.solve_joint_margin_edit(w, p["X"][ids], p["labels"][ids],
                                     t*p["m"][ids], np.eye(60)[:, :k])


def direct(p, k, ids):
    try:
        result = call(p, k, ids, p["W"], 1.1)
    except qp.JointMarginDomainError as e:
        return dict(refused=True, reason=str(e))
    return dict(refused=False, status=result.diagnostics["numerical_status"],
                storage=result.diagnostics["actual_storage_gates_pass"])


def compact(d):
    return {x: d[x] for x in ("numerical_status", "actual_storage_gates_pass",
            "actual_max_constraint_violation", "actual_protected_drift", "active_constraints",
            "max_working_gram_condition", "actual_energy", "dual_value_float")}


def quadratic(p, k, ids, t, sequential=False):
    w = p["W"]
    active = []
    dual = np.zeros(len(ALL))
    log = dict(calls=0, storage_failures=0, order=[], status="running")
    for step in range(512):
        if sequential:
            if step == len(ids):
                log["status"] = "one_pass"
                break
            j = int(ids[step])
        else:
            pred = p["X"][ids] @ w.T
            violation = t*p["m"][ids] - p["y"][ids]*(pred[:, 1] - pred[:, 0])
            worst = int(np.argmax(violation))
            log["max_violation"] = float(violation[worst])
            if violation[worst] <= 1e-10:
                log["status"] = "tolerance"
                break
            j = int(ids[worst])
        if j in active:
            log["status"] = "stalled"
            break
        ix = np.array(active + [j])
        log["order"].append(j)
        try:
            sol = call(p, k, ix, w if sequential else p["W"], t)
        except qp.JointMarginDomainError as e:
            log.update(status="refusal", reason=str(e))
            break
        log["calls"] += 1
        log["storage_failures"] += int(not sol.diagnostics["actual_storage_gates_pass"])
        log["last"] = compact(sol.diagnostics)
        w = sol.weights
        if not sequential:
            active = ix[sol.active_queries].tolist()
            dual.fill(0)
            dual[active] = sol.alpha
    else:
        log["status"] = "cap"
    # Sequential projections have different parents. They supply no final dual.
    return record(w, p, k, t, "sequential" if sequential else "quadratic", dual, log)


def linear(p, k, t):
    x = p["X"] * p["y"][:, None]
    a = x[:, k:]
    n = a.shape[1]
    b = t*p["m"] - x @ (p["W"][1] - p["W"][0])
    # Effective binary edit is positive minus negative, in RMS coordinates.
    opt = linprog(np.ones(2*n), np.hstack([-a, a]), -b, method="highs-ds",
                  options=dict(primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9))
    check(opt.success, opt.message)
    w = p["W"].copy()
    w[1, k:] += 0.5*(opt.x[:n] - opt.x[n:])
    w[0] = -w[1]
    dual = np.maximum(-opt.ineqlin.marginals, 0.)
    return record(w, p, k, t, "linear", dual, dict(lp_status=int(opt.status), value=opt.fun))


def drift_probes(p, k):
    # Approximate the hardest old-score reconstruction by sparse signed combinations.
    # Its residual is charged at full L1 budget by the independent verifier.
    old = p["X"][p["old"], k:]
    n = len(old)
    lhs = np.hstack([old.T, -old.T])
    out = {}
    for j in p["chosen"]:
        opt = linprog(np.ones(2*n), A_eq=lhs, b_eq=p["X"][j, k:], method="highs-ds",
                      options=dict(primal_feasibility_tolerance=1e-8,
                                   dual_feasibility_tolerance=1e-8))
        out[str(j)] = dict(status=int(opt.status))
        if opt.success:
            out[str(j)]["coeff"] = encode(opt.x[:n] - opt.x[n:])
    return out


def solve(p):
    variants = {}
    for key, field, lam, scale in (("prior", p["prior"], np.zeros(len(ALL)), 1.),
                  ("reference_l1", p["reference"], p["l1_dual"], 1.1)):
        variants[key] = dict(stored=data(field), lock=0, multiplier=scale, objective=key,
                             dual=encode(lam), log={})
    audit = dict(exact_scores=direct(p, 60, p["chosen"]))
    for k in (0, 24):
        pre = "lock" + str(k)
        audit[pre] = dict(all354=direct(p, k, ALL), repair8=direct(p, k, p["chosen"]),
                          old346_rank=rank_report(p, k), reconstruction=drift_probes(p, k))
        variants[pre+"_first"] = quadratic(p, k, p["chosen"][:1], 1.1)
        variants[pre+"_sequence"] = quadratic(p, k, p["chosen"], 1.1, True)
        variants[pre+"_repair"] = quadratic(p, k, p["chosen"], 1.1)
        for t in BUFFERS:
            variants[f"{pre}_all_{t}"] = quadratic(p, k, ALL, t)
            variants[f"{pre}_l1_{t}"] = linear(p, k, t)
    return dict(variants=variants, audit=audit)


def main():
    all_results = {}
    for name, p in tasks():
        case = solve(p)
        all_results[name] = case
        for k, d in case["audit"].items():
            print(name, k, d if "all354" not in d else
                  [d["all354"], d["repair8"], [j["status"] for j in d["reconstruction"].values()]])
        for tag, v in case["variants"].items():
            lg = v["log"]
            print(name, tag, lg.get("status", lg.get("lp_status")),
                  lg.get("reason", ""), len(v["dual"]), lg.get("storage_failures", 0),
                  lg.get("max_violation", None), flush=True)
    raw = (json.dumps(dict(upstream=SOURCE, cases=all_results), sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode()
    dest = ROOT / "EDITS.json"
    if sys.argv[1:] == ["--write"]:
        with dest.open("xb") as f:
            f.write(raw)
    else:
        check(not sys.argv[1:] and raw == dest.read_bytes(), "solve replay mismatch")
    print(dest.name, len(raw), sha(raw), flush=True)


if __name__ == "__main__":
    main()
