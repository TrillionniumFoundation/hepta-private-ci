"""Independent finite experiments for probability_boundary.py.

The full-vocabulary oracle constructs actual logits directly. The linear solve
oracle solves a dense KKT system without using the implementation's whitening,
null basis, reduced SVD, probability grouping, or energy search.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time
import numpy as np

from probability_boundary import (
    distribution_boundary,
    token_probability_boundary,
    decompose_protected,
)


def logsoftmax(z):
    z = np.asarray(z, dtype=np.float64)
    normalized = z - z.max(axis=1)[:, None]
    return normalized - np.log(np.exp(normalized).sum(axis=1))[:, None]


def kl(logq, logp):
    return np.sum(np.exp(logq) * (logq - logp), axis=1)


def dense_kkt(h, p, r, q, lam):
    d, m = h.shape[1], p.shape[0]
    lhs = np.block([
        [h.T @ h + lam * q, p.T],
        [p, np.zeros((m, m))],
    ])
    rhs = np.vstack((h.T @ r, np.zeros((m, r.shape[1]))))
    return np.linalg.solve(lhs, rhs)[:d]


def main():
    start = time.perf_counter()
    rng = np.random.default_rng(20261220)
    records = []
    # No model, no training, no retained cache and no test-set access.
    for seed in range(20):
        n, v = 5, 11
        z = rng.normal(size=(n, v)) * 2
        logq = logsoftmax(rng.normal(size=(n, v)) * 2)
        classes = np.array([8, 1, 4])
        b = distribution_boundary(z, logq, classes)
        ideal = z.copy()
        ideal[:, classes] += b.logit_target
        ideal_logp = logsoftmax(ideal)
        exact = kl(logq, ideal_logp)
        np.testing.assert_allclose(exact, b.irreducible_forward_kl, atol=3e-14, rtol=3e-13)
        np.testing.assert_allclose(np.exp(ideal_logp[:, classes]), np.exp(logq[:, classes]), atol=3e-14)
        increment = b.logit_target + rng.normal(size=b.logit_target.shape) * 0.7
        actual = z.copy()
        actual[:, classes] += increment
        actual_kl = kl(logq, logsoftmax(actual))
        diag = b.diagnostics(increment)
        np.testing.assert_allclose(actual_kl, diag["full_forward_kl"], atol=3e-14, rtol=3e-13)
        assert np.all(actual_kl <= diag["full_kl_upper_bound"] + 3e-14)
        # Target full distribution changes frozen conditional ratios, giving
        # an irreducible positive KL even at zero log-odds residual.
        assert np.min(b.irreducible_forward_kl) > 0
        records.append({
            "experiment": "full_vocabulary_information_projection",
            "seed_index": seed,
            "max_decomposition_error": float(np.max(np.abs(actual_kl-diag["full_forward_kl"]))),
            "minimum_irreducible_kl": float(np.min(b.irreducible_forward_kl)),
            "maximum_residual_bound_slack": float(np.max(diag["full_kl_upper_bound"]-actual_kl)),
        })
        # Installation error across the frozen complement needs a linear term.
        full_error = rng.normal(size=z.shape) * 0.3
        installed_logp = logsoftmax(ideal+full_error)
        qstar = np.exp(ideal_logp)
        qfull = np.exp(logq)
        linear = np.sum((qstar-qfull)*full_error,axis=1)
        rhs = exact + linear + kl(ideal_logp,installed_logp)
        observed = kl(logq,installed_logp)
        np.testing.assert_allclose(observed,rhs,atol=4e-14,rtol=4e-13)
        robust_upper = exact+linear+np.ptp(full_error,axis=1)**2/8
        assert np.all(observed <= robust_upper+4e-14)
        records.append({"experiment":"full_installation_error_identity","seed_index":seed,
                        "max_identity_error":float(np.max(np.abs(observed-rhs))),
                        "max_linear_term_abs":float(np.max(np.abs(linear)))})

    for n in [2, 17, 129]:
        z = rng.normal(size=(n, 13))
        classes = np.array([1, 4, 7, 10])
        targets = np.take(classes, np.arange(n) % len(classes))
        probabilities = np.full(n, np.exp(np.log(0.95)/n))
        b = token_probability_boundary(z, targets, classes, probabilities)
        actual = z.copy()
        actual[:, classes] += b.logit_target
        logp = logsoftmax(actual)
        observed = np.exp(logp[np.arange(n), targets])
        np.testing.assert_allclose(observed, probabilities, atol=2e-14, rtol=2e-13)
        np.testing.assert_allclose(np.exp(np.sum(logp[np.arange(n), targets])), 0.95, atol=4e-13)
        for row, target in enumerate(targets):
            unchanged = classes != target
            assert np.count_nonzero(b.logit_target[row, unchanged]) == 0
        records.append({"experiment":"prescribed_path_probability", "prefix_count":n,
                        "path_probability":float(np.exp(np.sum(logp[np.arange(n), targets]))),
                        "maximum_abs_logit_shift":float(np.max(np.abs(b.logit_target)))})

    for n, d, m in [(4, 10, 3), (17, 10, 3), (64, 10, 3)]:
        h, p, r = rng.normal(size=(n,d)), rng.normal(size=(m,d)), rng.normal(size=(n,3))
        base = rng.normal(size=(d,d))
        q = base.T @ base + np.eye(d)
        q = (q+q.T)/2
        dec = decompose_protected(h,p,q)
        for lam in [0.01, 0.5, 4.0]:
            solved = dec.solve(r,lam)
            oracle = dense_kkt(h,p,r,q,lam)
            np.testing.assert_allclose(solved["increment"],oracle,atol=2e-12,rtol=2e-11)
            assert np.linalg.norm(solved["preservation_residual"]) < 3e-13
            # KKT residual is computed directly on the original feature arrays.
            grad = h.T @ (h@oracle-r)+lam*q@oracle
            dual, *_ = np.linalg.lstsq(p.T,-grad,rcond=None)
            assert np.linalg.norm(grad+p.T@dual) < 3e-12
            records.append({"experiment":"independent_dense_kkt", "n":n,"d":d,"keep_rows":m,
                            "lambda":lam,"max_update_error":float(np.max(np.abs(solved["increment"]-oracle))),
                            "preservation_frobenius":float(np.linalg.norm(solved["preservation_residual"]))})
        base_solution = dec.solve(r,0)
        # Budget selection has no additional SVD; compare independently by KKT.
        budget = 0.17*base_solution["energy"]
        constrained = dec.solve_budget(r,budget)
        lam = constrained["regularization"]
        oracle = dense_kkt(h,p,r,q,lam)
        observed_energy = float(np.trace(oracle.T@q@oracle)/2)
        np.testing.assert_allclose(constrained["increment"],oracle,atol=3e-12,rtol=3e-11)
        assert abs(observed_energy-budget) <= max(1.0,budget)*4e-12
        assert constrained["energy"] <= budget*(1+2e-14)
        records.append({"experiment":"energy_budget_kkt","n":n,"budget":budget,
                        "energy":constrained["energy"],"lambda":lam,
                        "iterations":constrained["budget_iterations"]})

    # Rank-deficient hard boundary, including a fully preserved parameter space.
    h = np.array([[1.,0.,0.],[1.,0.,0.],[0.,1.,0.]])
    p = np.array([[0.,0.,1.],[0.,0.,2.]])
    r = np.array([[1.],[2.],[3.]])
    dec = decompose_protected(h,p)
    out = dec.solve(r,0)
    np.testing.assert_allclose(out["increment"], [[1.5],[3.],[0.]],atol=1e-14)
    np.testing.assert_allclose(out["target_residual"], [[.5],[-.5],[0.]],atol=1e-14)
    assert out["numerical_preservation_rank"] == 1
    full = decompose_protected(h,np.eye(3)).solve(r,0)
    assert not np.any(full["increment"])
    np.testing.assert_allclose(full["target_residual"],-r,atol=0)
    records.append({"experiment":"unattainable_rank_deficient_boundary",
                    "squared_logit_residual":float(np.sum(out["target_residual"]**2)),
                    "full_preservation_update_norm":float(np.linalg.norm(full["increment"]))})

    # Exact feasibility can use substantially more rows than d when compatible.
    h = rng.normal(size=(40, 7)); p = rng.normal(size=(2, 7))
    _, _, vt = np.linalg.svd(p,full_matrices=True)
    witness = vt[2:].T @ rng.normal(size=(5,3))
    r = h@witness
    out = decompose_protected(h,p).solve(r,0)
    np.testing.assert_allclose(out["increment"],witness,atol=2e-13,rtol=2e-12)
    records.append({"experiment":"compatible_overdetermined_boundary","rows":40,"dimension":7,
                    "max_update_error":float(np.max(np.abs(out["increment"]-witness)))})

    # Parameter-column owner sums use the global preservation Schur complement.
    # This oracle does not use the central solver's whitened null basis.
    for owner_count in [2, 3, 5]:
        n,m,d,c=8,3,20,3
        h,p,r=rng.normal(size=(n,d)),rng.normal(size=(m,d)),rng.normal(size=(n,c))
        metric_diagonal=np.exp(rng.normal(size=d))
        q=np.diag(metric_diagonal)
        partition=np.array_split(np.arange(d),owner_count)
        hh=np.zeros((n,n));hp=np.zeros((n,m));pp=np.zeros((m,m))
        for indices in partition:
            a=h[:,indices];b=p[:,indices];inv=1/metric_diagonal[indices]
            hh+=(a*inv)@a.T;hp+=(a*inv)@b.T;pp+=(b*inv)@b.T
        g=hh-hp@np.linalg.solve(pp,hp.T)
        alpha=np.linalg.solve(g+0.4*np.eye(n),r)
        beta=np.linalg.solve(pp,hp.T@alpha)
        assembled=np.zeros((d,c))
        for indices in partition:
            assembled[indices]=(h[:,indices].T@alpha-p[:,indices].T@beta)/metric_diagonal[indices,None]
        central=decompose_protected(h,p,q).solve(r,0.4)["increment"]
        np.testing.assert_allclose(assembled,central,atol=2e-12,rtol=2e-11)
        records.append({"experiment":"parameter_column_global_projection","owners":owner_count,
                        "max_update_error":float(np.max(np.abs(assembled-central))),
                        "keep_frobenius":float(np.linalg.norm(p@assembled))})

    # A target outside writable cannot generally attain confidence above its
    # within-complement conditional probability, even when writable logits vanish.
    z = np.array([[0.,1.,2.,3.]])
    writable = [0,1]; target=2
    p0=np.exp(logsoftmax(z))
    cap=p0[0,target]/np.sum(p0[0,[2,3]])
    candidate=z.copy();candidate[0,writable]-=100
    observed=np.exp(logsoftmax(candidate))[0,target]
    np.testing.assert_allclose(observed,cap,atol=1e-15)
    records.append({"experiment":"nonwritable_target_cap","cap":float(cap),"observed_limit":float(observed)})

    rejected=0
    invalid=[
        lambda: token_probability_boundary(z,[0],[0,1],[1.]),
        lambda: token_probability_boundary(z,[3],[0,1],[.9]),
        lambda: distribution_boundary(z,logsoftmax(z)+.1,[0,1]),
        lambda: distribution_boundary(z,logsoftmax(z),[0,1,2,3]),
        lambda: decompose_protected(np.eye(2),np.zeros((0,2)),np.array([[1.,1.],[0.,1.]])),
        lambda: decompose_protected(np.eye(2).astype(complex),np.zeros((0,2))),
    ]
    for f in invalid:
        try:f()
        except (ValueError,np.linalg.LinAlgError):rejected+=1
        else:raise AssertionError("invalid input accepted")
    records.append({"experiment":"invalid_inputs_rejected","count":rejected})

    root=Path(__file__).resolve().parent
    output={
        "schema":"hepta.pft.probability-boundary-finite-check.v1",
        "client_date":"2026-12-20",
        "seed":20261220,
        "numpy_version":np.__version__,
        "scope":{"synthetic_only":True,"real_model_runs":0,"cloud_jobs":0,
                 "training_data_reads":0,"proof_of_general_training_speedup":False,
                 "interval_arithmetic":False},
        "source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/"probability_boundary.py",Path(__file__)]},
        "records":records,
        "record_count":len(records),
        "wall_seconds":time.perf_counter()-start,
        "passed":True,
    }
    (root/"PROBABILITY_BOUNDARY_RESULTS.json").write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps({"passed":True,"record_count":len(records),"wall_seconds":output["wall_seconds"]}))


if __name__ == "__main__":
    main()
