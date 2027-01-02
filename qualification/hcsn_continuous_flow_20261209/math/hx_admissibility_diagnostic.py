#!/usr/bin/env python3
"""Read-only domain and splice diagnostics for the fixed He--Xiong sources.

This file does not modify the previously sealed reference or stabilization code.
The sufficient domain is deliberately conservative; outside it the result is
unresolved unless the local cash-flow obstruction proves the candidate invalid.
"""
from dataclasses import asdict
import json
import math
from pathlib import Path

import mpmath as mp

from verify_hx_stabilization import MPCell, load

ROOT = Path(__file__).resolve().parent
mp.mp.dps = 80


def candidate_domain(cell):
    """Three-way diagnostic; root admissibility is not inferred from b > 0."""
    p = cell.params
    b = cell.boundary
    cash = p.dividend * b + cell.recovery_value - cell.overhead
    magnitude = 1 + abs(p.dividend * b) + abs(cell.recovery_value) + abs(cell.overhead)
    tolerance = 1e-11 * magnitude
    recovery_margin = min(cell.face, cell.amortized) - cell.recovery_value
    if cash > tolerance:
        status = "invalid_local_positive_cash"
        reason = "E(0)=E_x(0)=0 forces E_xx(0)=-2*cash/sigma^2<0"
    elif cash < -tolerance and recovery_margin > tolerance:
        status = "sufficient_monotone_cash_domain"
        reason = "R<min(p,c/q) gives monotone debt by coupling; increasing cash and smooth fit give E_x>0"
    else:
        status = "necessary_not_refuted_global_unresolved"
        reason = "local obstruction absent or numerically undecided; conservative sufficient domain not established"
    bound = ((1-p.tax)*p.annual_coupon*p.maturity+p.aggregate_face) / (
        p.dividend*p.maturity+p.recovery
    )
    return {
        "status": status,
        "reason": reason,
        "cash_at_boundary": cash,
        "cash_sign_tolerance": tolerance,
        "equity_xx_boundary": -2*cash/cell.variance,
        "necessary_boundary_upper_bound": bound,
        "boundary_minus_necessary_upper_bound": b-bound,
        "monotone_debt_recovery_margin": recovery_margin,
        "aggregate_recovery_to_face": p.recovery*b/p.aggregate_face,
    }


