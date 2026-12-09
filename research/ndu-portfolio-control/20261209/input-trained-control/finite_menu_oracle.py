"""Bound the all-input deterministic portfolio optimum of the published nine-option score table."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csr_matrix, eye, kron, vstack


def solve(path):
    b = path.read_bytes()
    data = json.loads(b, parse_float=Q)
    n, m, ref = len(data), 9, 4
    assert n == 560 and all(len(v["options"]) == m for v in data)
    p = [Q(*map(int, r["prior"])) for r in data]
    assert sum(p) == 1
    tables = [[[Q(z[k]) for k in ("W", "R", "C")] for z in r["options"]] for r in data]
    baseline = [sum(w*row[ref][k] for w, row in zip(p, tables)) for k in range(3)]
    delta = np.array([[[float(10000*w*(x[k]-r[ref][k])) for k in range(3)] for x in r] for w,r in zip(p,tables)])
    matrix = kron(eye(n, format="csr"), np.ones((1,m)), format="csr")
    scarce = csr_matrix(delta[:, :, 1:].reshape(-1, 2).T)
    obj = delta[:, :, 0].ravel()
    lp = linprog(obj, A_ub=scarce, b_ub=[0.,0.], A_eq=matrix, b_eq=np.ones(n), bounds=(0,1), method="highs")
    if not lp.success:
        raise ArithmeticError(lp.message)
    eta, nu = [Q(str(max(0., -v))) for v in lp.ineqlin.marginals]
    lower = sum(w*min(x[0]+eta*x[1]+nu*x[2] for x in row) for w,row in zip(p,tables)) - eta*baseline[1] - nu*baseline[2]
    options = [[ref]*n, np.argmax(lp.x.reshape(n,m),axis=1).tolist()]
    milp_runs = []
    for margin in (0.,1e-5):
        cons = LinearConstraint(vstack([matrix, scarce]), np.r_[np.ones(n),[-np.inf]*2],
                                np.r_[np.ones(n),[-margin]*2])
        res = milp(obj, integrality=np.ones(n*m), bounds=Bounds(0, 1), constraints=cons,
                   options={"mip_rel_gap": 2e-7, "time_limit": 70})
        milp_runs.append({"status": int(res.status), "message": str(res.message)})
        if res.x is None:
            continue
        q = np.argmax(res.x.reshape(n,m),axis=1).tolist()
        options.append(q)
        vv = [sum(w*r[a][k] for w,r,a in zip(p,tables,q)) for k in (1,2)]
        if vv[0] <= baseline[1] and vv[1] <= baseline[2]:
            break
    candidates = []
    for q in options:
        val = [sum(w*r[a][k] for w,r,a in zip(p,tables,q)) for k in range(3)]
        if val[1] <= baseline[1] and val[2] <= baseline[2]:
            candidates.append((val, q))
    values, choice = min(candidates)
    assert 0 < lower <= values[0] and len(choice) == n
    as_value = lambda f: {"exact":str(f), "approx":float(f)}
    return {"table_sha256": hashlib.sha256(b).hexdigest(), "population": n, "options": m, "baseline":list(map(as_value,baseline)),
            "candidate_W_R_C":list(map(as_value,values)), "candidate_exactly_feasible":True,
            "risk_and_credit_dual_prices":list(map(as_value,[eta,nu])), "global_inverse_lower":as_value(lower),
            "global_inverse_gap":as_value(values[0]-lower), "global_utility_interval":list(map(as_value,[1/values[0],1/lower])),
            "candidate_utility_gain_over_reference":as_value(1/values[0]-1/baseline[0]),"choices":choice,
            "milp_runs":milp_runs,"inferential_scope":"Deterministic mapping for 560 known public conditions, each selecting one of nine original choices. Rational arithmetic on the decimal table; costs and external U-statistic risk capped by the original reference on the same four training streams per input. Retrospective optimization, no assumption of population feasibility or learnability."}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rows",type=Path)
    ap.add_argument("output",type=Path)
    args = ap.parse_args()
    result=solve(args.rows)
    with args.output.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print({k:v for k,v in result.items() if k not in ("choices","milp_runs")},flush=True)
