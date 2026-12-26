"""Compare batched tensor values/autograd with the qualified native operator."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import time

import torch
from tensor_kernel import asset_values, contact_values
from verify import BASE, HIGH, LOW, native


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt")
    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable; no CUDA validation performed")
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.manual_seed(20261214)
    options = dict(dtype=torch.float64, device=device)
    tensor = lambda values: torch.tensor(values, **options)
    rows = [BASE+[x] for x in [-.1, -1e-8, 0., 1e-12, 1e-8, .001, .03, .3]]
    rows += [list(p)+[x] for p in itertools.product(*zip(LOW, HIGH)) for x in [-.1, 0., .3]]
    native_rows = native(args.binary, rows)
    coordinates = tensor(rows).requires_grad_()
    values = contact_values(coordinates)
    jacobian = torch.stack([torch.autograd.grad(values[:, i].sum(), coordinates, retain_graph=True)[0]
                            for i in range(4)], dim=1)
    expected_values = tensor([row["values"] for row in native_rows])
    expected_jacobian = tensor([row["jacobian"] for row in native_rows])
    value_error = float((values-expected_values).abs().max().detach())
    gradient_error = float(((jacobian-expected_jacobian).abs()/(1+expected_jacobian.abs())).max().detach())
    if value_error > 2e-10 or gradient_error > 2e-10:
        raise AssertionError(f"native/tensor mismatch: values={value_error}, gradients={gradient_error}")
    positive_tiny = (coordinates[:, -1] > 0) & (coordinates[:, -1] <= .001)
    near_relative = float(((values[positive_tiny, 2]/expected_values[positive_tiny, 2])-1).abs().max().detach())
    if near_relative > 2e-10:
        raise AssertionError(f"near-boundary tensor cancellation: {near_relative}")

    checks = {}
    physical = tensor(BASE)
    scales = tensor([60., 1., 1., 1.])
    for x in [-.0001, 0., .0001, .15]:
        row = tensor(BASE+[x]).requires_grad_()
        checks[f"log_margin_gradcheck_{x}"] = bool(torch.autograd.gradcheck(
            lambda c: contact_values(c)/scales, (row,), eps=1e-7, atol=2e-6, rtol=2e-4))
    boundary = contact_values(tensor(BASE+[0.]))[0].detach()
    assets = (boundary*torch.exp(tensor([-.01, 0., .01]))).requires_grad_()
    theta = physical.detach().requires_grad_()
    # A is C1 but not C2 at V=B: central differences have O(step), not
    # O(step^2), truncation error when a parameter moves the free boundary.
    boundary_reference = native_rows[rows.index(BASE+[0.])]
    b_ref, alpha_ref = boundary_reference["values"][:2]
    b_liquidity = boundary_reference["jacobian"][0][6]
    margin_sensitivity = -b_liquidity/b_ref
    _, delta, tax, coupon, principal, sigma, _, maturity = BASE
    flow0 = delta*b_ref-(1-tax)*coupon+(alpha_ref*b_ref-principal)/maturity
    quadratic_coefficient = -flow0/(sigma*sigma*b_ref)
    fd_coefficient = math.copysign(1.,margin_sensitivity)*quadratic_coefficient*margin_sensitivity**2/2
    boundary_fd_errors, boundary_fd_signed = [], []
    for step in [1e-6, 1e-7, 1e-8]:
        plus, minus = physical.clone(), physical.clone()
        plus[6] += step
        minus[6] -= step
        difference = (asset_values(plus,boundary)[2]-asset_values(minus,boundary)[2])/(2*step)
        estimate = float(difference.detach())
        boundary_fd_signed.append(estimate)
        boundary_fd_errors.append(abs(estimate))
    checks["fixed_asset_boundary_fd_convergence"] = bool(boundary_fd_errors[-1] < 3e-6
        and all(new < .2*old for old,new in zip(boundary_fd_errors,boundary_fd_errors[1:])))
    checks["boundary_fd_theoretical_coefficient"] = abs(boundary_fd_signed[-1]/1e-8-fd_coefficient)/(1+abs(fd_coefficient)) < 1e-5
    checks["fixed_asset_gradcheck_including_boundary"] = bool(torch.autograd.gradcheck(
        lambda p,v: asset_values(p,v)/scales, (theta,assets), eps=1e-8, atol=3e-6, rtol=3e-4))

    # Cross-batch broadcasting: each theta row is shared by three assets and
    # each asset by two theta rows. Compare accumulated derivatives explicitly.
    shared_parameters = physical.repeat(2, 1).reshape(2, 1, 8)
    shared_parameters[1, 0, 2] += .001
    shared_parameters.requires_grad_()
    shared_assets = assets.detach().reshape(1, 3).requires_grad_()
    weights = torch.arange(1,25,**options).reshape(2,3,4)/24
    weighted = (asset_values(shared_parameters,shared_assets)*weights).sum()
    actual_p, actual_v = torch.autograd.grad(weighted,(shared_parameters,shared_assets))
    parameters_cpu = shared_parameters.detach().cpu().reshape(2,8).tolist()
    assets_cpu = shared_assets.detach().cpu().reshape(3).tolist()
    references = native(args.binary,[p+[0.] for p in parameters_cpu])
    reference_rows = [p+[math.log(v/ref["values"][0])] for p,ref in zip(parameters_cpu,references) for v in assets_cpu]
    reference_outputs = native(args.binary,reference_rows)
    expected_p, expected_v = torch.zeros_like(actual_p), torch.zeros_like(actual_v)
    for i, ref in enumerate(references):
        db = tensor(ref["jacobian"][0][:8])
        for j, v in enumerate(assets_cpu):
            gradient = weights[i,j] @ tensor(reference_outputs[3*i+j]["jacobian"])
            expected_p[i,0] += gradient[:8]-gradient[8]*db/ref["values"][0]
            expected_v[0,j] += gradient[8]/v
    broadcast_error = max(float(((actual_p-expected_p).abs()/(1+expected_p.abs())).max()),
                          float(((actual_v-expected_v).abs()/(1+expected_v.abs())).max()))
    checks["shared_parameter_and_asset_broadcast"] = broadcast_error < 2e-10
    for name, action in {
        "float32_rejected": lambda: contact_values(tensor(BASE+[0.]).float()),
        "state_profile_rejected": lambda: contact_values(tensor(BASE+[.300001])),
        "physical_profile_rejected": lambda: contact_values(tensor(BASE[:6]+[.01,1.,0.])),
    }.items():
        try:
            action()
        except ValueError:
            checks[name] = True
        else:
            checks[name] = False

    features = torch.cat((torch.randn(64,3,**options)*.75, torch.ones(64,1,**options)), -1)
    teacher = tensor([.45,-.3,.2,.1])
    teacher_margin = .09*torch.tanh(features@teacher)
    target_rows = native(args.binary,[BASE+[x] for x in teacher_margin.detach().cpu().tolist()])
    target = tensor([row["values"][2:] for row in target_rows])/tensor([.03,.2])
    coefficients = torch.zeros(4,requires_grad=True,**options)
    optimizer = torch.optim.Adam([coefficients],lr=.04)
    def prediction():
        margins = .09*torch.tanh(features@coefficients)
        batch = torch.cat((physical.expand(64,8),margins[:,None]),-1)
        return contact_values(batch)[:,2:]/tensor([.03,.2]), margins
    losses, initial_gradient = [], None
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    fit_start = time.perf_counter()
    for _ in range(160):
        optimizer.zero_grad()
        loss = (prediction()[0]-target).square().mean()
        loss.backward()
        if initial_gradient is None:
            initial_gradient = coefficients.grad.detach().cpu().tolist()
        if not bool(torch.isfinite(coefficients.grad).all()):
            raise AssertionError("nonfinite tensor training gradient")
        losses.append(float(loss.detach()))
        optimizer.step()
    with torch.no_grad():
        predicted, margins = prediction()
        final_loss = float((predicted-target).square().mean())
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    fit_seconds = time.perf_counter()-fit_start
    checks["training_from_boundary_native_targets"] = bool(final_loss < losses[0]*1e-4 and final_loss < 1e-7
        and (margins < 0).any() and (margins > 0).any() and any(initial_gradient))
    report = {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "device": str(device), "cuda_tested": device.type == "cuda", "dtype": "float64", "torch": torch.__version__,
        "value_rows": len(rows), "jacobian_entries": len(rows)*36, "max_abs_value_error": value_error,
        "max_scaled_jacobian_error": gradient_error, "max_near_equity_relative_error": near_relative,
        "max_scaled_broadcast_gradient_error": broadcast_error, "initial_loss": losses[0], "final_loss": final_loss,
        "fixed_asset_gradcheck_step": 1e-8, "boundary_fd_steps": [1e-6,1e-7,1e-8],
        "boundary_equity_parameter_fd_errors": boundary_fd_errors,
        "boundary_equity_parameter_fd_signed": boundary_fd_signed,
        "boundary_parameter": "liquidity", "boundary_parameter_sensitivity": b_liquidity,
        "boundary_log_margin_sensitivity": margin_sensitivity,
        "boundary_equity_quadratic_coefficient": quadratic_coefficient,
        "boundary_fd_first_order_theoretical_coefficient": fd_coefficient,
        "initial_parameter_gradient": initial_gradient, "learned": coefficients.detach().cpu().tolist(),
        "final_negative_states": int((margins<0).sum()), "final_positive_states": int((margins>0).sum()),
        "fit_steps": 160, "fit_wall_seconds": fit_seconds, "loss_trace": losses,
        "fit_scope": "four-coefficient integration fixture with qualified-native targets; no task or speed superiority claim",
        "method": "pure torch pricing and autograd with 16-point quadrature; same local profile; guards synchronize device status",
        "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
        "sources": {name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                    for name in ["tensor_kernel.py","verify_tensor.py"]}, "wall_seconds": time.perf_counter()-started}
    text = json.dumps(report,indent=2,allow_nan=False)+"\n"
    args.output.write_text(text)
    print(json.dumps({k:v for k,v in report.items() if k != "loss_trace"},indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
