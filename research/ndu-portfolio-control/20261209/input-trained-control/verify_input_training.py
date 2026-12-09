"""Independent reconstruction of held-out rules, paired deployment and finite-sample bounds."""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import numpy as np


ARMS = ("original", "fixed", "mask", "encoder")
RISK_PRICES = (0, .125, .25, .5, 1, 2, 4, 8)
CREDIT_PRICES = (0, .00025, .001)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def shares(row):
    return float(Fraction(*map(int, row["prior"])))


def anchored_regression(x, y, weight):
    w = weight / sum(weight)
    mu, intercept = np.average(x, axis=0, weights=w), np.average(y, axis=0, weights=w)
    sd = np.sqrt(np.average((x-mu)**2, axis=0, weights=w))
    sd = np.where(sd < 1e-12, 1., sd)
    a = (x-mu)/sd
    # Augmented weighted least squares is independent of the original normal-equation solver.
    lhs = np.vstack((np.sqrt(w[:, None])*a, math.sqrt(.1)*np.eye(a.shape[1])))
    rhs = np.vstack((np.sqrt(w[:, None])*(y-intercept), np.zeros((a.shape[1], y.shape[1]))))
    coef = np.linalg.lstsq(lhs, rhs, rcond=None)[0]
    return mu, sd, coef, intercept


def costs(table):
    histories = [()]
    for depth in range(4):
        next_layer = []
        for h in histories:
            key = json.dumps(h, separators=(",", ":"))
            actual = table.get(key, "stop")
            check(actual == ("stop" if depth == 3 else "text"), "history programme differs")
            if depth < 3:
                next_layer += [h+(("text", e),) for e in (0, 1)]
        histories = next_layer
    return np.repeat([65, 140, 155], 3)


def fold_review(study, policy):
    par = read(study / "trained/FOLDS-AND-PARAMETERS.json")
    frozen = read(study / "trained/FROZEN-560-PREDICTIONS.json")
    opp = read(study / "training-opportunities/ROWS.json")
    dec = costs(read(policy))
    check(np.array_equal(dec, par["credit_upper"]), "invalid declared program charges")
    n = len(opp)
    check(n == 560 and len({r["public_sha256"] for r in opp}) == n, "public fold collision")
    weights = np.array([shares(r) for r in opp])
    mask = np.array([r["mask"] for r in opp])
    bits = np.array([[int(bool(m & (1 << j))) for j in range(4)] for m in mask])
    context = np.asarray([r["encoder_initial"] for r in opp])
    check(context.shape == (n, 32), "encoder coordinates")
    all_features = {"mask": bits, "encoder": np.column_stack((context, bits))}
    values = np.array([[[z["W"], z["R"], z["C"], z["NLL"]] for z in r["options"]] for r in opp])
    y = np.hstack((values[:, :, 0], values[:, :, 1]))
    fold = np.full(n, -1)
    for m in range(1, 16):
        order = sorted(np.where(mask == m)[0], key=lambda i: hashlib.sha256(
            ("hepta-input-policy-CV-456586-v1|" + opp[i]["public_sha256"]).encode()).digest())
        for pos, i in enumerate(order):
            fold[i] = (pos+m) % 5
    check(all(fold[i] == f["fold"] and f["public_sha256"] == opp[i]["public_sha256"]
              and f["group"] == opp[i]["group"] for i, f in enumerate(frozen)), "unexpected held-out group")
    checks, max_error = [], 0.
    for k, p in enumerate(par["folds"]):
        te = np.flatnonzero(fold == k)
        dev = np.flatnonzero(fold == (k+1) % 5)
        train = np.setdiff1d(np.arange(n), np.r_[te, dev])
        check(all(np.array_equal(ix, p[name]) for name, ix in (("FIT", train), ("DEV", dev), ("TEST", te))),
              "fold membership")
        zero = np.full(n, 4)
        baseline = np.average(values[dev, 4], axis=0, weights=weights[dev])
        for arm in ARMS:
            candidates = [zero]
            if arm == "fixed":
                candidates += [np.full(n, j) for j in range(9) if j != 4]
            elif arm in all_features:
                x = all_features[arm]
                center, sd, coeff, intercept = anchored_regression(x[train], y[train], weights[train])
                pred = ((x-center)/sd) @ coeff + intercept
                for r, c in itertools.product(RISK_PRICES, CREDIT_PRICES):
                    candidates.append(np.argmin(pred[:, :9] + r*pred[:, 9:] + c*(dec-65), axis=1))
                rule = p["rules"][arm]
                if rule["type"] == "linear":
                    for nm, val in (("center", center), ("scale", sd), ("weights", coeff), ("intercept", intercept)):
                        max_error = max(max_error, float(np.max(np.abs(np.array(rule["fit"][nm])-val))))
            feasible = []
            for j, q in enumerate(candidates):
                v = np.average(values[dev, q[dev]], axis=0, weights=weights[dev])
                if v[1] <= baseline[1]+1e-12 and v[2] <= baseline[2]+1e-12:
                    feasible.append((v[0], j))
            _, best = min(feasible)
            if arm != "original":
                check(best == p["selection"][arm]["choice"] and len(feasible) == p["selection"][arm]["feasible_candidates"],
                      "validation policy not reproduced")
            check(np.array_equal(candidates[best][te], [frozen[i]["choices"][arm] for i in te]), "test action mismatch")
            checks.append([k, arm, len(feasible), best])
    check(max_error < 1e-9, "frozen ridge coefficients")
    return frozen, weights, {"fold_arm_reconstructions": checks, "max_coefficient_discrepancy": max_error,
                             "heldout_groups": n, "realizable_program_costs": dec.tolist()}


