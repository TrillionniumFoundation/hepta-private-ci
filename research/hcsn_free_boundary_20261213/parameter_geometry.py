"""Check currency/time gauges of the bounded contact kernel on CPU FP64.

Finite sampled singular values diagnose conditioning, not a proof of rank six.
The mathematical rank upper bounds follow from the two exact model gauges.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import torch

ROOT = Path(__file__).resolve().parents[2]
KERNEL = ROOT / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
sys.path.insert(0, str(KERNEL.parent))
from tensor_kernel import LOWER, UPPER, asset_values, contact_values

OPTIONS = dict(dtype=torch.float64, device="cpu")
BASE = (torch.tensor(LOWER, **OPTIONS)+torch.tensor(UPPER, **OPTIONS))/2
X = torch.linspace(-.1, .3, 41, **OPTIONS)
X[10] = 0.
SCALES = [-.002, -.001, .001, .002]


def values(parameters, x):
    return contact_values(torch.cat((parameters.expand(x.numel(), 8), x[:, None]), -1))


def invariants(parameters):
    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters
    return torch.stack((r*maturity, delta*maturity, liquidity*maturity,
                        sigma*torch.sqrt(maturity), tax, coupon*maturity/principal))


def amounts(output, parameters):
    r, _, _, coupon, principal, _, liquidity, maturity = parameters
    q = r+liquidity
    w = coupon/(maturity*q)
    infinity = (coupon-torch.expm1(-q*maturity)*(principal/maturity-w))/q
    return torch.stack((output[:, 0]*output[:, 2], infinity*(1-output[:, 3])), -1)


def transform(parameters, log_scale, kind):
    powers = {"currency": [0,0,0,1,1,0,0,0], "time": [-1,-1,0,-1,0,-.5,-1,1]}
    return parameters*torch.exp(parameters.new_tensor(powers[kind])*log_scale)


def error(actual, expected):
    return float(((actual-expected).abs()/(1+expected.abs())).max().detach())


def log_jacobian(parameters, x):
    coordinates = torch.cat((parameters.expand(x.numel(), 8), x[:, None]), -1).requires_grad_()
    output = contact_values(coordinates)
    jacobian = torch.stack([torch.autograd.grad(output[:, i].sum(), coordinates, retain_graph=i < 3)[0]
                            for i in range(4)], 1)
    return output.detach(), jacobian.detach()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt; prior evidence is not overwritten")
    torch.set_num_threads(1)
    baseline, jacobian = log_jacobian(BASE, X)
    baseline_amounts = amounts(baseline, BASE)
    records = []
    with torch.no_grad():
        for kind in ["currency", "time"]:
            for log_scale in SCALES:
                transformed = transform(BASE, log_scale, kind)
                current = values(transformed, X)
                factor = float(torch.exp(BASE.new_tensor(log_scale))) if kind == "currency" else 1.
                expected = baseline*BASE.new_tensor([factor, 1, 1, 1])
                records.append({"kind": kind, "log_scale": log_scale, "parameters": transformed.tolist(),
                    "invariant_error": error(invariants(transformed), invariants(BASE)),
                    "output_error": error(current, expected),
                    "normalized_channel_max_abs_error": float((current[:, 2:]-baseline[:, 2:]).abs().max()),
                    "equity_aggregate_debt_error": error(amounts(current, transformed), factor*baseline_amounts)})
    currency_log = BASE.new_tensor([0,0,0,1,1,0,0,0])
    time_log = BASE.new_tensor([-1,-1,0,-1,0,-.5,-1,1])
    currency, time = BASE*currency_log, BASE*time_log
    currency_expected = torch.zeros_like(baseline)
    currency_expected[:, 0] = baseline[:, 0]
    currency_ad = jacobian[:, :, :8]@currency
    time_ad = jacobian[:, :, :8]@time
    coordinate_scale = BASE.clone()
    coordinate_scale[2] = 1.  # Raw tax, log coordinates for the other seven.
    normalized_jacobian = jacobian[:, 2:, :8].reshape(-1, 8)*coordinate_scale
    singular = torch.linalg.svdvals(normalized_jacobian)
    null_residual = normalized_jacobian@torch.stack((currency_log, time_log), -1)

    fixed_x = BASE.new_tensor([-.025, 0., .075, .2])
    fixed_baseline, fixed_log_jacobian = log_jacobian(BASE, fixed_x)
    assets = (fixed_baseline[:, 0]*torch.exp(fixed_x)).detach()
    physical = BASE.repeat(fixed_x.numel(), 1).requires_grad_()
    fixed_values = asset_values(physical, assets)
    fixed_jacobian = torch.stack([torch.autograd.grad(fixed_values[:, i].sum(), physical, retain_graph=i < 3)[0]
                                 for i in range(4)], 1).detach()
    fixed_currency = fixed_jacobian@currency
    fixed_expected = torch.zeros_like(fixed_baseline)
    fixed_expected[:, 0] = fixed_baseline[:, 0]
    fixed_expected[:, 2:] = -fixed_log_jacobian[:, 2:, 8]
    fixed_finite, common_scale = [], []
    with torch.no_grad():
        for log_scale in SCALES:
            factor = torch.exp(BASE.new_tensor(log_scale))
            transformed = transform(BASE, log_scale, "currency")
            shifted = values(BASE, fixed_x-log_scale)
            shifted[:, 0] *= factor
            fixed_finite.append(error(asset_values(transformed, assets), shifted))
            common_scale.append(error(asset_values(transformed, factor*assets),
                                      fixed_baseline*BASE.new_tensor([float(factor),1,1,1])))

    metrics = {"currency_fixed_x_ad_error": error(currency_ad, currency_expected),
        "time_fixed_x_ad_max_abs": float(time_ad.abs().max()),
        "normalized_gauge_null_max_abs": float(null_residual.abs().max()),
        "fixed_asset_currency_chain_error": error(fixed_currency, fixed_expected),
        "fixed_asset_time_ad_max_abs": float((fixed_jacobian@time).abs().max()),
        "fixed_asset_currency_channel_norm": float(torch.linalg.vector_norm(fixed_currency[:, 2:])),
        "fixed_asset_currency_finite_errors": fixed_finite, "common_scaled_asset_errors": common_scale}
    checks = {
        "finite_model_scaling": all(r["output_error"] < 2e-11 and r["equity_aggregate_debt_error"] < 2e-11 for r in records),
        "six_invariants_preserved": all(r["invariant_error"] < 2e-14 for r in records),
        "currency_fixed_x_derivative": metrics["currency_fixed_x_ad_error"] < 2e-10,
        "time_fixed_x_derivative": metrics["time_fixed_x_ad_max_abs"] < 2e-10,
        "two_normalized_ad_null_directions": metrics["normalized_gauge_null_max_abs"] < 2e-11,
        "fixed_asset_currency_chain": metrics["fixed_asset_currency_chain_error"] < 2e-10,
        "fixed_asset_time_null": metrics["fixed_asset_time_ad_max_abs"] < 2e-10,
        "fixed_asset_currency_is_not_null": metrics["fixed_asset_currency_channel_norm"] > .1,
        "fixed_asset_finite_currency_shift": max(fixed_finite) < 2e-11,
        "common_scale_invisible_to_normalized_channels": max(common_scale) < 2e-11,
    }
    report = {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "scope": "static contact parameter gauges in the existing box; no full-rank, dynamical-clock, novelty or speed claim",
        "device": "cpu", "dtype": "float64", "cuda_tested": False, "torch": torch.__version__,
        "base": BASE.tolist(), "x_grid": X.tolist(), "log_scales": SCALES,
        "invariant_order": ["r*m", "delta*m", "liquidity*m", "sigma*sqrt(m)", "tax", "C*m/P"],
        "base_invariants": invariants(BASE).tolist(), "finite_scalings": records,
        "currency_raw_tangent": currency.tolist(), "time_raw_tangent": time.tolist(), "metrics": metrics,
        "jacobian_shape": list(normalized_jacobian.shape),
        "jacobian_coordinates": "log r, log delta, raw tax, log C, log P, log sigma, log liquidity, log m",
        "singular_values": singular.tolist(),
        "ranks_at_relative_thresholds": {str(t): int((singular > singular[0]*t).sum()) for t in [1e-6,1e-8,1e-10]},
        "first_over_sixth_singular_value": float(singular[0]/singular[5]) if singular[5] > 0 else None,
        "rank_interpretation": "two exact independent gauges prove rank <= 6; sampled singular values do not prove full six-parameter identifiability",
        "fixed_asset_margins": fixed_x.tolist(), "fixed_asset_currency_channel_derivatives": fixed_currency[:, 2:].tolist(),
        "fixed_asset_expected_minus_state_derivatives": (-fixed_log_jacobian[:, 2:, 8]).tolist(),
        "sources": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__).resolve(), KERNEL]}}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks, "metrics": metrics,
        "singular_values": report["singular_values"], "sampled_threshold_counts": report["ranks_at_relative_thresholds"]}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
