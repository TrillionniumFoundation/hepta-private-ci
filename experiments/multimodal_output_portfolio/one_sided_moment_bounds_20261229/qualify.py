"""Predeclared boundary checks, including invalid joint-moment estimates."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.optimize import brentq

from .bounds import Driver, projected_estimate, error_bound, sample_bounds
from ..moment_ndu_risk_20261229.moment_risk import hoeffding_bounds, moment_error_bound


def reference(mean, second, bound, driver, reward):
    m = np.clip(mean,-bound,0); q = np.clip(second,0,bound*bound); v = max(0,q-m*m)
    penalty = driver.beta*driver.dt*(math.sqrt(1+v/driver.dt)-1)
    rhs = m+driver.dt*reward-penalty
    return brentq(lambda u: (1+driver.dt*driver.rho)*u
                  +driver.dt*driver.curvature*math.log(math.cosh(u))-rhs,
                  -128,128,xtol=5e-15,rtol=4*np.finfo(float).eps)


def qualification():
    rows = []; invalid = 0
    for bound, beta_m, dt in itertools.product((2.,92/45),(0.,.5,2.,2.5,4.),(.05,.5)):
        driver = Driver(dt=dt,beta=beta_m/bound); true_m, true_q = -bound/2,bound*bound/2
        truth = reference(true_m,true_q,bound,driver,-.02)
        points = [(m,q) for m in (-bound,-bound/2,0.)
                  for q in (0.,m*m/2,m*m,min(bound*bound,m*m+1e-7*bound*bound),bound*bound)]
        points += [(-2*bound,-bound*bound),(bound,2*bound*bound),
                   (-2*bound,2*bound*bound),(bound,-bound*bound)]
        for mean, second in points:
            value = projected_estimate(mean,second,bound,driver,reward=-.01)
            independent = reference(mean,second,bound,driver,-.01)
            budget = error_bound(driver,bound,abs(mean-true_m),abs(second-true_q),
                                 reward_error=.01,implicit_residual=value["implicit_residual"])
            difference = abs(value["value"]-truth); root_difference = abs(value["value"]-independent)
            invalid += int(value["variance_was_clipped"])
            rows.append({"M":bound,"beta_M":beta_m,"dt":dt,"raw_mean":mean,"raw_second":second,
                "projected_mean":value["projected_mean"],"projected_second":value["projected_second"],
                "variance_was_clipped":value["variance_was_clipped"],"value_error":difference,
                "error_bound":budget,"independent_root_difference":root_difference,
                "passed":bool(difference <= budget+5e-12 and root_difference < 1e-12)})
    assert len(rows) == 380 and invalid > 0 and all(row["passed"] for row in rows)
    driver = Driver(beta=2.); bound = 2.; shift = 1e-6*bound
    base = reference(-bound,bound*bound,bound,driver,0.)
    moved = projected_estimate(-bound+shift,bound*bound,bound,driver)
    difference = abs(moved["value"]-base)
    correct = error_bound(driver,bound,shift,0,implicit_residual=moved["implicit_residual"])
    wrong = driver.inverse_lipschitz*shift
    assert difference > wrong+1e-6 and difference <= correct+5e-12
    counterexample = {"M":bound,"beta":driver.beta,"beta_M":4.,"mean_shift":shift,
        "actual_value_change":moved["value"]-base,"absolute_value_error":difference,
        "incorrect_unit_coefficient_bound":wrong,"correct_Lm_bound":correct,
        "scope":"Estimator rectangle slope; this is not a policy-solver admission test"}
    states = np.array([s for s in itertools.product(range(9),repeat=4) if sum(s) <= 8])/8
    flow_rows = []
    for budget in (.25,.5,1.,1.5,2.):
        alpha = 51*budget/160; output = -np.expm1(-alpha*states)/(-np.expm1(-alpha))
        terminal = 2*output-1-(output*output).sum(axis=1)[:,None]
        violation = float(np.max(output*output-states))
        assert violation < 1e-13 and terminal.min() >= -2-1e-13 and terminal.max() <= 1e-13
        assert abs(terminal.min()+2) < 1e-13
        flow_rows.append({"budget":budget,"states":len(states),"minimum_terminal":float(terminal.min()),
                          "squared_output_minus_share_max":violation})
    driver = Driver(); assert driver.h(-2) < -2.3
    old_errors = hoeffding_bounds(4.,10000,.05,36)
    old = moment_error_bound(driver,4.,old_errors["mean_error"],old_errors["second_error"])
    comparisons = [{"range":"symmetric [-4,4]","bound":old,"mean_error":old_errors["mean_error"],
                    "second_error":old_errors["second_error"],"mean_coefficient":1+driver.beta*4}]
    for label, bound in (("one-sided generic [-92/45,0]",92/45),("one-sided fixed profile [-2,0]",2.)):
        errors = sample_bounds(bound,10000,.05,36)
        value_bound = error_bound(driver,bound,**errors)
        comparisons.append({"range":label,"bound":value_bound,**errors,
            "mean_coefficient":max(1.,driver.beta*bound-1),"old_bound_divided_by_this_bound":old/value_bound})
    return {"all_passed":True,"boundary_cases":rows,"invalid_joint_moment_cases":invalid,
        "coefficient_counterexample":counterexample,"flow_bounds":flow_rows,
        "h_at_minus_two":float(driver.h(-2)),"generic_M":max(2,(2+.3)*driver.inverse_lipschitz),
        "fixed_profile_M":2.,"confidence_comparison":comparisons,
        "comparison_scope":"Only analytic error upper bounds under stated assumptions; no empirical sample-efficiency inference"}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True,exist_ok=False); source = Path(__file__).parent
    freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
    for name, item in freeze["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == item["sha256"]
    parent = source.parent/"moment_ndu_risk_20261229/moment_risk.py"
    assert hashlib.sha256(parent.read_bytes()).hexdigest() == freeze["base_module_sha256"]
    report = {"schema":"hepta.one-sided-moment-qualification.v1","all_passed":False,
              "source_freeze_sha256":hashlib.sha256((source/"SOURCE_FREEZE.json").read_bytes()).hexdigest()}
    started = time.perf_counter()
    try:
        report.update(qualification())
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("boundary_cases","flow_bounds")}),flush=True)


if __name__ == "__main__":
    main()