def inverse_range(choice):
    d, credit = [(0, 65), (3, 140), (3, 155)][choice//3]
    q, b = (190-credit)/760, d/16
    low, high = 1/(2+q), 1/(1+q)
    g = lambda x: x/(1+b*x)
    if not d:
        return g(low), g(high), 0.
    x = (math.sqrt((1+b*low)*(1+b*high))-1)/b
    chord = g(low) + (x-low)*(g(high)-g(low))/(high-low)
    return g(low), g(high), max(g(x)-chord, 0.)+1e-12


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("study", type=Path)
    ap.add_argument("policy", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    s = args.study
    frozen, w, ans = fold_review(s, args.policy)
    path = s / "fresh-deployed"
    final = read(path / "RESULT.json")
    check(abs(w.sum()-1) < 1e-12, "total published prior")
    rows = [read(path / f"group-{i:03d}.json") for i in range(560)]
    check(all(r["choices"] == f["choices"] and r["group"] == f["group"] and
              r["mask"] == f["mask"] and abs(shares(r)-v) < 1e-15 for f, r, v in zip(frozen, rows, w)), "deployment drift")
    summary = {}
    for a in ARMS:
        metrics = {}
        for dest, source in [("W", "U_plugin"), ("W_RB", "U_RB_plugin"), ("R_U", "R_U"),
                             ("R_RB", "R_RB"), ("NLL", "text_NLL"), ("credits", "credits")]:
            v = np.array([r["scores"][a][source] for r in rows])
            metrics[dest] = float(np.dot(w, 1/v if dest.startswith("W") else v))
        expected = final["all"]["strategies"][a]
        for field, key in [("R_U", "R_U"), ("R_RB", "R_RB"), ("NLL", "text_NLL"), ("credits", "credits")]:
            check(abs(metrics[field]-expected[key]) < 1e-11, "final "+field)
        check(abs(1/metrics["W"]-expected["U"]) < 1e-11 and abs(1/metrics["W_RB"]-expected["U_RB"]) < 1e-11, "global NDU")
        summary[a] = metrics
    intervals = {}
    for a in ARMS[1:]:
        width_w, width_r, j_arm, j_ref, active = [], [], 0., 0., 0.
        for v, row in zip(w, rows):
            c, ref = row["choices"][a], row["choices"]["original"]
            if c == ref:
                check(row["scores"][a] == row["scores"]["original"], "common random number mismatch")
                continue
            active += v
            lo, hi, j = inverse_range(c)
            l0, h0, j0 = inverse_range(ref)
            width_w.append(v*(hi-lo+h0-l0))
            width_r.append(6*v)
            j_arm, j_ref = j_arm+v*j, j_ref+v*j0
        # Each public-group pair of fresh streams is one independent bounded cluster.
        # Six two-sided contrasts share total error .05 by the union bound.
        tw = math.sqrt(.5*math.log(240)*sum(t*t for t in width_w))
        tr = math.sqrt(.5*math.log(240)*sum(t*t for t in width_r))
        dw = summary[a]["W_RB"]-summary["original"]["W_RB"]
        dr = summary[a]["R_RB"]-summary["original"]["R_RB"]
        intervals[a] = {"changed_public_mass": active, "inverse_difference": dw,
                        "population_inverse_joint95": [dw-tw-j_ref-1e-12, dw+tw+j_arm+1e-12],
                        "proper_risk_difference": dr, "population_risk_joint95": [dr-tr-1e-12, dr+tr+1e-12],
                        "concavity_bias_allowance": [j_ref, j_arm], "hoeffding_radii": [tw, tr]}
    ans.update({"fresh": summary, "familywise_95_conditional_on_trained_rules": intervals,
                "training_rows_sha256": sha(s/"training-opportunities/ROWS.json"),
                "frozen_predictions_sha256": sha(s/"trained/FROZEN-560-PREDICTIONS.json"),
                "fresh_result_sha256": sha(path/"RESULT.json")})
    with args.output.open("x") as out:
        json.dump(ans, out, sort_keys=True, indent=2)
        out.write("\n")
    print(json.dumps(intervals), flush=True)


if __name__ == "__main__":
    main()
