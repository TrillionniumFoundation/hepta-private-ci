"""Finite liquidation-side extension checked with exact rational exp brackets."""
from fractions import Fraction as Q
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

import adaptive_cycle_reference as cycle
from numpy_contact_reference import CENTER, LOWER, UPPER, closed_model


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "negative_extension_protocol_v1.json"
P = json.loads(PROTOCOL.read_text())


def values(coordinates):
    model = closed_model(coordinates[..., :8])
    call, risk = cycle.quadrature_channels(model, coordinates[..., 8])
    return np.stack((model[0], model[1], call, risk), -1)


def jacobian(coordinates):
    columns = []
    for direction in range(9):
        probe = coordinates.astype(complex)
        probe[:, direction] += 1j*1e-28
        columns.append(values(probe).imag/1e-28)
    return np.stack(columns, -1)


def exp_bracket(x):
    x = Q(float(x))
    assert -Q(1, 4) <= x <= 0
    total = sum((x**n/Q(math.factorial(n)) for n in range(33)), Q(0))
    return total-abs(x)**33/Q(math.factorial(33)), total


def main():
    # A separate research admission; no edit to the frozen production module.
    cycle.P = {**cycle.P, "margin_guard": [-.2, .3]}
    corners = np.array(list(itertools.product(*zip(LOWER, UPPER))))
    rng = np.random.default_rng(P["seed"])
    parameters = np.concatenate((corners, CENTER[None], rng.uniform(LOWER, UPPER, size=(31, 8))))
    margins = np.array(P["margins"])
    coordinates = np.column_stack((np.repeat(parameters, len(margins), axis=0), np.tile(margins, len(parameters))))
    result, derivatives = values(coordinates), jacobian(coordinates)
    model = closed_model(coordinates[:, :8])
    exp_intervals = {float(x): exp_bracket(x) for x in margins}
    max_value_error = Q(0)
    max_slope_error = Q(0)
    for index, x in enumerate(coordinates[:, 8]):
        rho = Q(float(model[2][index]))/Q(float(model[3][index]))
        assert 0 < rho < 1
        lo, hi = exp_intervals[float(x)]
        risk_interval, slope_interval = (1-rho*hi, 1-rho*lo), (-rho*hi, -rho*lo)
        max_value_error = max(max_value_error, *(abs(Q(float(result[index, 3]))-v) for v in risk_interval))
        max_slope_error = max(max_slope_error, *(abs(Q(float(derivatives[index, 3, 8]))-v) for v in slope_interval))
    anchor = coordinates.copy()
    anchor[:, 8] = -.1
    anchor_values, anchor_jac = values(anchor), jacobian(anchor)
    scale = np.exp(coordinates[:, 8]+.1)
    expected_values = anchor_values.copy()
    expected_values[:, 3] = 1+(anchor_values[:, 3]-1)*scale
    expected_jac = anchor_jac.copy()
    expected_jac[:, 3] *= scale[:, None]
    value_error = float(np.max(abs(result-expected_values)))
    jac_error = float(np.max(abs(derivatives-expected_jac)/(1+abs(expected_jac))))
    budgets = P["budgets"]
    checks = {"all_finite": bool(np.all(np.isfinite(result)) and np.all(np.isfinite(derivatives))),
        "call_and_all_call_gradients_exact_zero": bool(np.all(result[:, 2] == 0) and np.all(derivatives[:, 2] == 0)),
        "fixed_intermediate_risk_value_error": max_value_error < Q(budgets["risk_value_atol"]),
        "fixed_intermediate_state_derivative_error": max_slope_error < Q(budgets["risk_state_derivative_atol"]),
        "negative_semigroup_values": value_error < budgets["semigroup_value_atol"],
        "negative_semigroup_all_coordinate_gradients": jac_error < budgets["semigroup_jacobian_scaled"]}
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), PROTOCOL,
        HERE/"adaptive_cycle_reference.py", HERE/"numpy_contact_reference.py"]}
    receipt = {"schema": "hcsn-negative-domain-finite-qualification-v1", "status": "pass" if all(checks.values()) else "fail",
        "protocol": P, "sources": sources, "checks": checks, "points": len(coordinates), "jacobian_entries": derivatives.size,
        "physical_points": len(parameters), "risk_value_error_upper_exact": str(max_value_error),
        "risk_value_error_display": float(max_value_error), "risk_state_derivative_error_upper_exact": str(max_slope_error),
        "risk_state_derivative_error_display": float(max_slope_error), "semigroup_value_max_error": value_error,
        "semigroup_jacobian_max_scaled_error": jac_error, "numpy": np.__version__,
        "old_public_api_modified": False, "uniform_float_error_proved": False}
    (HERE/"negative_extension_v1.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({"status": receipt["status"], "checks": checks, "points": len(coordinates)}))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
