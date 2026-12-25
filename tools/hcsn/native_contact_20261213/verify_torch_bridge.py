"""Validate C1 native contact BP; synthetic fitting only checks integration."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import torch

from torch_bridge import asset_values, contact_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt path")
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.manual_seed(20261214)
    physical = torch.tensor([.08, .02, .27, 6.39, 61.68, .23, .035, 1.], dtype=torch.float64)
    scale = torch.tensor([60., 1., 1., 1.], dtype=torch.float64)
    checks = {}
    for x in [-.05, -.0001, 0., .0001, .15]:
        row = torch.cat((physical, torch.tensor([x], dtype=torch.float64))).requires_grad_()
        checks[f"log_margin_gradcheck_{x}"] = bool(torch.autograd.gradcheck(
            lambda c: contact_values(c, args.binary) / scale, (row,),
            eps=1e-7, atol=2e-6, rtol=2e-4,
        ))
    boundary = contact_values(torch.cat((physical, torch.zeros(1, dtype=torch.float64))), args.binary)[0]
    assets = (boundary * torch.exp(torch.tensor([-.01, .01, .15], dtype=torch.float64))).requires_grad_()
    theta = physical.detach().requires_grad_()
    checks["fixed_asset_both_regions"] = bool(torch.autograd.gradcheck(
        lambda p, v: asset_values(p, v, args.binary) / scale, (theta, assets),
        eps=1e-7, atol=3e-6, rtol=3e-4,
    ))
    row = torch.cat((physical, torch.zeros(1, dtype=torch.float64))).requires_grad_()
    value = contact_values(row, args.binary)
    da = torch.autograd.grad(value[2], row, retain_graph=True)[0]
    dr = torch.autograd.grad(value[3], row)[0]
    checks["boundary_has_nonzero_risk_gradient"] = bool(value[2] == 0 and not da.any() and dr[-1] < -.5)
    probe = assets.detach().requires_grad_()
    try:
        torch.autograd.grad(asset_values(physical, probe, args.binary)[..., 3].sum(),
                            probe, create_graph=True)
    except RuntimeError as error:
        checks["higher_order_rejected"] = "first-order derivatives only" in str(error)
    else:
        checks["higher_order_rejected"] = False
    try:
        asset_values(physical.float(), assets.detach(), args.binary)
    except ValueError:
        checks["float32_parameters_rejected"] = True
    else:
        checks["float32_parameters_rejected"] = False

    # All examples begin exactly at the boundary. A has zero slope; aggregate
    # risk must supply a true finite gradient into upstream coefficients.
    features = torch.cat((torch.randn(64, 3, dtype=torch.float64) * .75,
                          torch.ones(64, 1, dtype=torch.float64)), -1)
    teacher = torch.tensor([.45, -.3, .2, .1], dtype=torch.float64)
    weights = torch.zeros(4, dtype=torch.float64, requires_grad=True)

    def prediction(w):
        margin = .09 * torch.tanh(features @ w)
        outputs = contact_values(torch.cat((physical.expand(len(features), 8), margin[:, None]), -1), args.binary)
        return outputs[:, 2:] / torch.tensor([.03, .2], dtype=torch.float64), margin

    with torch.no_grad():
        target, _ = prediction(teacher)
    optimizer = torch.optim.Adam([weights], lr=.04)
    losses, initial_gradient = [], None
    for step in range(160):
        optimizer.zero_grad()
        loss = (prediction(weights)[0] - target).square().mean()
        loss.backward()
        if initial_gradient is None:
            initial_gradient = weights.grad.detach().tolist()
        if not bool(torch.isfinite(weights.grad).all()):
            raise AssertionError("nonfinite upstream gradient")
        losses.append(float(loss.detach()))
        optimizer.step()
    with torch.no_grad():
        predicted, margins = prediction(weights)
        final_loss = float((predicted - target).square().mean())
    checks["training_from_boundary"] = bool(final_loss < losses[0] * 1e-4 and final_loss < 1e-7
                                            and (margins < 0).any() and (margins > 0).any())
    report = {
        "status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "torch": torch.__version__, "device": "cpu", "dtype": "float64", "threads": 1,
        "fit_scope": "4-parameter realizable teacher fixture from x=0; no task, network speed or BP replacement claim",
        "fit_steps": 160, "initial_loss": losses[0], "final_loss": final_loss,
        "initial_parameter_gradient": initial_gradient, "teacher": teacher.tolist(),
        "learned": weights.detach().tolist(), "final_negative_states": int((margins < 0).sum()),
        "final_positive_states": int((margins > 0).sum()), "loss_trace": losses,
        "boundary_convention": "C1 across x=0; generally not C2; admitted local physical profile only",
        "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
        "sources": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                    for name in ("torch_bridge.py", "verify_torch_bridge.py")},
        "wall_seconds": time.perf_counter() - started,
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "loss_trace"}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
