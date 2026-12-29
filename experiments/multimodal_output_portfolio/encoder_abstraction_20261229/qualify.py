"""Finite-model checks of encoder-abstraction value and policy bounds."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import brentq, linprog

from .abstraction import (COSTS, Driver, backup, make_models, monotone_coupling,
                          propagation_bound, range_admission, solve)
from ..moment_ndu_risk_20261229.moment_risk import global_monotonicity_factor


def independent_value(y, p, reward, driver):
    mean = float(np.sum(p*y)); variance = float(np.sum(p*(y-mean)**2))
    rhs = mean+driver.dt*reward-driver.beta*driver.dt*(math.sqrt(1+variance/driver.dt)-1)
    return brentq(lambda u: (1+driver.dt*driver.rho)*u
                  +driver.dt*driver.curvature*math.log(math.cosh(u))-rhs,
                  -8., 1., xtol=1e-14, rtol=4*np.finfo(float).eps)


def local_checks(driver):
    rng = np.random.default_rng(29701); rows = []; transport = []
    for index in range(64):
        joint = rng.random((4, 4)); joint /= joint.sum()
        p, q = joint.sum(1), joint.sum(0)
        y, z = -2*rng.random(4), -2*rng.random(4)
        a, b = backup(y, p, -.02, driver), backup(z, q, -.02, driver)
        difference = y[:, None]-z[None, :]
        l1 = float(np.sum(joint*abs(difference)))
        l2 = math.sqrt(float(np.sum(joint*difference**2)))
        bound = driver.inverse_lipschitz*(l1+driver.beta*math.sqrt(driver.dt)*l2)
        reference_error = max(abs(a["value"]-independent_value(y,p,-.02,driver)),
                              abs(b["value"]-independent_value(z,q,-.02,driver)))
        larger = y+rng.random(4)*(-y)
        monotone_difference = backup(larger,p,-.02,driver)["value"]-a["value"]
        rows.append(dict(index=index, value_difference=abs(a["value"]-b["value"]),
            coupling_bound=bound, independent_root_error=reference_error,
            monotone_increment=monotone_difference,
            passed=bool(abs(a["value"]-b["value"]) <= bound+5e-12
                        and reference_error < 1e-12 and monotone_difference >= -5e-12)))
        if index < 16:
            if index == 0:
                p, q = np.array([1.,0.,0.,0.]), np.array([0.,0.,0.,1.])
            distance, plan, residual = monotone_coupling(p, q)
            cost = (np.arange(4)[:, None]-np.arange(4)[None, :])**2
            constraints = np.vstack([np.kron(np.eye(4),np.ones((1,4))),
                                     np.kron(np.ones((1,4)),np.eye(4))])
            reference = linprog(cost.ravel(), A_eq=constraints, b_eq=np.concatenate((p,q)),
                                bounds=(0,None), method="highs")
            if not reference.success:
                raise ArithmeticError("independent transport LP failed")
            gap = abs(distance**2-reference.fun)
            transport.append(dict(index=index, squared_wasserstein=distance**2,
                                  lp_difference=gap, marginal_residual=residual,
                                  passed=bool(gap < 1e-10 and residual < 2e-12)))
    rare = np.array([1e-8,1-1e-8]); global_factor = global_monotonicity_factor(rare,driver)
    alias_value = backup(np.array([0.,-1.]),np.array([.5,.5]),0.,driver)["value"]
    assert global_factor > 1 and alias_value < 0
    assert all(row["passed"] for row in rows+transport)
    return dict(coupling_checks=rows,transport_checks=transport,
        rare_event_example=dict(unrestricted_global_factor=global_factor,bounded_range_factor=2*driver.beta,
            conclusion="Bounded-domain monotonicity does not require a minimum atom probability"),
        lost_input_bit=dict(full_information_value=0.,compressed_value=alias_value,
            loss=-alias_value,law=[.5,.5],outcomes=[0.,-1.],
            scope="One-step independent hidden bit: any action using only the constant encoding has the same law"))


def finite_checks(driver, output):
    records, arrays = [], {}
    settings = itertools.product((1,2,4),(0.,.01,.05,.15),(29711,29712,29713))
    for index, (horizon, perturbation, seed) in enumerate(settings):
        full, abstract = make_models(horizon,perturbation,seed)
        if full[1].min() < -.1 or full[1].max() > 0 or full[2].min() < -2 or full[2].max() > 0:
            raise ValueError("qualification model left the predeclared utility/reward domain")
        vf, pf, rf = solve(full,driver); va, pa, ra = solve(abstract,driver)
        lifted = pa.repeat(2,axis=1); vp, _, rp = solve(full,driver,lifted)
        errors, stages = propagation_bound(full,abstract,va,driver)
        abstract_lift = va.repeat(2,axis=1)
        optimum_error = abs(vf-abstract_lift).max(axis=(1,2))
        evaluation_error = abs(vp-abstract_lift).max(axis=(1,2))
        regret = vf-vp; regret_max = regret.max(axis=(1,2))
        legal = all(COSTS[int(lifted[t,s,b])] <= b for t in range(horizon) for s in range(8) for b in range(4))
        passed = (np.all(optimum_error <= errors+5e-12) and np.all(evaluation_error <= errors+5e-12)
                  and np.all(regret_max <= 2*errors+1e-11) and regret.min() >= -5e-12
                  and min(vf.min(),va.min(),vp.min()) >= -2-5e-12
                  and max(vf.max(),va.max(),vp.max()) <= 5e-12 and legal)
        if perturbation == 0:
            passed = passed and optimum_error.max() < 1e-12 and regret_max.max() < 1e-12
        records.append(dict(index=index,horizon=horizon,perturbation=perturbation,seed=seed,
            value_error_by_stage=optimum_error.tolist(),policy_evaluation_error_by_stage=evaluation_error.tolist(),
            policy_regret_max_by_stage=regret_max.tolist(),bound_by_stage=errors.tolist(),stages=stages,
            exact_budget_masks_preserved=legal,maximum_implicit_residual=max(rf,ra,rp),passed=bool(passed)))
        arrays.update({f"case{index}_"+key:value for key,value in
                       (("full_values",vf),("abstract_values",va),("lifted_policy_values",vp),
                        ("full_policy",pf),("abstract_policy",pa))})
    np.savez_compressed(output/"FINITE_ARRAYS.npz",**arrays)
    assert len(records) == 36 and all(r["passed"] for r in records)
    return records


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True,exist_ok=False)
    source = Path(__file__).parent; freeze_path = source/"SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    for name, expected in freeze["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == expected
    parent = source.parent/"moment_ndu_risk_20261229/moment_risk.py"
    assert hashlib.sha256(parent.read_bytes()).hexdigest() == freeze["moment_module_sha256"]
    started = time.perf_counter()
    report = dict(schema="hepta.encoder-abstraction-qualification.v1",all_passed=False,
        source_freeze_sha256=hashlib.sha256(freeze_path.read_bytes()).hexdigest(),
        environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,device="cpu"))
    try:
        driver = Driver(); report["range_admission"] = range_admission(driver)
        report.update(local_checks(driver)); report["finite_models"] = finite_checks(driver,args.output_dir)
        report["all_passed"] = True
    except Exception:
        report["failure"] = traceback.format_exc(); raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        report["scope"] = "Conditional real-arithmetic theory and finite synthetic-model implementation checks; no learned-encoder or natural-decoder guarantee, no uniform floating-point proof"
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(all_passed=report["all_passed"],models=len(report["finite_models"]),
        elapsed_seconds=report["elapsed_seconds"],lost_input_bit=report["lost_input_bit"])),flush=True)


if __name__ == "__main__":
    main()
