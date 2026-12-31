"""Bounded checks accompanying the complete-observation identifiability proof.

This runner reports outward inclusion bounds separately from high-precision
and binary64 numerical evidence. No numerical rank test is used as a theorem.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import time
import uuid

import mpmath as mp
import numpy as np
import scipy

from model import ASSETS, CENTER, COUPON, HALF_WIDTHS, MATURITY, ClosedHX
from model import interval_cdf, physical_theta, reconstruct_from_statistics


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REFERENCE_HEAD = "31c70c29434b8b7a9a356b827a359b0cbcb4e429"
PINS = {
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py":
        "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6",
    "tools/hcsn/feature_gauge_20261230/gauge.py":
        "d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d",
    "tools/hcsn/parameter_gauge_20261230/gauge.py":
        "8a0a4eb883512be0ac2c8809c186a1bd2b9d69bf8828cc99de55f51dfa0f76bb",
    "tools/hcsn/parameter_flow_20261230/model.py":
        "dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes():
    result = {path: sha(REPO / path) for path in PINS}
    for name in ("model.py", "verify.py", "THEOREM_ZH.md", "PROTOCOL_ZH.md", "SOURCE_MANIFEST.json"):
        result[str((HERE / name).relative_to(REPO))] = sha(HERE / name)
    return result


def interval_panel():
    mp.iv.dps = 60
    iv = mp.iv
    eta = [iv.mpf(c) + iv.mpf([-1, 1]) * iv.mpf(w) for c, w in zip(CENTER, HALF_WIDTHS)]
    theta = physical_theta(eta, context=iv)
    h = ClosedHX(theta, context=iv, cdf=interval_cdf)
    margins, coefficient = h.margins(), h.tail_coefficient()
    # Exact rational time rectangles, enclosed outward; no binary-float 1/3.
    u = iv.mpf([(h.m / 4).a, (h.m / 3).b])
    v = iv.mpf([(2 * h.m / 3).a, (3 * h.m / 4).b])
    x1, x2 = [iv.log(iv.mpf(asset) / h.b) for asset in ASSETS]
    gap = (x2 ** 2 - x1 ** 2) / (2 * h.s2)

    def density(x, t):
        return x / (h.sigma * iv.sqrt(2 * iv.pi * t ** 3)) * iv.exp(-(x + h.mu * t) ** 2 / (2 * h.s2 * t))

    integrand = density(x1, u) * density(x2, v)
    integrand *= (1 - iv.exp(-gap * (1 / u - 1 / v))) * (iv.exp(-h.R * u) - iv.exp(-h.R * v))
    rectangle = h.discount * (h.m / 12) ** 2 * integrand
    lower = (".04", ".01", ".08", "0", "0", ".0001", ".01", ".5", "20")
    upper = (".15", ".2", ".8", "1", ".6", ".1", "20", "10", "100")
    checks = dict(
        declared_box_strictly_inside_r11=all(value.a > iv.mpf(lo).b and value.b < iv.mpf(hi).a
                                             for value, lo, hi in zip(theta, lower, upper)),
        tail_coefficient_uniformly_nonzero=coefficient.a > iv.mpf("-47").b and coefficient.b < iv.mpf("-34").a,
        boundary_contained_between_64_and_71=h.b.a > 64 and h.b.b < 71,
        stopping_and_literal_r11_branch_margins=all(value.a > 0 for value in margins.values()),
        determinant_uniform_lower_bound=rectangle.a > iv.mpf("0.0000004").b,
    )
    return dict(interval_dps=60, center=list(CENTER), half_widths=list(HALF_WIDTHS),
                fixed_maturity=MATURITY, fixed_coupon=COUPON, physical_assets=list(ASSETS),
                tail_coefficient_enclosure=str(coefficient),
                tail_coefficient_containing_rational_bounds=["-47", "-34"],
                margins={name: str(value) for name, value in margins.items()},
                determinant_rectangle_contribution_enclosure=str(rectangle),
                determinant_strict_lower_bound="0.0000004",
                determinant_note="Only the rectangle contribution is enclosed above; the full positive determinant is at least its lower endpoint.",
                conditional_q_H_residual_error_multiplier="5000000",
                conditional_error_scope="Only q,H when all other recovered quantities and F,G are exact and each ODE residual error is at most epsilon.",
                checks={key: bool(value) for key, value in checks.items()})


def observed_jets(observer, boundary):
    def equity(asset):
        call = observer(asset)[0]
        return boundary * call / (1 - call)
    result = []
    for text in ASSETS:
        asset = mp.mpf(text)
        _, F, G = observer(asset)
        result.append((asset, equity(asset), mp.diff(equity, asset, addprec=100),
                       mp.diff(equity, asset, 2, addprec=100), F, G))
    return result


def inverse_identity_panel():
    rows = []
    directions = (None, (".5", "-.5", ".25", ".5", "-.25", ".5", "-.5"))
    with mp.workdps(110):
        for direction in directions:
            eta = [mp.mpf(value) for value in CENTER]
            if direction is not None:
                eta = [v + mp.mpf(w) * mp.mpf(d) for v, w, d in zip(eta, HALF_WIDTHS, direction)]
            h = ClosedHX(physical_theta(eta))
            statistics = (h.b, h.s, h.a, h.R, -h.cost / h.r, h.gamma)
            jets = observed_jets(h.observe, h.b)
            rebuilt = reconstruct_from_statistics(statistics, jets)
            error = max(abs(a - b) for a, b in zip(rebuilt["coordinates"], eta))
            rows.append(dict(coordinates=[mp.nstr(value, 40) for value in eta],
                             reconstructed_coordinates=[mp.nstr(value, 40) for value in rebuilt["coordinates"]],
                             supplied_limit_statistics=[mp.nstr(value, 45) for value in statistics],
                             fixed_asset_jets=[[mp.nstr(value, 45) for value in jet] for jet in jets],
                             boundary=mp.nstr(h.b, 45), tail_K=mp.nstr(h.tail_coefficient(), 45),
                             determinant=mp.nstr(rebuilt["determinant"], 45),
                             coordinate_max_absolute_error=mp.nstr(error, 12)))
    return dict(scope="Algebraic inverse identity: exact-expression limit coefficients are supplied explicitly; this is not estimation from finite data.",
                dps=110, rows=rows, passed=all(mp.mpf(row["coordinate_max_absolute_error"]) < mp.mpf("1e-70") for row in rows))


def finite_tail_diagnostic():
    with mp.workdps(110):
        source = ClosedHX(physical_theta(CENTER))
        observer = source.observe
        left, right = mp.mpf("20"), mp.mpf("120")
        if observer(left)[1] != 1 or observer(right)[1] >= 1:
            raise ValueError("Predeclared boundary bracket failed")
        for _ in range(160):
            middle = (left + right) / 2
            if observer(middle)[1] == 1:
                left = middle
            else:
                right = middle
        boundary = (left + right) / 2

        def residual(x):
            asset = boundary * mp.exp(x)
            call = observer(asset)[0]
            return boundary * call / (1 - call) - asset

        y_infinity = residual(mp.mpf("30"))
        d3, d4 = residual(mp.mpf("3")) - y_infinity, residual(mp.mpf("4")) - y_infinity
        gamma = -mp.log(abs(d4 / d3))
        jets = observed_jets(observer, boundary)
        rows = []
        for text in ("40", "80", "160"):
            x = mp.mpf(text)

            def log_F(at):
                return mp.log(observer(boundary * mp.exp(at))[1])

            derivative = mp.diff(log_F, x, addprec=100)
            curvature = mp.diff(log_F, x, 2, addprec=100)
            s2 = -1 / (curvature - 1 / x ** 2)
            a = -derivative - x / s2 - 1 / x
            _, F, G = observer(boundary * mp.exp(x))
            R = -mp.log(G / F) / mp.mpf(MATURITY)
            recovered = reconstruct_from_statistics((boundary, mp.sqrt(s2), a, R, y_infinity, gamma), jets)
            error = max(abs(value - mp.mpf(truth)) for value, truth in zip(recovered["coordinates"], CENTER))
            rows.append(dict(log_distance=text, physical_asset=mp.nstr(boundary * mp.exp(x), 35), coordinates=[mp.nstr(value, 25) for value in recovered["coordinates"]],
                             max_absolute_coordinate_error=mp.nstr(error, 20),
                             estimated_a=mp.nstr(a, 25), estimated_R=mp.nstr(R, 25)))
        errors = [mp.mpf(row["max_absolute_coordinate_error"]) for row in rows]
        return dict(scope="High-precision, finite-tail approximation using only the observer; finite bias is retained. Not a bounded-noise inverse.",
                    dps=110, boundary_bracket=["20", "120"], boundary_bisections=160,
                    boundary=mp.nstr(boundary, 50), equity_tail_x=["3", "4", "30"],
                    equity_tail_physical_assets=[mp.nstr(boundary * mp.exp(mp.mpf(x)), 35) for x in ("3", "4", "30")],
                    estimated_gamma=mp.nstr(gamma, 35), estimated_Y_infinity=mp.nstr(y_infinity, 35),
                    rows=rows, observed_error_decreases=all(a > b for a, b in zip(errors, errors[1:])))


def actual_r11_panel(feature):
    hx = feature.HX
    points = [np.asarray(CENTER, dtype=float)]
    for index in range(7):
        for sign in (-1, 1):
            eta = points[0].copy()
            eta[index] += sign * float(HALF_WIDTHS[index])
            points.append(eta)
    chart = feature.FeatureChart(float(MATURITY), float(COUPON))
    errors = dict(boundary=0., equity=0., channels=0., asset_derivatives=0., chart=0.)
    with mp.workdps(90):
        for eta in points:
            theta = chart.to_theta(eta)
            manual = np.asarray([float(v) for v in physical_theta(eta)], dtype=float)
            errors["chart"] = max(errors["chart"], float(np.max(abs(theta - manual))))
            reference = ClosedHX([mp.mpf(float(value)) for value in theta])
            for asset in (80., 110., 150.):
                values, jac = hx.evaluate(theta, asset, coordinate="asset")
                b, equity, F, G, _ = values
                channels = np.array([equity / (equity + b), F, G])
                target = np.array([float(v) for v in reference.observe(asset)])
                e_target = float(reference.equity(mp.log(mp.mpf(asset) / reference.b)))
                derivatives = np.array([float(mp.diff(lambda v: reference.observe(v)[j], mp.mpf(asset))) for j in range(3)])
                observed = np.array([b * jac[1, -1] / (equity + b) ** 2, jac[2, -1], jac[3, -1]])
                errors["boundary"] = max(errors["boundary"], abs(b - float(reference.b)))
                errors["equity"] = max(errors["equity"], abs(equity - e_target))
                errors["channels"] = max(errors["channels"], float(np.max(abs(channels - target))))
                errors["asset_derivatives"] = max(errors["asset_derivatives"], float(np.max(abs(observed - derivatives))))
    return dict(parameter_points=len(points), fixed_physical_assets=[80., 110., 150.],
                max_absolute_errors=errors,
                passed=bool(max(errors.values()) < 2e-9))


def negative_controls(feature):
    hx = feature.HX
    base = np.asarray(physical_theta(CENTER), dtype=float)

    def channels(theta, asset):
        values, _ = hx.evaluate(theta, float(asset), coordinate="asset")
        b, E, F, G, _ = values
        return np.array([E / (E + b), F, G]), b

    with mp.workdps(100):
        reference = ClosedHX(physical_theta(CENTER))
        alternative = list(reference.theta)
        alternative[0] += mp.mpf(".001")
        alternative[1] += mp.mpf(".001")
        alternative[5] -= mp.mpf(".001")
        interim = ClosedHX(alternative)
        cost = interim.eta * (reference.b * interim.boundary_denominator
                             - interim.discount * interim.q * interim.IF
                             - interim.C / (interim.m * interim.R) * interim.IG)
        alternative[4] = 1 - (cost - (1 - interim.discount) * interim.q) / interim.C
        alternative = np.array([float(value) for value in alternative])
    feature.TIME._admit(alternative, "risk-only-negative-control")
    risk_error, call_change, boundary_error = 0., 0., 0.
    for asset in (80., 110., 150.):
        old, b_old = channels(base, asset)
        new, b_new = channels(alternative, asset)
        risk_error = max(risk_error, float(np.max(abs(old[1:] - new[1:]))))
        call_change = max(call_change, abs(float(old[0] - new[0])))
        boundary_error = max(boundary_error, abs(b_old - b_new))
    money = base.copy()
    money[[7, 8]] *= 1.02
    feature.TIME._admit(money, "asset-units-negative-control")
    rescaled_error, fixed_asset_change = 0., 0.
    for asset in (80., 110., 150.):
        old, _ = channels(base, asset)
        shifted, _ = channels(money, 1.02 * asset)
        fixed, _ = channels(money, asset)
        rescaled_error = max(rescaled_error, float(np.max(abs(old - shifted))))
        fixed_asset_change = max(fixed_asset_change, float(np.max(abs(old - fixed))))
    boundary = channels(base, 80.)[1]
    far, _ = channels(base, boundary * np.exp(40.))
    repeated_rejected = False
    with mp.workdps(90):
        h = ClosedHX(physical_theta(CENTER))
        first = observed_jets(h.observe, h.b)[0]
        try:
            reconstruct_from_statistics((h.b, h.s, h.a, h.R, -h.cost / h.r, h.gamma), [first, first])
        except ValueError:
            repeated_rejected = True
    checks = dict(risk_only_is_not_identifiable=risk_error < 2e-12 and boundary_error < 2e-10 and call_change > 1e-6,
                  changing_asset_units_hides_differences=rescaled_error < 2e-12 and fixed_asset_change > 1e-3,
                  binary64_far_tail_loses_information=bool(np.array_equal(far, [1., 0., 0.])),
                  repeated_jet_is_rejected=repeated_rejected)
    return dict(risk_only=dict(alternative_theta=alternative.tolist(), risk_max_error=risk_error,
                               boundary_max_error=boundary_error, call_max_change=call_change),
                monetary_units=dict(factor=1.02, rescaled_asset_max_error=rescaled_error,
                                    fixed_asset_max_change=fixed_asset_change,
                                    scope="Currency/coupon reference changes; this is excluded from the fixed-unit theorem."),
                binary64_tail=dict(log_distance=40., channels=far.tolist()),
                checks=checks)


def run(source_commit):
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("A fixed source commit is required for the execution record")
    started = time.perf_counter()
    before = source_hashes()
    if any(before[path] != expected for path, expected in PINS.items()):
        raise ValueError("A frozen dependency changed")
    spec = importlib.util.spec_from_file_location("feature_identifiability_frozen_gauge", REPO / "tools/hcsn/feature_gauge_20261230/gauge.py")
    feature = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(feature)
    inclusion = interval_panel()
    inverse = inverse_identity_panel()
    actual = actual_r11_panel(feature)
    controls = negative_controls(feature)
    diagnostic = finite_tail_diagnostic()
    checks = {**inclusion["checks"], **controls["checks"],
              "inverse_algebra_two_parameter_points": inverse["passed"],
              "actual_r11_values_and_asset_derivatives": actual["passed"],
              "finite_tail_diagnostic_errors_decrease": diagnostic["observed_error_decreases"],
              "all_bound_sources_unchanged": before == source_hashes()}
    return dict(schema="hepta.hcsn.feature-identifiability-r2.v1",
                execution_id=os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
                execution_provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
                source_commit=source_commit, reference_main=REFERENCE_HEAD,
                source_commit_resolution="Caller-provided fixed commit; the runner does not query GitHub.",
                source_sha256=before,
                environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, mpmath=mp.__version__),
                outward_inclusion=inclusion, algebraic_inverse=inverse, actual_r11=actual,
                negative_controls=controls, finite_tail_diagnostic=diagnostic,
                exploration_before_freeze=dict(
                    larger_half_width_factor="10",
                    larger_box_K_enclosure=["-109.05331464080005", "14.24224006621630"],
                    larger_box_boundary_enclosure=["45.55253087793470", "98.90184986438203"],
                    status="Inconclusive interval inclusion, not evidence that K has a zero; the declared theorem neighborhood was reduced before this qualification."),
                checks=checks, passed=all(checks.values()), elapsed_seconds=time.perf_counter() - started,
                limitations=["Complete exact observation family, not a finite-noise stable inverse.",
                             "The neighborhood inclusion concerns ideal real expressions and parameter algebra, not a bound on all IEEE execution error.",
                             "R11 Taylor/C2 and removable-quotient quadrature branches are excluded from the equity reconstruction region.",
                             "No numerical observation-rank result substitutes for the analytic theorem.",
                             "No BP, optimizer, neural task or performance comparison is run."])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, default=HERE / "RESULTS.json")
    args = parser.parse_args()
    result = run(args.source_commit)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(dict(execution_id=result["execution_id"], passed=result["passed"],
                          checks=result["checks"], elapsed_seconds=result["elapsed_seconds"]), indent=2))
    if not result["passed"]:
        raise SystemExit(1)