def run():
    path = ROOT / "history/upstream_951e/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py"
    old = load("admissibility_fixed_original", path)
    stabilized = load("admissibility_fixed_stabilized", ROOT/"he_xiong_reference_stabilized.py")
    rows = []
    pairs = ((.02,0.),(.02,.2),(.2,.01),(1.,.01),(2.,.02),(10.,0.),(10.,.2))
    for maturity,premium in pairs:
        p = old.Parameters(maturity=maturity,premium=premium)
        cell = old.RolloverCell(p)
        high = MPCell(p)
        numerical = candidate_domain(cell)
        hp = high.p
        cash_hp = hp["dividend"]*high.boundary+high.recovery-high.overhead
        curvature_hp = -2*cash_hp/high.var
        curvature_diff = mp.diff(lambda x: high.equity(x), mp.mpf(0), 2)
        mapping = {
            "coupon_times_m_minus_aggregate": cell.coupon*maturity-p.annual_coupon,
            "face_times_m_minus_aggregate": cell.face*maturity-p.aggregate_face,
            "recovery_times_m_minus_alpha_b": cell.recovery_value*maturity-p.recovery*cell.boundary,
            "q_minus_r_plus_liquidity": cell.q-p.rate-p.premium,
            "cash_constructor_minus_paper_eq4": numerical["cash_at_boundary"]-(
                p.dividend*cell.boundary-(1-p.tax)*p.annual_coupon+
                p.recovery*cell.boundary/p.maturity-p.aggregate_face/p.maturity
            ),
        }
        sample=[]
        for x in (1e-8,1e-6,1e-4,1e-2,.1):
            value = high.equity(x)
            sample.append({"log_margin":x,"equity_80digit":mp.nstr(value,70),
                           "quadratic_ratio":float(value/mp.mpf(str(x))**2)})
        rows.append({
            "parameters":asdict(p),
            "boundary":cell.boundary,
            "per_unit_coupon":cell.coupon,
            "per_unit_principal":cell.face,
            "per_unit_recovery":cell.recovery_value,
            "coupon_annuity_c_over_q":cell.amortized,
            "cash_80digit":mp.nstr(cash_hp,70),
            "curvature_80digit":mp.nstr(curvature_hp,70),
            "independent_mp_diff_curvature":mp.nstr(curvature_diff,70),
            "curvature_normalized_error":float(abs(curvature_diff-curvature_hp)/(1+abs(curvature_hp))),
            "mapping_residuals":mapping,
            "domain":numerical,
            "local_value_samples":sample,
        })
    splice=[]
    for maturity,premium in pairs:
        p=old.Parameters(maturity=maturity,premium=premium)
        cell=old.RolloverCell(p)
        fixed=stabilized.RolloverCell(stabilized.Parameters(**vars(p)))
        high=MPCell(p)
        cutoff=min(.02,.1*cell.width,.1/(cell.pos-cell.neg))
        local=fixed._equity_near_boundary(cutoff,False)
        general=cell._equity_resolvent(cutoff,False)
        local_d=fixed._equity_near_boundary(cutoff,True)
        general_d=cell._equity_resolvent(cutoff,True)
        checks=[]
        for relative_step in (1e-3,1e-5,1e-7,1e-9):
            step=cutoff*relative_step
            ref=float(high.equity(cutoff,True))
            fd=(fixed.equity(cutoff+step)-fixed.equity(cutoff-step))/(2*step)
            off=.75*cutoff
            off_ref=float(high.equity(off,True))
            off_fd=(fixed.equity(off+step)-fixed.equity(off-step))/(2*step)
            checks.append({
                "step":step,
                "splice_fd":fd,
                "reference_derivative":ref,
                "splice_normalized_error":abs(fd-ref)/(1+abs(ref)),
                "away_from_splice_normalized_error":abs(off_fd-off_ref)/(1+abs(off_ref)),
                "value_jump_over_2h":(general-local)/(2*step),
            })
        splice.append({
            "maturity":maturity,"premium":premium,"cutoff":cutoff,
            "far_minus_local_value":general-local,
            "far_minus_local_derivative":general_d-local_d,
            "finite_difference_checks":checks,
        })
    report={
        "model_source":"He and Xiong (2012), Journal of Finance 67(2), Eqs. 2,3,4,6,8,11,12",
        "source_url":"https://www.princeton.edu/~wxiong/papers/rollover.pdf",
        "fixed_source_path":str(path),
        "precision_digits":80,
        "parameter_definition_conclusion":"aggregate C,P; c=C/m,p=P/m,R=alpha*b/m; aggregate (1-tax)*C in equity cash; constructor matches published equations",
        "candidate_scope":"positive smooth-fit roots; invalid candidate is not a general failure of the economic model",
        "parameter_rows":rows,
        "domain_counts":{s:sum(v["domain"]["status"]==s for v in rows) for s in (
            "invalid_local_positive_cash","sufficient_monotone_cash_domain","necessary_not_refuted_global_unresolved")},
        "splice_review":splice,
        "splice_interpretation":"floating/quadrature formulas differ slightly at the hard splice; infinitesimal numerical finite differences may amplify the jump. No long-horizon training error bound follows without Jacobian bounds.",
        "code_seal_preserved":True,
    }
    assert all(max(abs(v) for v in row["mapping_residuals"].values())<1e-10 for row in rows)
    assert max(v["curvature_normalized_error"] for v in rows)<1e-65
    assert report["domain_counts"]["invalid_local_positive_cash"]==1
    bad=rows[1]
    assert all(mp.mpf(v["equity_80digit"])<0 for v in bad["local_value_samples"][:4])
    assert report["domain_counts"]["sufficient_monotone_cash_domain"]==5
    assert report["domain_counts"]["necessary_not_refuted_global_unresolved"]==1
    output=ROOT/"hx_admissibility_diagnostic_results.json"
    output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({
        "counts":report["domain_counts"],
        "failure_parameters":bad["parameters"],
        "failure_boundary":bad["boundary"],
        "failure_cash":bad["domain"]["cash_at_boundary"],
        "failure_curvature":bad["domain"]["equity_xx_boundary"],
        "failure_local_upper_bound":bad["domain"]["necessary_boundary_upper_bound"],
        "max_mapping_abs_error":max(abs(v) for row in rows for v in row["mapping_residuals"].values()),
        "max_high_precision_curvature_error":max(row["curvature_normalized_error"] for row in rows),
        "max_splice_value_jump":max(abs(v["far_minus_local_value"]) for v in splice),
        "max_splice_derivative_jump":max(abs(v["far_minus_local_derivative"]) for v in splice),
        "results":str(output),
    },indent=2))


if __name__=="__main__":
    run()
