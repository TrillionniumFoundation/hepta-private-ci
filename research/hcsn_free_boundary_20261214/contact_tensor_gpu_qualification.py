"""Pinned dual-contact tensor CUDA qualification; no model-quality or speed claim."""
import hashlib
import json
import math
import pathlib
import platform
import time
import traceback

REQUEST_ID = "hcsn-contact-tensor-gpu-20261214-v1"
SOURCE_COMMIT = "2227fe33e952be8f7e84c045aeab1e7879823edc"
KERNEL_PATH = "tools/hcsn/native_contact_20261213/tensor_kernel.py"
KERNEL_SHA256 = "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3"
KERNEL_SOURCE = "\"\"\"Batched eager tensor realization of the bounded dual-contact reference.\n\nAll pricing arithmetic and autograd stay on the input device. Only CPU float64\nhas been qualified; CUDA uses the same tensor operations but needs its own run.\nThe strict data-dependent guards synchronize scalar status on CUDA. Both\nchannels are C1 across zero; a mathematical Hessian there is generally absent.\nNumerical evaluation still uses 16-point Gauss-Legendre quadrature.\n\"\"\"\nimport math\n\nimport torch\n\nLOWER = [.0795, .0198, .268, 6.36, 61.5, .228, .0345, .995]\nUPPER = [.0805, .0202, .272, 6.42, 61.86, .232, .0355, 1.005]\n_NODES = [.09501250983763744, .2816035507792589, .45801677765722737,\n          .6178762444026438, .755404408355003, .8656312023878318,\n          .9445750230732326, .9894009349916499]\n_WEIGHTS = [.1894506104550685, .1826034150449236, .16915651939500254,\n            .14959598881657673, .12462897125553403, .09515851168249279,\n            .06225352393864789, .027152459411754095]\n\n\ndef _require(condition, message):\n    if not bool(condition.all()):\n        raise ValueError(message)\n\n\ndef _tensor_contract(value):\n    if value.dtype != torch.float64 or value.device.type not in (\"cpu\", \"cuda\"):\n        raise ValueError(\"contact tensor inputs require float64 on CPU or CUDA\")\n\n\ndef _cdf(value):\n    return .5 * torch.special.erfc(-value / math.sqrt(2))\n\n\ndef _model(parameters):\n    _tensor_contract(parameters)\n    if parameters.ndim < 1 or parameters.shape[-1] != 8 or not parameters.numel():\n        raise ValueError(\"expected nonempty [..., 8] free physical parameters\")\n    _require(torch.isfinite(parameters) & (parameters >= parameters.new_tensor(LOWER))\n             & (parameters <= parameters.new_tensor(UPPER)), \"physical parameter outside dual-contact profile\")\n    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters.unbind(-1)\n    positive, half_weights = parameters.new_tensor(_NODES), parameters.new_tensor(_WEIGHTS) / 2\n    nodes = torch.cat(((1-positive)/2, (1+positive)/2))\n    weights = torch.cat((half_weights, half_weights))\n    s2, rate = sigma.square(), r+liquidity\n    a = (r-delta-s2/2)/s2\n    z, h = torch.sqrt(a.square()+2*r/s2), torch.sqrt(a.square()+2*rate/s2)\n    gamma = z+a\n    eta = 2*r/(s2*gamma)\n    scale = sigma*torch.sqrt(maturity)\n    p, w = principal/maturity, coupon/(maturity*rate)\n    d = torch.exp(-rate*maturity)*(p-w)\n    l = (1-tax)*coupon-torch.expm1(-rate*maturity)*(p-w)\n    s_flow = coupon-torch.expm1(-rate*maturity)*(p-w)\n\n    def tail(root, y):\n        endpoints = torch.stack((y, -y), -1)\n        root, scale_q = root[..., None, None], scale[..., None, None]\n        at = -root + nodes*(root+endpoints[..., None])\n        argument = at*scale_q\n        density = torch.exp(-.5*argument.square())/math.sqrt(2*math.pi)\n        integrand = scale_q*density + at*scale_q.square()*_cdf(-root*scale_q)*torch.exp(\n            .5*(root-at)*(root+at)*scale_q.square())\n        return (integrand*weights).sum(dim=(-1, -2))\n\n    ur, tr, uq, tq = tail(z,a), tail(z,h), tail(h,a), tail(h,h)\n    recovery = (s_flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)\n    boundary = (l/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))\n    alpha, infinity = recovery/boundary, s_flow/rate\n    tolerance = 64*torch.finfo(parameters.dtype).eps*(1+boundary.abs()+recovery.abs()+principal+coupon)\n    constraints = torch.stack((boundary-recovery, recovery, infinity, p-recovery/maturity,\n        w-recovery/maturity, p-recovery/maturity+(1-tax)*coupon-delta*boundary,\n        p-recovery/maturity+coupon-(liquidity+delta)*recovery), -1)\n    _require(torch.isfinite(constraints) & (constraints > tolerance[..., None]),\n             \"dual-contact sufficient inequalities failed\")\n    return (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,\n            delta, tax, coupon, maturity, nodes, weights)\n\n\ndef _channels(model, x):\n    _tensor_contract(x)\n    if not x.numel():\n        raise ValueError(\"expected a nonempty log-margin tensor\")\n    _require(torch.isfinite(x) & (x >= -.1) & (x <= .3), \"log-margin outside [-0.1, 0.3]\")\n    (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,\n     delta, tax, coupon, maturity, nodes, weights) = model\n    positive = torch.clamp_min(x, 0)\n    at = positive[..., None]*nodes\n    gap = positive[..., None]-at\n    aq, hq, sq = a[..., None], h[..., None], scale[..., None]\n    f = _cdf(-at/sq-aq*sq)+torch.exp(-2*aq*at)*_cdf(-at/sq+aq*sq)\n    g = torch.exp((-aq+hq)*at)*_cdf(-at/sq-hq*sq)+torch.exp((-aq-hq)*at)*_cdf(-at/sq+hq*sq)\n    bond = w[..., None]+d[..., None]*(1-f)+(recovery/maturity-w)[..., None]*g\n    flow = (delta*boundary)[..., None]*torch.exp(at)-((1-tax)*coupon+p)[..., None]+bond\n    eq_kernel = torch.exp(-(z+a)[..., None]*gap)*torch.expm1(2*z[..., None]*gap)\n    equity = -positive/(z*s2)*(eq_kernel*flow*weights).sum(-1)\n    decay = torch.exp(-(h+a)*positive)\n    debt_kernel = torch.exp(-(h+a)[..., None]*gap)*torch.expm1(2*h[..., None]*gap)\n    debt = recovery*decay+recovery*(1+h+a)/(2*h)*decay*torch.expm1(2*h*positive)\n    debt -= positive/(h*s2)*(debt_kernel*((coupon+p)[..., None]-bond)*weights).sum(-1)\n    equity = torch.where(x <= 0, torch.zeros_like(x), equity)\n    debt = torch.where(x <= 0, recovery*torch.exp(x), debt)\n    output = torch.stack(torch.broadcast_tensors(boundary, alpha, equity/boundary, 1-debt/infinity), -1)\n    _require(torch.isfinite(output), \"nonfinite contact tensor output\")\n    return output\n\n\ndef contact_values(coordinates):\n    \"\"\"Input [...,9] -> [...,4], with all physical and state autograd paths.\"\"\"\n    _tensor_contract(coordinates)\n    if coordinates.ndim < 1 or coordinates.shape[-1] != 9 or not coordinates.numel():\n        raise ValueError(\"expected nonempty [...,9] contact coordinates\")\n    return _channels(_model(coordinates[..., :8]), coordinates[..., 8])\n\n\ndef asset_values(parameters, assets):\n    \"\"\"Broadcast free parameters [...,8] and V; include endogenous B/alpha chains.\n\n    Shared physical parameters are evaluated once before broadcasting margins.\n    The returned first derivatives are two-sided at V=B inside the local box.\n    \"\"\"\n    _tensor_contract(assets)\n    if parameters.device != assets.device:\n        raise ValueError(\"physical parameters and assets must share a device\")\n    _require(torch.isfinite(assets) & (assets > 0), \"assets must be finite and positive\")\n    model = _model(parameters)\n    return _channels(model, torch.log(assets/model[0]))\n"
SCIENCE_BUDGET_SECONDS = 120.0
OUTPUT_NAME = "contact_tensor_gpu_result.json"


