"""Frozen finite qualification of a removable boundary-response quotient."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np

from boundary_observability_reference import mp_boundary
from boundary_response import prepare_response, response, response_jacobian
from liquidity_field import condition_numpy

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE/"boundary_response_protocol_v1.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("do not replace prior qualification")
    p = json.loads(PROTOCOL.read_text())
    start = time.perf_counter()
    prepared = prepare_response(HERE/"liquidity_field_table_v1.json", p["table_sha256"])
    static = prepared["static"]
    mp.mp.dps = p["reference"]["precision_digits"]
    midpoint, half = mp.mpf(static["mid"]), mp.mpf(static["half"])
    base_boundary = mp_boundary(midpoint)
    beta = lambda ell: mp.log(mp_boundary(ell)/base_boundary)
    financial_slope = mp.diff(beta, midpoint)
    coefficients = list(map(mp.mpf, static["matrix"][:, 0]))

    def table_polynomial(t):
        terms = [mp.mpf(1), t]
        for _ in range(2, 7):
            terms.append(2*t*terms[-1]-terms[-2])
        return sum(c*v for c, v in zip(coefficients, terms))

    constant, slope = table_polynomial(mp.mpf(0)), mp.diff(table_polynomial, mp.mpf(0))/half
    baseline = condition_numpy(static, np.asarray(static["mid"]))["b"]
    rows = []
    for amplitude in p["amplitudes"]:
        for state in p["adaptation_states"]:
            e, z = mp.mpf(amplitude), mp.mpf(state)
            tau = mp.tanh(z)
            table_reference = ((table_polynomial(e*tau/half)-constant)/e if e else slope*tau)
            financial_reference = beta(midpoint+e*tau)/e if e else financial_slope*tau
            value = float(response(prepared, np.asarray(amplitude), np.asarray(state)))
            jac = response_jacobian(prepared, np.asarray(amplitude), np.asarray(state))
            cs = np.array([response(prepared, np.asarray(amplitude+1e-28j), np.asarray(state)).imag/1e-28,
                           response(prepared, np.asarray(amplitude), np.asarray(state+1e-28j)).imag/1e-28])
            naive = None
            if amplitude:
                ell = static["mid"]+amplitude*np.tanh(state)
                naive = float((condition_numpy(static, np.asarray(ell))["b"]-baseline)/amplitude)
            rows.append({"amplitude": amplitude, "adaptation_state": state, "stable_response": value,
                         "fixed_table_reference": str(table_reference), "financial_reference": str(financial_reference),
                         "fixed_table_error": float(abs(mp.mpf(value)-table_reference)),
                         "financial_error": float(abs(mp.mpf(value)-financial_reference)),
                         "analytic_jacobian": jac.tolist(), "complex_step_jacobian": cs.tolist(),
                         "scaled_jacobian_error": float(np.max(abs(jac-cs)/(1+abs(cs)))),
                         "naive_difference_quotient": naive,
                         "naive_financial_error": None if naive is None else float(abs(mp.mpf(naive)-financial_reference))})
    limits = p["budgets"]
    zero_slope_error = abs(float(response_jacobian(prepared, np.asarray(0.), np.asarray(0.))[1])-float(slope))
    checks = {"all_75_conditions": len(rows) == 75,
              "fixed_table_value": max(r["fixed_table_error"] for r in rows) < limits["fixed_table_value_absolute"],
              "financial_value_finite_grid": max(r["financial_error"] for r in rows) < limits["financial_value_absolute"],
              "analytic_jacobian": max(r["scaled_jacobian_error"] for r in rows) < limits["analytic_vs_complex_step_scaled_jacobian"],
              "zero_amplitude_slope": zero_slope_error < limits["zero_amplitude_slope_absolute"],
              "finite_at_zero_amplitude": all(np.isfinite(r["stable_response"]) and np.all(np.isfinite(r["analytic_jacobian"])) for r in rows if r["amplitude"] == 0.)}
    paths = [Path(__file__), PROTOCOL, HERE/"boundary_response.py", HERE/"liquidity_field.py",
             HERE/"liquidity_field_table_v1.json", HERE/"boundary_observability_reference.py", HERE/"numpy_contact_reference.py"]
    bounds = {k: {"exact": str(v), "display": float(v)} for k, v in prepared["conversion_bounds"].items()}
    output = {"schema": "hcsn-boundary-response-result-v1", "status": "pass" if all(checks.values()) else "fail",
              "protocol": p, "checks": {k: bool(v) for k, v in checks.items()},
              "sources": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__},
              "exact_quotient": list(map(str, prepared["exact_quotient"])),
              "runtime_quotient": prepared["quotient"].tolist(), "coefficient_conversion_bounds": bounds,
              "conversion_bound_scope": "Only rounding exact table-to-power coefficients; excludes tanh, input, Horner and device rounding, as well as the table's approximation to finance.",
              "zero_amplitude_slope_error": float(zero_slope_error), "rows": rows, "seconds": time.perf_counter()-start,
              "excluded_claims": ["physical boundary informative at zero amplitude", "pre-encoding noise removal", "observer robustness", "network task quality", "Torch or GPU qualification", "uniform true-finance approximation"]}
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": output["status"], "checks": output["checks"], "seconds": output["seconds"],
                      "max_table_error": max(r["fixed_table_error"] for r in rows), "max_financial_error": max(r["financial_error"] for r in rows)}))
    if output["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
