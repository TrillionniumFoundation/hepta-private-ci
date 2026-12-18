"""Generate one frozen degree6 liquidity table; no scientific acceptance here."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from numpy.polynomial.chebyshev import chebvander

from numpy_contact_reference import CENTER, cdf, closed_model, physical

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE/"liquidity_field_protocol_v1.json"


def state_coefficients(parameters, degree):
    """ODE coefficient recurrence, only during offline table preparation."""
    model = closed_model(parameters)
    boundary, _, recovery, infinity, a, _, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model
    r, rate = parameters[..., 0], parameters[..., 0]+parameters[..., 6]
    zero = np.zeros_like(a)
    exponent = np.stack((zero, -2*a, -a+h, -a-h), -1)
    c = np.stack((-a*scale, a*scale, -h*scale, h*scale), -1)
    beta = -1/scale[..., None]
    g = cdf(c)
    density = beta*np.exp(-.5*c*c)/np.sqrt(2*np.pi)
    previous_density = np.zeros_like(density)
    linear = exponent-c*beta
    weights = np.stack((-d, -d, recovery/maturity-w, recovery/maturity-w), -1)
    bonds = [(weights*g).sum(-1)+w+d]
    for order in range(1, degree-1):
        g = (exponent*g+density)/order
        density, previous_density = (linear*density-beta*beta*previous_density)/order, density
        bonds.append((weights*g).sum(-1))
    equity, debt = [zero, zero], [recovery, recovery]
    exp_coefficient = np.ones_like(a)
    for order in range(degree-1):
        if order:
            exp_coefficient = exp_coefficient/order
        source_a = delta*boundary*exp_coefficient+bonds[order]
        source_m = -bonds[order]
        if order == 0:
            source_a -= (1-tax)*coupon+p
            source_m += coupon+p
        denominator = .5*s2*(order+2)*(order+1)
        equity.append((r*equity[order]-s2*a*(order+1)*equity[order+1]-source_a)/denominator)
        debt.append((rate*debt[order]-s2*a*(order+1)*debt[order+1]-source_m)/denominator)
    return model, np.stack(equity, -1)/boundary[..., None], np.stack(debt, -1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    p = json.loads(PROTOCOL.read_text())
    assert np.array_equal(CENTER, np.asarray(p["fixed_center_binary64"]))
    assert p["liquidity_degree"] == 6 and p["state_degree"] == 32 and p["liquidity_nodes"] == 7
    lower, upper = p["liquidity_bounds"]
    mid = (lower+upper)/2
    half = max(mid-lower, upper-mid)
    ideal = np.cos((2*np.arange(7)+1)*np.pi/14)
    liquidity = mid+half*ideal
    actual = (liquidity-mid)/half
    model, equity, debt = state_coefficients(physical(liquidity), p["state_degree"])
    boundary, recovery, infinity = model[0], model[2], model[3]
    base_boundary = float(closed_model(CENTER)[0])
    scale = p["state_scale"]**np.arange(31)
    targets = np.column_stack((np.log(boundary/base_boundary), recovery/infinity,
        equity[..., 2:]*scale, -debt[..., 2:]/infinity[..., None]*scale))
    vandermonde = chebvander(actual, 6)
    coefficients = np.linalg.solve(vandermonde, targets)
    fit_error = float(np.max(abs(vandermonde@coefficients-targets)/(1+abs(targets))))
    paths = [Path(__file__), PROTOCOL, HERE/"liquidity_field.py", HERE/"numpy_contact_reference.py"]
    table = {"schema": "hcsn-liquidity-field-table-v1", "status": "prepared_not_qualified",
        "sources": {v.name: hashlib.sha256(v.read_bytes()).hexdigest() for v in paths},
        "fixed_center_binary64": CENTER.tolist(), "variable_physical_coordinate": 6,
        "liquidity_bounds": [lower, upper], "margin_bounds": p["margin_bounds"],
        "liquidity_bounds_hex": [lower.hex(), upper.hex()],
        "liquidity_mid": mid, "liquidity_half": half,
        "liquidity_mid_hex": mid.hex(), "liquidity_half_hex": half.hex(),
        "liquidity_degree": 6, "state_degree": 32, "state_scale": p["state_scale"],
        "state_scale_hex": p["state_scale"].hex(),
        "coefficient_shape": [7, 64], "columns": p["table_columns"],
        "coefficient_meaning": p["coefficient_meaning"],
        "basis_order": "T_0(t) through T_6(t), coefficients ascending",
        "node_liquidity": liquidity.tolist(), "node_normalized_actual": actual.tolist(),
        "node_targets": targets.tolist(), "base_boundary_binary64": base_boundary,
        "chebyshev_coefficients": coefficients.tolist(), "node_fit_max_scaled_error": fit_error,
        "numpy": np.__version__, "prepare_seconds": time.perf_counter()-started,
        "uniform_error_certificate": False, "eight_parameter_gradient_api": False}
    raw = (json.dumps(table, indent=2, allow_nan=False)+"\n").encode()
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"status": table["status"], "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "node_fit_max_scaled_error": fit_error, "prepare_seconds": table["prepare_seconds"]}))


if __name__ == "__main__":
    main()