def main():
    started = time.monotonic()
    result = {
        "schema": "hcsn-contact-tensor-cuda-qualification-v1",
        "request_id": REQUEST_ID,
        "source_commit": SOURCE_COMMIT,
        "kernel_path": KERNEL_PATH,
        "kernel_sha256": KERNEL_SHA256,
        "harness_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
        "purpose": "actual bounded FP64 contact values, physical/state derivatives, and C1 contact qualification on CUDA",
        "python": platform.python_version(),
        "model_quality_claim": False,
        "training_speedup_claim": False,
        "fp32_qualified": False,
        "global_parameter_domain_qualified": False,
        "mathematical_proof_claim": False,
        "checks": [],
    }
    try:
        import torch
        if hashlib.sha256(KERNEL_SOURCE.encode()).hexdigest() != KERNEL_SHA256:
            raise RuntimeError("PINNED_KERNEL_IDENTITY_MISMATCH")
        scope = {"__name__": "pinned_contact_tensor_kernel"}
        exec(compile(KERNEL_SOURCE, KERNEL_PATH, "exec"), scope)
        contact_values, asset_values = scope["contact_values"], scope["asset_values"]
        torch.set_num_threads(2)
        torch.use_deterministic_algorithms(True)
        result.update(torch_version=torch.__version__, cuda_runtime=torch.version.cuda)
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA_DEVICE_NOT_AVAILABLE")
        device = torch.device("cuda:0")
        prop = torch.cuda.get_device_properties(device)
        result["device"] = {"name": prop.name, "compute_capability": [prop.major, prop.minor],
                            "total_memory_bytes": prop.total_memory,
                            "multiprocessor_count": prop.multi_processor_count}
        if "T4" not in prop.name:
            raise RuntimeError("REQUESTED_T4_NOT_OBSERVED")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.cuda.reset_peak_memory_stats()
        gen = torch.Generator(device="cpu").manual_seed(20261214)
        lower = torch.tensor(scope["LOWER"], dtype=torch.float64)
        upper = torch.tensor(scope["UPPER"], dtype=torch.float64)
        width = upper - lower
        center = (upper + lower) / 2

        def budget():
            if time.monotonic() - started > SCIENCE_BUDGET_SECONDS:
                raise RuntimeError("SCIENCE_BUDGET_EXCEEDED")

        def append(name, passed, **details):
            result["checks"].append({"name": name, "passed": bool(passed), **details})
            budget()

        def scaled_error(actual, expected):
            finite = bool(torch.isfinite(actual).all() and torch.isfinite(expected).all())
            delta = (actual - expected).abs()
            return finite, float(delta.max()), float((delta / (1 + expected.abs())).max())

        def point_jacobian(function, coordinates):
            point = coordinates.detach().clone().requires_grad_(True)
            values = function(point)
            rows = [torch.autograd.grad(values[..., j].sum(), point, retain_graph=j < 3)[0]
                    for j in range(4)]
            return values.detach(), torch.stack(rows, -2).detach()

        # All 256 physical corners and 64 deterministic interior parameter points.
        bits = torch.tensor([[float((i >> j) & 1) for j in range(8)] for i in range(256)],
                            dtype=torch.float64)
        interior = 0.05 + 0.9 * torch.rand((64, 8), generator=gen, dtype=torch.float64)
        parameters = lower + torch.cat((bits, interior), 0) * width
        margins = torch.tensor([-.099, -.03, -1e-7, 0., 1e-7, .03, .15, .299],
                               dtype=torch.float64)
        coords = torch.cat((parameters[:, None, :].expand(-1, len(margins), -1),
                            margins[None, :, None].expand(len(parameters), -1, -1)), -1)
        coords = coords.reshape(-1, 9).contiguous()
        result["input_coordinates"] = {"shape": list(coords.shape), "physical_corners": 256,
                                     "interior_points": 64, "state_margins": margins.tolist(),
                                     "coordinate_order": ["r","delta","tax","coupon","principal",
                                                          "sigma","liquidity","maturity","x"],
                                     "output_order": ["boundary","alpha","A_equity_over_boundary",
                                                      "R_one_minus_debt_over_infinity"]}
        cpu_values, cpu_jac = point_jacobian(contact_values, coords)
        gpu_values, gpu_jac = point_jacobian(contact_values, coords.to(device))
        torch.cuda.synchronize()
        gpu_values, gpu_jac = gpu_values.cpu(), gpu_jac.cpu()
        fv, av, sv = scaled_error(gpu_values, cpu_values)
        fg, ag, sg = scaled_error(gpu_jac, cpu_jac)
        append("full_box_cpu_cuda_values_and_all_9_coordinate_derivatives",
               fv and fg and sv <= 2e-10 and sg <= 5e-9,
               points=len(coords), dtype="float64", values_max_abs_error=av,
               values_max_scaled_error=sv, values_scaled_tolerance=2e-10,
               jacobian_max_abs_error=ag, jacobian_max_scaled_error=sg,
               jacobian_scaled_tolerance=5e-9,
               jacobian_shape=list(cpu_jac.shape),
               per_output_value_max_abs_error=(gpu_values-cpu_values).abs().amax(0).tolist(),
               per_output_derivative_max_abs_error=(gpu_jac-cpu_jac).abs().amax((0,2)).tolist())

        # Hold V fixed while differentiating physical parameters: this includes dB/dtheta.
        interior_p = lower + (0.2 + 0.6 * torch.rand((24, 8), generator=gen, dtype=torch.float64)) * width
        xasset = torch.linspace(-.08, .25, 24, dtype=torch.float64)
        b0 = contact_values(torch.cat((interior_p, torch.zeros((24, 1), dtype=torch.float64)), -1))[:, 0]
        fixed_assets = b0.detach() * torch.exp(xasset)
        asset_coords = torch.cat((interior_p, fixed_assets[:, None]), -1)
        def asset_fn(q):
            return asset_values(q[..., :8], q[..., 8])
        av_cpu, aj_cpu = point_jacobian(asset_fn, asset_coords)
        av_gpu, aj_gpu = point_jacobian(asset_fn, asset_coords.to(device))
        av_gpu, aj_gpu = av_gpu.cpu(), aj_gpu.cpu()
        f1, a1, s1 = scaled_error(av_gpu, av_cpu)
        f2, a2, s2 = scaled_error(aj_gpu, aj_cpu)
        append("fixed_asset_endogenous_boundary_full_chain_rule",
               f1 and f2 and s1 <= 2e-10 and s2 <= 5e-9,
               points=24, values_max_abs_error=a1, values_max_scaled_error=s1,
               derivative_max_abs_error=a2, derivative_max_scaled_error=s2,
               values_scaled_tolerance=2e-10, derivative_scaled_tolerance=5e-9)

        # Independent central differences of every coordinate, at points away from x=0.
        fdp = center[None, :] + (torch.rand((12, 8), generator=gen, dtype=torch.float64)-.5)*width*.5
        fdx = torch.tensor([-.07, -.02, -.0007, .0007, .01, .04, .07, .11, .17, .21, .25, .28],
                           dtype=torch.float64)
        fdq = torch.cat((fdp, fdx[:, None]), -1).to(device)
        scale = torch.cat((width, torch.tensor([.1], dtype=torch.float64))).to(device)
        _, ad = point_jacobian(contact_values, fdq)
        epsilon = 1e-5
        columns = []
        with torch.no_grad():
            for j in range(9):
                perturb = torch.zeros_like(fdq)
                perturb[:, j] = epsilon * scale[j]
                columns.append((contact_values(fdq+perturb)-contact_values(fdq-perturb))/(2*epsilon))
        finite_difference = torch.stack(columns, -1)
        normalized_ad = ad * scale
        ff, af, sf = scaled_error(finite_difference, normalized_ad)
        append("all_9_coordinate_cuda_gradients_vs_independent_central_difference",
               ff and sf <= 3e-6, points=12, normalized_step=epsilon,
               max_abs_error=af, max_scaled_error=sf, scaled_tolerance=3e-6,
               per_coordinate_max_abs_error=(finite_difference-normalized_ad).abs().amax((0,1)).cpu().tolist(),
               excludes_join_for_two_sided_finite_difference=True)

        # At contact: A=0 and dA/dx=0; dR/dx=R-1=-recovery/infinity.
        join_p = parameters.to(device)
        zero = torch.zeros((len(join_p), 1), device=device, dtype=torch.float64)
        at_zero, jac_zero = point_jacobian(contact_values, torch.cat((join_p, zero), -1))
        exact_errors = {
            "A_value": float(at_zero[:, 2].abs().max().cpu()),
            "A_x_derivative": float(jac_zero[:, 2, 8].abs().max().cpu()),
            "R_x_matches_R_minus_1": float((jac_zero[:, 3, 8] - (at_zero[:, 3]-1)).abs().max().cpu()),
            "boundary_x_derivative": float(jac_zero[:, 0, 8].abs().max().cpu()),
            "alpha_x_derivative": float(jac_zero[:, 1, 8].abs().max().cpu()),
        }
        append("exact_contact_values_and_first_derivative_identities",
               max(exact_errors.values()) <= 2e-12, points=len(join_p),
               max_abs_errors=exact_errors, absolute_tolerance=2e-12)
        join_history = []
        for epsilon in (1e-4, 1e-5, 1e-6, 1e-7):
            side_errors = {}
            for label, sign in (("left", -1), ("right", 1)):
                values, jac = point_jacobian(contact_values, torch.cat((join_p, zero+sign*epsilon), -1))
                _, va, vs = scaled_error(values, at_zero)
                _, ja, js = scaled_error(jac, jac_zero)
                side_errors[label] = {"value_max_abs_difference": va, "value_max_scaled_difference": vs,
                                      "jacobian_max_abs_difference": ja, "jacobian_max_scaled_difference": js}
            join_history.append({"epsilon": epsilon, "sides": side_errors})
        last = join_history[-1]["sides"]
        append("one_sided_first_derivative_limits_at_contact",
               max(v["value_max_scaled_difference"] for v in last.values()) <= 1e-5 and
               max(v["jacobian_max_scaled_difference"] for v in last.values()) <= 1e-4,
               points_per_side=len(join_p), history=join_history,
               terminal_value_scaled_tolerance=1e-5, terminal_jacobian_scaled_tolerance=1e-4,
               does_not_claim_Hessian_at_contact=True)
        torch.cuda.synchronize()
        result["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated()
        result["passed"] = all(c["passed"] for c in result["checks"])
        result["qualification_scope"] = "pinned eager FP64 tensor implementation in the declared bounded physical box; finite empirical qualification"
    except Exception as exc:
        result.update(passed=False, error_type=type(exc).__name__, error=str(exc))
        result["traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.monotonic() - started
    output = pathlib.Path(OUTPUT_NAME)
    output.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"request_id": REQUEST_ID, "passed": result["passed"],
                      "artifact": OUTPUT_NAME, "artifact_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
