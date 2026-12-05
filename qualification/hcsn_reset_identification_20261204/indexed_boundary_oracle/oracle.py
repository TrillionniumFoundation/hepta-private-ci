"""Qualification oracle for the explicitly indexed He-Xiong contract.

No training, fitted parameters, stochastic trajectories, or GPU execution.
The adjacent protocol and this source must be bound by a pre-execution seal.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import platform
import sys
import time
import traceback
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import IntegrationWarning, quad
from scipy.special import log_ndtr, ndtr
from scipy.stats import invgauss, levy

REFERENCE_SHA256 = "0a82fa1bd8bd8802a5c351a9b8a2e3223b3a7ca9d50acd8f12cbd1ce9141b78d"
GROWTH = (-0.01, 0.0, 0.02, 0.03355, 0.05)
CALENDAR = (0.2, 0.9, 1.7)
MARGINS = (0.08, 0.3, 0.7)
TENORS = (0.15, 0.45, 0.85)
HORIZONS = (0.25, 1.0, 2.0)
PDE_FACTORS = (1.0, 0.5)
NOMINAL = {
    "rate": 0.08, "dividend": 0.02, "volatility": 0.23,
    "premium": 0.01, "maturity": 1.0, "tax": 0.27,
    "recovery": 0.60, "annual_coupon": 6.39, "aggregate_face": 61.68,
}
TOL = {
    "cashflow_price_normalized": 1e-8,
    "quadrature_absolute_error_estimate": 1e-8,
    "pde_normalized": 2e-5,
    "boundary_value_normalized": 1e-12,
    "smooth_pasting_absolute": 1e-6,
    "fpt_absolute": 1e-10,
    "reference_fpt_absolute": 1e-12,
    "fixed_margin_gradient_absolute": 1e-7,
    "fixed_margin_gradient_relative": 1e-6,
    "fixed_value_chain_absolute": 1e-5,
    "fixed_value_chain_relative": 1e-5,
    "negative_control_nonzero": 1e-6,
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(report, name, passed, **details):
    report["checks"].append({"name": name, "passed": bool(passed), **details})


def d1(fn, x, h):
    return (fn(x - 2*h) - 8*fn(x - h) + 8*fn(x + h) - fn(x + 2*h)) / (12*h)


def d2(fn, x, h):
    return (-fn(x + 2*h) + 16*fn(x + h) - 30*fn(x) + 16*fn(x - h) - fn(x - 2*h)) / (12*h*h)


def right_d1(fn, x, h):
    return (-25*fn(x) + 48*fn(x + h) - 36*fn(x + 2*h) + 16*fn(x + 3*h) - 3*fn(x + 4*h)) / (12*h)


def normalize_difference(a, b):
    return abs(a - b) / max(1.0, abs(a), abs(b))


def independent_law(x, mu, sigma):
    """SciPy distribution parametrization; no reference.passage calls.

    An away-drift hitting law is defective: use the toward-drift IG law
    times its eventual hitting probability. Zero drift is a Levy law.
    The <=1e-12 branch is stated in the protocol and recorded per row.
    """
    scale = x*x/(sigma*sigma)
    if abs(mu) <= 1e-12:
        distribution = levy(scale=scale)
        mass = 1.0
        branch = "levy_zero_drift_with_abs_mu_le_1e-12"
    else:
        distribution = invgauss(mu=sigma*sigma/(abs(mu)*x), scale=scale)
        mass = math.exp(-2*mu*x/(sigma*sigma)) if mu > 0 else 1.0
        branch = "defective_inverse_gaussian" if mu > 0 else "inverse_gaussian"

    def cdf(t):
        return 0.0 if t <= 0 else float(mass*distribution.cdf(t))

    def pdf(t):
        return 0.0 if t <= 0 else float(mass*distribution.pdf(t))

    return cdf, pdf, branch, mass


def closed_fpt(x, horizon, mu, sigma):
    if x <= 0:
        return 1.0
    if horizon <= 0:
        return 0.0
    width = sigma*math.sqrt(horizon)
    a, b = (-x-mu*horizon)/width, (-x+mu*horizon)/width
    return float(ndtr(a) + math.exp(-2*mu*x/(sigma*sigma) + log_ndtr(b)))


def fpt_derivatives(x, horizon, mu, sigma):
    width = sigma*math.sqrt(horizon)
    a, b = (-x-mu*horizon)/width, (-x+mu*horizon)/width
    weighted_cdf = math.exp(-2*mu*x/(sigma*sigma) + log_ndtr(b))
    density = math.exp(-a*a/2)/math.sqrt(2*math.pi)
    fixed_margin_dc = 2*x/(sigma*sigma)*weighted_cdf
    dx = -2*density/width - 2*mu/(sigma*sigma)*weighted_cdf
    return fixed_margin_dc, dx


def tenor_bond(cell, x, tenor):
    if x <= 0:
        return cell.recovery_value
    if tenor == 0:
        return cell.face
    return (cell.amortized
            + (cell.face-cell.amortized)*math.exp(-cell.q*tenor)*(1-cell.passage(x, tenor))
            + (cell.recovery_value-cell.amortized)*cell.passage(x, tenor, cell.q))


def load_reference(path):
    spec = importlib.util.spec_from_file_location("indexed_oracle_reference", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not resolve the frozen reference module.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def qualify(args, report):
    seal = json.loads(Path(args.seal).read_text())
    source_path = Path(__file__).resolve()
    protocol_path = Path(args.seal).resolve().parent/"PROTOCOL.md"
    actual = {
        "oracle.py": digest(source_path),
        "PROTOCOL.md": digest(protocol_path),
        "reference": digest(args.reference),
    }
    report["input_identity"] = {
        "actual_sha256": actual, "seal_sha256": digest(args.seal),
        "reference_path": str(Path(args.reference).resolve()),
        "seal_created_utc": seal["created_utc"],
    }
    expected = {name: seal["files"][name]["sha256"] for name in actual}
    check(report, "all_frozen_inputs_match", actual == expected)
    check(report, "hard_coded_original_reference_matches", actual["reference"] == REFERENCE_SHA256)
    if actual != expected or actual["reference"] != REFERENCE_SHA256:
        raise RuntimeError("Frozen input mismatch; scientific execution refused.")

    reference = load_reference(args.reference)
    cell_cache = {}

    def cell_for(growth):
        key = float(growth)
        if key not in cell_cache:
            parameters = dict(NOMINAL, rate=NOMINAL["rate"]-key)
            cell_cache[key] = reference.RolloverCell(reference.Parameters(**parameters))
        return cell_cache[key]

    def physical_bond(growth, calendar, value, tenor):
        cell = cell_for(growth)
        index = math.exp(growth*calendar)
        x = math.log(value/(index*cell.boundary))
        return index*tenor_bond(cell, x, tenor)

    def physical_equity(growth, calendar, value):
        cell = cell_for(growth)
        index = math.exp(growth*calendar)
        x = math.log(value/(index*cell.boundary))
        return index*cell.equity(x)

    report["fixtures"] = {
        "growth": GROWTH, "calendar": CALENDAR, "margins": MARGINS,
        "tenors": TENORS, "horizons": HORIZONS, "pde_factors": PDE_FACTORS,
        "nominal_parameters": NOMINAL, "tolerances": TOL,
    }
    rows = report["rows"] = {
        "parameter_domains": [], "cashflow_quadrature": [],
        "debt_pde": [], "equity_pde": [], "boundary_conditions": [],
        "fpt_and_derivatives": [], "zero_growth_consistency": [],
    }
    omitted_debt_dt = []
    omitted_equity_dt = []
    ignored_velocity_differences = []
    omitted_boundary_level_differences = []
    sigma = NOMINAL["volatility"]
    physical_log_drift = NOMINAL["rate"]-NOMINAL["dividend"]-sigma*sigma/2
    for growth in GROWTH:
        cell = cell_for(growth)
        domain = {
            "growth": growth, "effective_rate": cell.params.rate,
            "effective_discount": cell.q, "effective_log_drift": cell.drift,
            "boundary_at_calendar_zero": cell.boundary,
        }
        rows["parameter_domains"].append(domain)
        check(report, f"domain/{growth}", all(math.isfinite(v) for v in domain.values())
              and cell.params.rate > 0 and cell.q > 0 and cell.boundary > 0)
        for x in MARGINS:
            cdf, pdf, branch, eventual_mass = independent_law(x, cell.drift, sigma)
            for tenor in TENORS:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always", IntegrationWarning)
                    coupon, coupon_err = quad(
                        lambda s: cell.coupon*math.exp(-cell.q*s)*(1-cdf(s)),
                        0, tenor, epsabs=1e-10, epsrel=1e-10, limit=200)
                    recovery, recovery_err = quad(
                        lambda s: cell.recovery_value*math.exp(-cell.q*s)*pdf(s),
                        0, tenor, epsabs=1e-10, epsrel=1e-10, limit=200)
                principal = cell.face*math.exp(-cell.q*tenor)*(1-cdf(tenor))
                integral_price = coupon+principal+recovery
                closed_price = tenor_bond(cell, x, tenor)
                gap = normalize_difference(closed_price, integral_price)
                warning_messages = [str(item.message) for item in caught]
                row = {
                    "growth": growth, "margin": x, "tenor": tenor,
                    "independent_law": branch, "eventual_hit_mass": eventual_mass,
                    "coupon_pv": coupon, "principal_pv": principal,
                    "recovery_pv": recovery, "integral_price": integral_price,
                    "closed_price": closed_price, "normalized_gap": gap,
                    "quad_error_estimates": [coupon_err, recovery_err],
                    "quadrature_warnings": warning_messages,
                }
                rows["cashflow_quadrature"].append(row)
                check(report, f"cashflow/{growth}/{x}/{tenor}",
                      gap <= TOL["cashflow_price_normalized"]
                      and max(coupon_err, recovery_err) <= TOL["quadrature_absolute_error_estimate"]
                      and not warning_messages)

        for calendar in CALENDAR:
            index = math.exp(growth*calendar)
            wall = index*cell.boundary
            smooth = []
            for factor in PDE_FACTORS:
                step = factor*1e-4*wall
                smooth.append(right_d1(lambda v: physical_equity(growth, calendar, v), wall, step))
            value_match = physical_equity(growth, calendar, wall)
            recovery_match = physical_bond(growth, calendar, wall, 0.45)
            terminal_match = physical_bond(growth, calendar, wall*math.exp(0.3), 0)
            row = {
                "growth": growth, "calendar": calendar, "wall": wall,
                "equity_at_wall": value_match, "right_derivatives": smooth,
                "recovery_price": recovery_match,
                "recovery_required": NOMINAL["recovery"]*wall/NOMINAL["maturity"],
                "terminal_price": terminal_match, "terminal_required": index*cell.face,
                "corner_default_and_maturity_not_tested": True,
            }
            rows["boundary_conditions"].append(row)
            check(report, f"boundary/{growth}/{calendar}",
                  abs(value_match) <= TOL["boundary_value_normalized"]
                  and max(abs(v) for v in smooth) <= TOL["smooth_pasting_absolute"]
                  and normalize_difference(recovery_match, row["recovery_required"])
                      <= TOL["boundary_value_normalized"]
                  and normalize_difference(terminal_match, row["terminal_required"])
                      <= TOL["boundary_value_normalized"])
            for x in MARGINS:
                value = wall*math.exp(x)
                for factor in PDE_FACTORS:
                    ht, hv, htenor = factor*1e-3, factor*2e-4*value, factor*2e-4
                    eq = physical_equity(growth, calendar, value)
                    equity_terms = {
                        "calendar": d1(lambda t: physical_equity(growth, t, value), calendar, ht),
                        "asset_drift": (NOMINAL["rate"]-NOMINAL["dividend"])*value
                            *d1(lambda v: physical_equity(growth, calendar, v), value, hv),
                        "diffusion": sigma*sigma*value*value/2
                            *d2(lambda v: physical_equity(growth, calendar, v), value, hv),
                        "discount": -NOMINAL["rate"]*eq,
                        "asset_payout": NOMINAL["dividend"]*value,
                        "after_tax_coupon": -(1-NOMINAL["tax"])*NOMINAL["annual_coupon"]*index,
                        "new_issue": physical_bond(growth, calendar, value, NOMINAL["maturity"]),
                        "maturing_principal": -index*cell.face,
                    }
                    eq_residual = sum(equity_terms.values())
                    eq_scale = 1+sum(abs(v) for v in equity_terms.values())
                    eq_normalized = abs(eq_residual)/eq_scale
                    omitted = abs(eq_residual-equity_terms["calendar"])/eq_scale
                    rows["equity_pde"].append({
                        "growth": growth, "calendar": calendar, "margin": x,
                        "value": value, "step_factor": factor, "price": eq,
                        "terms": equity_terms, "residual": eq_residual,
                        "normalized_residual": eq_normalized,
                        "omitted_calendar_term_normalized_residual": omitted,
                    })
                    check(report, f"equity_pde/{growth}/{calendar}/{x}/{factor}",
                          eq_normalized <= TOL["pde_normalized"])
                    if growth != 0:
                        omitted_equity_dt.append(omitted)
                    for tenor in TENORS:
                        debt = physical_bond(growth, calendar, value, tenor)
                        terms = {
                            "calendar": d1(lambda t: physical_bond(growth, t, value, tenor), calendar, ht),
                            "minus_remaining_maturity": -d1(
                                lambda tau: physical_bond(growth, calendar, value, tau), tenor, htenor),
                            "asset_drift": (NOMINAL["rate"]-NOMINAL["dividend"])*value*d1(
                                lambda v: physical_bond(growth, calendar, v, tenor), value, hv),
                            "diffusion": sigma*sigma*value*value/2*d2(
                                lambda v: physical_bond(growth, calendar, v, tenor), value, hv),
                            "discount": -(NOMINAL["rate"]+NOMINAL["premium"])*debt,
                            "coupon": cell.coupon*index,
                        }
                        residual = sum(terms.values())
                        scale = 1+sum(abs(v) for v in terms.values())
                        normalized = abs(residual)/scale
                        omitted = abs(residual-terms["calendar"])/scale
                        rows["debt_pde"].append({
                            "growth": growth, "calendar": calendar, "margin": x,
                            "tenor": tenor, "value": value, "step_factor": factor,
                            "price": debt, "terms": terms, "residual": residual,
                            "normalized_residual": normalized,
                            "omitted_calendar_term_normalized_residual": omitted,
                        })
                        check(report, f"debt_pde/{growth}/{calendar}/{x}/{tenor}/{factor}",
                              normalized <= TOL["pde_normalized"])
                        if growth != 0:
                            omitted_debt_dt.append(omitted)

        boundary_derivative = d1(lambda c: cell_for(c).boundary, growth, 2e-5)
        for x in MARGINS:
            fixed_initial_value = cell.boundary*math.exp(x)
            cdf, _, branch, eventual_mass = independent_law(x, physical_log_drift-growth, sigma)
            for horizon in HORIZONS:
                mu = physical_log_drift-growth
                closed = closed_fpt(x, horizon, mu, sigma)
                independent = cdf(horizon)
                reference_probability = cell.passage(x, horizon)
                fixed_margin_dc, dx = fpt_derivatives(x, horizon, mu, sigma)
                hc = 1e-5
                fd_fixed_margin = (
                    closed_fpt(x, horizon, physical_log_drift-(growth+hc), sigma)
                    - closed_fpt(x, horizon, physical_log_drift-(growth-hc), sigma))/(2*hc)

                def fixed_value_probability(c):
                    shifted_margin = math.log(fixed_initial_value/cell_for(c).boundary)
                    if shifted_margin <= 0:
                        raise RuntimeError("Fixed-value derivative fixture crossed the stopping boundary.")
                    return closed_fpt(shifted_margin, horizon, physical_log_drift-c, sigma)

                fd_fixed_value = (fixed_value_probability(growth+hc)
                                  - fixed_value_probability(growth-hc))/(2*hc)
                boundary_level_term = -boundary_derivative/cell.boundary*dx
                total_chain = fixed_margin_dc+boundary_level_term
                score_bound = math.sqrt(horizon)/(2*sigma)
                ignored_velocity = closed_fpt(x, horizon, physical_log_drift, sigma)
                ignored_velocity_differences.append(abs(closed-ignored_velocity))
                omitted_boundary_level_differences.append(abs(boundary_level_term))
                row = {
                    "growth": growth, "margin": x, "horizon": horizon, "relative_drift": mu,
                    "closed_fpt": closed, "independent_fpt": independent,
                    "reference_fpt": reference_probability,
                    "independent_law": branch, "eventual_hit_mass": eventual_mass,
                    "fixed_margin_analytic_dc": fixed_margin_dc,
                    "fixed_margin_centered_fd_dc": fd_fixed_margin,
                    "fixed_margin_score_bound": score_bound,
                    "first_passage_initial_calendar_time": 0.0,
                    "fixed_value_initial_V0": fixed_initial_value,
                    "boundary_derivative_5point_fd": boundary_derivative,
                    "analytic_margin_derivative": dx,
                    "boundary_level_chain_term": boundary_level_term,
                    "fixed_value_total_chain": total_chain,
                    "fixed_value_centered_fd_total": fd_fixed_value,
                    "fixed_value_derivative_is_not_bounded_by_the_fixed_margin_score_claim": True,
                    "ignored_boundary_velocity_fpt": ignored_velocity,
                }
                rows["fpt_and_derivatives"].append(row)
                ident = f"{growth}/{x}/{horizon}"
                check(report, "fpt/"+ident, -1e-12 <= closed <= 1+1e-12
                      and abs(closed-independent) <= TOL["fpt_absolute"]
                      and abs(closed-reference_probability) <= TOL["reference_fpt_absolute"])
                check(report, "fixed_margin_gradient/"+ident,
                      abs(fixed_margin_dc-fd_fixed_margin)
                      <= TOL["fixed_margin_gradient_absolute"]
                      + TOL["fixed_margin_gradient_relative"]*abs(fixed_margin_dc)
                      and fixed_margin_dc > 0
                      and fixed_margin_dc <= score_bound+1e-10)
                check(report, "fixed_value_chain/"+ident,
                      abs(total_chain-fd_fixed_value)
                      <= TOL["fixed_value_chain_absolute"]
                      + TOL["fixed_value_chain_relative"]*abs(total_chain))

    zero = cell_for(0.0)
    for x in MARGINS:
        value = zero.boundary*math.exp(x)
        eq = physical_equity(0.0, 0.9, value)
        debt = physical_bond(0.0, 0.9, value, NOMINAL["maturity"])
        rows["zero_growth_consistency"].append({
            "margin": x, "equity": eq, "reference_equity": zero.equity(x),
            "debt": debt, "reference_debt": zero.bond(x),
        })
        check(report, f"zero_growth/{x}",
              normalize_difference(eq, zero.equity(x)) <= 1e-12
              and normalize_difference(debt, zero.bond(x)) <= 1e-12)

    controls = {
        "omit_debt_calendar_derivative_max_normalized_residual": max(omitted_debt_dt),
        "omit_equity_calendar_derivative_max_normalized_residual": max(omitted_equity_dt),
        "ignore_boundary_velocity_max_fpt_difference": max(ignored_velocity_differences),
        "omit_boundary_level_max_derivative_difference": max(omitted_boundary_level_differences),
    }
    report["negative_controls"] = controls
    for name, value in controls.items():
        check(report, "negative_control/"+name, value > TOL["negative_control_nonzero"])

    expected_counts = {
        "parameter_domains": 5, "cashflow_quadrature": 45,
        "debt_pde": 270, "equity_pde": 90, "boundary_conditions": 15,
        "fpt_and_derivatives": 45, "zero_growth_consistency": 3,
    }
    counts = {key: len(value) for key, value in rows.items()}
    report["row_counts"] = counts
    check(report, "complete_fixture_grid", counts == expected_counts)
    report["summary_metrics"] = {
        "max_cashflow_normalized_gap": max(r["normalized_gap"] for r in rows["cashflow_quadrature"]),
        "max_debt_pde_normalized_residual": max(r["normalized_residual"] for r in rows["debt_pde"]),
        "max_equity_pde_normalized_residual": max(r["normalized_residual"] for r in rows["equity_pde"]),
        "max_smooth_pasting_absolute": max(abs(v) for r in rows["boundary_conditions"] for v in r["right_derivatives"]),
        "max_fpt_independent_absolute_gap": max(abs(r["closed_fpt"]-r["independent_fpt"]) for r in rows["fpt_and_derivatives"]),
        "max_fixed_margin_gradient_absolute_gap": max(abs(r["fixed_margin_analytic_dc"]-r["fixed_margin_centered_fd_dc"]) for r in rows["fpt_and_derivatives"]),
        "max_fixed_value_chain_absolute_gap": max(abs(r["fixed_value_total_chain"]-r["fixed_value_centered_fd_total"]) for r in rows["fpt_and_derivatives"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", required=True)
    parser.add_argument("--seal", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists() or output.is_symlink():
        parser.error("Refusing to overwrite an existing result path.")
    started = time.perf_counter()
    report = {
        "schema": "indexed-moving-boundary-oracle-v1",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "training_performed": False, "gpu_used": False,
        "stochastic_samples_generated": 0, "checks": [],
        "runtime": {
            "python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "platform": platform.platform(),
        },
        "scope": (
            "Deterministic qualification of the stated absolute-calendar indexed contract; "
            "not the original nominal-cashflow contract, arbitrary moving-boundary pricing, "
            "a new dataset, a training experiment, or a full-network performance claim. "
            "Fixed-V0 total-derivative checks use a finite-difference boundary derivative; "
            "no closed-form b'(c) claim. Finite differences and quadrature are numerical checks."
        ),
    }
    try:
        qualify(args, report)
    except Exception as exc:
        report["fatal_error"] = {
            "type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
        }
        check(report, "completed_without_fatal_exception", False)
    nonfinite = []

    def json_safe(value, location):
        if isinstance(value, float) and not math.isfinite(value):
            nonfinite.append({"location": location, "value": repr(value)})
            return None
        if isinstance(value, dict):
            return {key: json_safe(item, f"{location}/{key}") for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [json_safe(item, f"{location}/{idx}") for idx, item in enumerate(value)]
        return value

    report = json_safe(report, "")
    if nonfinite:
        report["nonfinite_numeric_values"] = nonfinite
        check(report, "all_numeric_outputs_finite", False)
    failures = [item for item in report["checks"] if not item["passed"]]
    report["check_count"] = len(report["checks"])
    report["failure_count"] = len(failures)
    report["status"] = "PASS" if not failures else "FAIL"
    report["elapsed_compute_before_serialization_seconds"] = time.perf_counter()-started
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({
        "output": str(output), "status": report["status"],
        "checks": report["check_count"], "failures": report["failure_count"],
        "result_sha256": digest(output),
    }))
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
