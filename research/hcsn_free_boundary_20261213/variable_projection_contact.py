"""CPU FP64 variable projection on bounded, trainable contact features.

This verifies derivatives and a small synthetic optimization. It is neither a
real-task evaluation nor a speed benchmark. Labels do not use an HX teacher.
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
from tensor_kernel import LOWER, UPPER, contact_values

RIDGE = .2
OPTIONS = dict(dtype=torch.float64, device="cpu")
TRAIN = torch.linspace(-1., 1., 23, **OPTIONS)
OUTER = torch.linspace(-.93, .97, 17, **OPTIONS)


def targets(u):
    return torch.stack((torch.sin(2.7*u)+.25*u.square(),
                        torch.cos(1.9*u)-.15*u), -1)


def features(theta, u):
    low, high = theta.new_tensor(LOWER), theta.new_tensor(UPPER)
    physical = (low+high)/2 + .8*(high-low)/2*torch.tanh(theta[:8])
    a, b, c = torch.tanh(theta[8:])
    margin = .1+.19*torch.tanh(1.1*u+.35*a+.45*b*u+.3*c*(u.square()-.4))
    coordinates = torch.cat((physical.expand(u.numel(), 8), margin[:, None]), -1)
    values = contact_values(coordinates)
    h = torch.stack((torch.ones_like(u), values[:, 2]/.04, values[:, 3]/.2), -1)
    return h, margin, physical


def solve_readout(h, y, qr=False):
    identity = torch.eye(h.shape[1], **OPTIONS)
    if qr:  # Separate value-only reference for finite differences.
        augmented = torch.cat((h, RIDGE**.5*identity))
        rhs = torch.cat((y, torch.zeros(h.shape[1], y.shape[1], **OPTIONS)))
        q, r = torch.linalg.qr(augmented, mode="reduced")
        return torch.linalg.solve_triangular(r, q.T@rhs, upper=True)
    return torch.linalg.solve(h.T@h+RIDGE*identity, h.T@y)


def objective(theta, outer=False, detach_readout=False, qr=False):
    h, _, _ = features(theta, TRAIN)
    w = solve_readout(h, targets(TRAIN), qr=qr)
    if detach_readout:
        w = w.detach()
    if outer:
        hv, _, _ = features(theta, OUTER)
        return (hv@w-targets(OUTER)).square().sum()
    return (h@w-targets(TRAIN)).square().sum()+RIDGE*w.square().sum()


def gradient(theta, **kwargs):
    point = theta.detach().clone().requires_grad_()
    loss = objective(point, **kwargs)
    return loss.detach(), torch.autograd.grad(loss, point)[0].detach()


def finite_difference(theta, step, outer=False):
    differences = []
    with torch.no_grad():
        for i in range(theta.numel()):
            direction = torch.zeros_like(theta)
            direction[i] = step
            differences.append((objective(theta+direction, outer=outer, qr=True)
                                -objective(theta-direction, outer=outer, qr=True))/(2*step))
    return torch.stack(differences)


def scaled_error(actual, expected):
    return float(((actual-expected).abs()/(1+expected.abs())).max())


def checkpoint(theta):
    loss, full = gradient(theta)
    _, envelope = gradient(theta, detach_readout=True)
    point = theta.detach().clone().requires_grad_()
    h, margin, physical = features(point, TRAIN)
    w = solve_readout(h, targets(TRAIN))
    residual = h@w-targets(TRAIN)
    cotangent = (2*residual@w.T).detach()
    explicit = torch.autograd.grad(h, point, grad_outputs=cotangent)[0].detach()
    normal = h.T@residual+RIDGE*w
    full_outer_loss, full_outer = gradient(theta, outer=True)
    _, stopped_outer = gradient(theta, outer=True, detach_readout=True)
    fd = {str(step): finite_difference(theta, step) for step in [1e-5, 5e-6]}
    fd_outer = {str(step): finite_difference(theta, step, outer=True) for step in [1e-5, 5e-6]}
    record = {"theta": theta.tolist(), "training_objective": float(loss),
        "normal_residual_max": float(normal.abs().max().detach()),
        "readout_normal_qr_max_error": float((w.detach()-solve_readout(h.detach(), targets(TRAIN), qr=True)).abs().max()),
        "normal_matrix_condition": float(torch.linalg.cond((h.T@h+RIDGE*torch.eye(3, **OPTIONS)).detach())),
        "full_gradient": full.tolist(), "envelope_gradient": envelope.tolist(),
        "explicit_cotangent_gradient": explicit.tolist(),
        "envelope_error": scaled_error(envelope, full), "cotangent_error": scaled_error(explicit, full),
        "finite_difference_gradients": {k:v.tolist() for k,v in fd.items()},
        "finite_difference_errors": {k:scaled_error(v, full) for k,v in fd.items()},
        "outer_objective": float(full_outer_loss), "outer_full_gradient": full_outer.tolist(),
        "outer_stopped_gradient": stopped_outer.tolist(),
        "outer_fd_gradients": {k:v.tolist() for k,v in fd_outer.items()},
        "outer_fd_errors": {k:scaled_error(v, full_outer) for k,v in fd_outer.items()},
        "outer_missing_term_norm": float(torch.linalg.vector_norm(full_outer-stopped_outer)),
        "outer_missing_term_relative_norm": float(torch.linalg.vector_norm(full_outer-stopped_outer)
                                                  /torch.linalg.vector_norm(full_outer)),
        "physical_parameters": physical.detach().tolist(),
        "margin_min": float(margin.min().detach()), "margin_max": float(margin.max().detach()),
        "min_abs_margin": float(margin.abs().min().detach())}
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt; do not overwrite prior evidence")
    torch.set_num_threads(1)
    initial = torch.linspace(-.25, .35, 11, **OPTIONS)
    theta, losses, accepted_steps = initial.clone(), [], []
    for _ in range(16):
        loss, grad = gradient(theta, detach_readout=True)
        losses.append(float(loss))
        step = .2
        for _ in range(14):
            trial = theta-step*grad
            with torch.no_grad():
                trial_loss = objective(trial)
            if trial_loss <= loss-1e-4*step*grad.square().sum():
                theta = trial.detach()
                accepted_steps.append(step)
                break
            step *= .5
        else:
            raise AssertionError("synthetic variable-projection line search failed")
    losses.append(float(objective(theta).detach()))
    points = [initial, initial+.04*torch.cos(torch.arange(11, **OPTIONS)), theta]
    records = [checkpoint(point) for point in points]
    h0, _, _ = features(initial, TRAIN)
    h1, _, _ = features(theta, TRAIN)
    feature_change = float(torch.linalg.vector_norm(h1-h0))
    readout_change = float(torch.linalg.vector_norm(solve_readout(h1, targets(TRAIN))
                                                   -solve_readout(h0, targets(TRAIN))))
    checks = {
        "readout_stationarity": all(r["normal_residual_max"] < 2e-12 for r in records),
        "readout_independent_qr": all(r["readout_normal_qr_max_error"] < 2e-11 for r in records),
        "full_equals_detached_envelope": all(r["envelope_error"] < 2e-10 for r in records),
        "explicit_feature_cotangent": all(r["cotangent_error"] < 2e-10 for r in records),
        "training_qr_finite_difference": all(max(r["finite_difference_errors"].values()) < 3e-7 for r in records),
        "outer_full_matches_finite_difference": all(max(r["outer_fd_errors"].values()) < 3e-7 for r in records),
        "outer_detach_is_incorrect": all(r["outer_missing_term_norm"] > 1e-3
                                         and r["outer_missing_term_relative_norm"] > .01 for r in records),
        "bounded_interior_fd_fixture": all(-.1 < r["margin_min"] < r["margin_max"] < .3
                                           and r["min_abs_margin"] > 1e-4 for r in records),
        "dynamic_features_and_readout_changed": feature_change > 1e-3 and readout_change > 1e-3,
        "synthetic_objective_decreased": losses[-1] < losses[0]*.99
            and all(new <= old+1e-12 for old,new in zip(losses, losses[1:])),
    }
    report = {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "scope": "bounded contact dynamic-feature integration and derivative check; no real-task, generalization, speed or BP-free claim",
        "device": "cpu", "dtype": "float64", "cuda_tested": False, "torch": torch.__version__,
        "ridge_lambda": RIDGE, "theta_dimension": 11, "train_rows": 23, "outer_rows": 17,
        "feature_columns": ["1", "A/.04", "R/.2"], "output_columns": 2,
        "targets": ["sin(2.7*u)+.25*u^2", "cos(1.9*u)-.15*u"],
        "target_origin": "analytic functions of u; independent of the contact kernel and readout",
        "finite_difference_reference": "central differences of fully re-solved augmented-QR objectives; no derivative calls",
        "checkpoints": records, "feature_change_norm": feature_change, "readout_change_norm": readout_change,
        "loss_trace": losses, "accepted_step_sizes": accepted_steps, "training_steps": 16,
        "training_rule": "fresh exact ridge solve, detached-W envelope gradient, Armijo descent on theta; outer data never optimize theta",
        "sources": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in [Path(__file__).resolve(), KERNEL]}}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks, "initial_loss": losses[0],
        "final_loss": losses[-1], "max_training_fd_error": max(max(r["finite_difference_errors"].values()) for r in records),
        "max_outer_fd_error": max(max(r["outer_fd_errors"].values()) for r in records),
        "outer_missing_term_norms": [r["outer_missing_term_norm"] for r in records]}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
