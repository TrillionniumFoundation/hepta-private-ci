"""Actual native-to-autograd checks; fitting below is an integration fixture.

It is not a network benchmark or evidence of superiority to another architecture.
Use --binary to select the compiled native process and --output for a new receipt.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time

import torch

from torch_bridge import asset_values, log_distance_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt path")
    start = time.perf_counter()
    torch.set_num_threads(1)
    torch.manual_seed(20261213)
    physical = torch.tensor([.08, .02, .6, .27, 6.39, 61.68, .3, .02, 1.3], dtype=torch.float64)
    scale = torch.tensor([60., .01, 1., 1., 60.], dtype=torch.float64)
    checks = {}
    for x in [.0002, .0015, .003, .02]:
        coordinates = torch.cat((physical, torch.tensor([x], dtype=torch.float64))).requires_grad_()
        checks[f"log_distance_gradcheck_{x}"] = bool(torch.autograd.gradcheck(
            lambda c: log_distance_values(c, args.binary) / scale,
            (coordinates,), eps=1e-7, atol=2e-6, rtol=2e-4,
        ))

    boundary = log_distance_values(torch.cat((physical, torch.tensor([.02], dtype=torch.float64))), args.binary)[0]
    assets = (boundary * torch.exp(torch.tensor([.0002, .02], dtype=torch.float64))).requires_grad_()
    theta = physical.detach().requires_grad_()
    checks["fixed_asset_total_gradient"] = bool(torch.autograd.gradcheck(
        lambda p, v: asset_values(p, v, args.binary) / scale,
        (theta, assets), eps=1e-7, atol=5e-6, rtol=3e-4,
    ))

    # Cross the native 128-row process limit and verify batch gradient handling.
    batch = torch.cat((physical.expand(131, 9), torch.full((131, 1), .0007, dtype=torch.float64)), -1)
    batch.requires_grad_()
    result = log_distance_values(batch, args.binary)
    result.sum().backward()
    checks["chunked_batch"] = bool(result.shape == (131, 5) and torch.isfinite(batch.grad).all()
                                    and torch.equal(result[0], result[-1])
                                    and torch.equal(batch.grad[0], batch.grad[-1]))
    at_zero = torch.cat((physical, torch.zeros(1, dtype=torch.float64))).requires_grad_()
    zero = log_distance_values(at_zero, args.binary)
    equity_gradient = torch.autograd.grad(zero[1], at_zero, retain_graph=True)[0]
    risk_gradient = torch.autograd.grad(zero[2], at_zero)[0]
    checks["one_sided_boundary_contract"] = bool(zero[1] == 0 and not equity_gradient.any() and risk_gradient[-1] < 0)

    try:
        asset_values(physical.float(), assets.detach(), args.binary)
    except ValueError as error:
        checks["float32_parameters_rejected"] = "parameters require CPU float64" in str(error)
    else:
        checks["float32_parameters_rejected"] = False

    # A first-order native Jacobian must never silently become a partial Hessian
    # through the differentiable log(V/B) wrapper when only V requires grad.
    asset_probe = assets.detach().requires_grad_()
    asset_risk = asset_values(physical, asset_probe, args.binary)[..., 2].sum()
    try:
        torch.autograd.grad(asset_risk, asset_probe, create_graph=True)
    except RuntimeError as error:
        checks["asset_higher_order_graph_rejected"] = "first-order derivatives only" in str(error)
    else:
        checks["asset_higher_order_graph_rejected"] = False
    coordinate_probe = torch.cat((physical, torch.tensor([.02], dtype=torch.float64))).requires_grad_()
    direct_risk = log_distance_values(coordinate_probe, args.binary)[2]
    try:
        torch.autograd.grad(direct_risk, coordinate_probe, create_graph=True)
    except RuntimeError as error:
        checks["direct_higher_order_graph_rejected"] = "first-order derivatives only" in str(error)
    else:
        checks["direct_higher_order_graph_rejected"] = False

    # Two trainable upstream coefficients receive true native gradients in a
    # region that the previous executable rejected. The target uses the same
    # operator, so loss reduction checks integration rather than generalization.
    features = torch.linspace(-2, 2, 32, dtype=torch.float64)
    validation = torch.linspace(-1.95, 1.95, 31, dtype=torch.float64)
    teacher = torch.tensor([.55, -.2], dtype=torch.float64)

    def predict(weights, inputs):
        x = .001 * (.05 + .9 * torch.sigmoid(weights[0] * inputs + weights[1]))
        values = log_distance_values(torch.cat((physical.expand(len(inputs), 9), x[:, None]), -1), args.binary)
        return torch.stack((values[:, 1] / .0001, (1 - values[:, 2]) * 1000), -1)

    with torch.no_grad():
        target = predict(teacher, features)
        validation_target = predict(teacher, validation)
    weights = torch.tensor([-.35, .4], dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.Adam([weights], lr=.08)
    losses = []
    for step in range(160):
        optimizer.zero_grad()
        loss = (predict(weights, features) - target).square().mean()
        loss.backward()
        if not bool(torch.isfinite(weights.grad).all()):
            raise AssertionError("nonfinite upstream gradient")
        losses.append(float(loss.detach()))
        optimizer.step()
    with torch.no_grad():
        final_loss = float((predict(weights, features) - target).square().mean())
        validation_loss = float((predict(weights, validation) - validation_target).square().mean())
    checks["upstream_training"] = final_loss < losses[0] * 1e-4 and validation_loss < 1e-6
    report = {
        "status": "pass" if all(checks.values()) else "fail",
        "checks": checks,
        "torch": torch.__version__,
        "device": "cpu", "dtype": "float64", "threads": 1,
        "fit_scope": "realizable two-coefficient native-autograd integration fixture; not architecture or speed evidence",
        "fit_steps": 160, "initial_loss": losses[0], "final_loss": final_loss,
        "validation_fixture_loss": validation_loss,
        "teacher_coefficients": teacher.tolist(), "learned_coefficients": weights.detach().tolist(),
        "loss_trace": losses,
        "boundary_convention": "continuation right derivatives at x=0; negative x rejected",
        "higher_order_gradients": False,
        "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
        "sources": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                    for name in ("torch_bridge.py", "verify_torch_bridge.py")},
        "wall_seconds": time.perf_counter() - start,
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "loss_trace"}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
