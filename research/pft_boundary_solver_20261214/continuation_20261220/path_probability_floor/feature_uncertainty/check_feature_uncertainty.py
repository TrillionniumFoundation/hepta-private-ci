"""Fixed synthetic checks of a conditional robust-boundary proof; no model I/O."""
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np


def lse(a):
    a = np.asarray(a, dtype=float)
    m = float(np.max(a))
    return m + math.log(math.fsum(math.exp(float(v)-m) for v in a))


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def main():
    start = time.perf_counter()
    rho, eps, eps_p = .95, .1, .01
    m = math.log(rho / (1-rho))
    nominal = np.array([m, 0.])
    robust = np.array([m/(1-eps), 0.])
    worst_nominal = sigmoid(nominal[0] - eps*np.linalg.norm(nominal))
    worst_robust = sigmoid(robust[0] - eps*np.linalg.norm(robust))
    least_drift = eps_p * float(np.linalg.norm(robust))
    binary = {
        "rho": rho, "epsilon": eps, "epsilon_protection": eps_p,
        "nominal_update": nominal.tolist(), "robust_update": robust.tolist(),
        "nominal_probability": sigmoid(nominal[0]),
        "worst_nominal_probability": worst_nominal,
        "worst_robust_probability": worst_robust,
        "robust_energy": float(robust@robust/2),
        "minimum_required_protection_drift": least_drift,
        "tau_0_04_feasible": bool(least_drift <= .04),
        "tau_0_02_infeasible": bool(least_drift > .02),
        "epsilon_1_zero_feature_probability": sigmoid(0.),
        "passed": bool(worst_nominal < rho and abs(worst_robust-rho)<1e-14
                       and least_drift<=.04 and least_drift>.02),
        "equality_tolerance_is_for_synthetic_formula_only": 1e-14,
    }
    h = np.array([.7, -.4])
    w0 = np.array([[.1,.8,-.3,.2,-.5,.6],[-.2,.3,.7,-.6,.1,.4]])
    sigma = np.array([[1.,.15],[.15,.8]])
    chol = np.linalg.cholesky(sigma)
    epsilon = .08
    writable, y = [0,2], 2
    inactive = [i for i in range(6) if i not in writable]
    eta = np.zeros(6)
    ua = np.zeros_like(w0)
    ub = np.zeros_like(w0)
    ua[:, writable] = [[.2, .5],[-.1,.3]]
    ub[:, writable] = [[-.1,.9],[.4,-.2]]
    z = h@w0
    def full_upper(u):
        terms = [0.]
        for k in range(6):
            if k==y:
                continue
            b = w0[:,k]-w0[:,y]+u[:,k]-u[:,y]
            a = z[k]-z[y]+h@(u[:,k]-u[:,y])
            terms.append(a+epsilon*np.linalg.norm(chol.T@b)+eta[k])
        return lse(terms)
    log_c = lse([z[k]-z[y]+epsilon*np.linalg.norm(chol.T@(w0[:,k]-w0[:,y]))+eta[k]
                 for k in inactive])
    def compressed_upper(u):
        terms = [0., log_c-h@u[:,y]+epsilon*np.linalg.norm(chol.T@u[:,y])]
        for k in writable:
            if k==y:
                continue
            b = w0[:,k]-w0[:,y]+u[:,k]-u[:,y]
            terms.append(z[k]-z[y]+h@(u[:,k]-u[:,y])+epsilon*np.linalg.norm(chol.T@b)+eta[k])
        return lse(terms)
    rows = []
    angles = np.linspace(0, 2*math.pi, 257, endpoint=False)
    for name, u in [("ua",ua),("ub",ub),("midpoint",.5*(ua+ub))]:
        actual = []
        for angle in angles:
            delta = epsilon*chol@np.array([math.cos(angle),math.sin(angle)])
            values = (h+delta)@(w0+u)
            actual.append(lse(values)-values[y])
        upper, compressed = full_upper(u), compressed_upper(u)
        rows.append({"name":name,"sampled_max_nll":max(actual),"support_upper":upper,
                     "compressed_upper":compressed,"directions":len(angles),
                     "passed":bool(max(actual)<=upper+1e-14 and upper<=compressed+1e-14)})
    convex = []
    for alpha in np.linspace(0,1,11):
        u = alpha*ua+(1-alpha)*ub
        gaps = {"support":full_upper(u)-(alpha*full_upper(ua)+(1-alpha)*full_upper(ub)),
                "compressed":compressed_upper(u)-(alpha*compressed_upper(ua)+(1-alpha)*compressed_upper(ub))}
        convex.append({"alpha":float(alpha),"jensen_gaps":gaps,
                       "passed":all(v<=1e-14 for v in gaps.values())})
    p, u = np.array([.2,-.3]), np.array([.4,.7])
    support = float(np.linalg.norm(chol.T@u))
    sign = 1. if p@u>=0 else -1.
    delta = sign*epsilon*(sigma@u)/support
    protection = {"formula":float(abs(p@u)+epsilon*support),
                  "attaining_value":float(abs((p+delta)@u)),
                  "ellipsoid_radius_squared":float(delta@np.linalg.solve(sigma,delta))}
    protection["passed"] = bool(abs(protection["formula"]-protection["attaining_value"])<1e-14
                                 and abs(protection["ellipsoid_radius_squared"]-epsilon**2)<1e-14)
    result = {"schema":"pft.feature-uncertainty.synthetic.v1",
              "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "runtime":{"python":platform.python_version(),"numpy":np.__version__},
              "binary_exact_solution":binary,"full_vocabulary_upper":rows,
              "fixed_jensen_checks":convex,"exact_protection_support":protection,
              "model_calls":0,"physical_owner_jobs":0,"hia_executions":0,
              "observed_real_model_error_radius_estimated":False,
              "all_passed":bool(binary["passed"] and all(r["passed"] for r in rows)
                                and all(r["passed"] for r in convex) and protection["passed"]),
              "scientific_scope":"Synthetic formula/bound checks only; analytical proof gives universal claims, not finite direction sampling.",
              "wall_seconds":time.perf_counter()-start}
    output = Path(__file__).with_name("SYNTHETIC_RESULTS.json")
    with output.open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(result,allow_nan=False))


if __name__ == "__main__":
    main()
