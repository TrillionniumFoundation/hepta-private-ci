"""One CPU FP32 feasibility diagnostic; production API remains float64-only.

A private in-memory source copy changes only the dtype gate. Numerical budgets
are fixed below; a failed budget is recorded, never repaired by changing cases.
"""
import argparse
import hashlib
import json
from pathlib import Path
import types

import torch

EXPECTED_KERNEL_SHA = "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3"
OLD_GATE = "value.dtype != torch.float64"
NEW_GATE = "value.dtype not in (torch.float32, torch.float64)"
BUDGETS = {"boundary_absolute": 1e-4, "alpha_A_R_absolute": 2e-6,
           "jacobian_scaled": 1e-4, "small_positive_A_relative": 1e-4,
           "encoded_margin_1e8_absolute": 1e-9}
NAMES = ["r", "delta", "tax", "C", "P", "sigma", "liquidity", "m"]


def kernels(repo):
    path = repo / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
    source = path.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_KERNEL_SHA:
        raise RuntimeError("source identity changed; this diagnostic requires its pinned kernel")
    text = source.decode()
    if text.count(OLD_GATE) != 1:
        raise RuntimeError("expected exactly one mechanical dtype-gate replacement")
    changed = text.replace(OLD_GATE, NEW_GATE)
    original, private = types.ModuleType("contact_original64"), types.ModuleType("contact_private32")
    exec(compile(text, str(path), "exec"), original.__dict__)
    exec(compile(changed, "<private_contact_dtype_gate_only>", "exec"), private.__dict__)
    return original, private, {"source_path": str(path.relative_to(repo)), "source_sha256": digest,
        "private_source_sha256": hashlib.sha256(changed.encode()).hexdigest(),
        "unique_mechanical_diff": {"old": OLD_GATE, "new": NEW_GATE, "replacement_count": 1},
        "source_written_or_production_monkeypatched": False}


def evaluate(function, coordinates):
    inputs = coordinates.detach().clone().requires_grad_()
    output = function(inputs)
    jacobian = torch.stack([torch.autograd.grad(output[:, i].sum(), inputs, retain_graph=i < 3)[0]
                            for i in range(4)], 1)
    return output.detach(), jacobian.detach()


def comparison(actual, reference, coordinates, last_coordinate):
    output, jacobian = actual
    expected, derivative = reference
    value_error = (output.double()-expected).abs()
    gradient_error = (jacobian.double()-derivative).abs()/(1+derivative.abs())
    flat = int(gradient_error.argmax())
    row, remainder = divmod(flat, derivative.shape[1]*derivative.shape[2])
    component, parameter = divmod(remainder, derivative.shape[2])
    errors = value_error.amax(dim=0)
    worst_values = []
    for i, name in enumerate(["B", "alpha", "A", "R"]):
        at = int(value_error[:,i].argmax())
        worst_values.append({"output": name, "row": at, "inputs": coordinates[at].double().tolist(),
            "actual": float(output[at,i]), "reference": float(expected[at,i]),
            "absolute_error": float(value_error[at,i])})
    return {"output_dtype": str(output.dtype), "jacobian_dtype": str(jacobian.dtype),
        "max_value_absolute_by_output": errors.tolist(),
        "worst_values_by_output": worst_values,
        "max_scaled_jacobian_by_output": gradient_error.amax(dim=(0,2)).tolist(),
        "max_scaled_jacobian": float(gradient_error.max()),
        "values_within_budget": bool(errors[0] <= BUDGETS["boundary_absolute"]
            and (errors[1:] <= BUDGETS["alpha_A_R_absolute"]).all()),
        "jacobian_within_budget": bool(gradient_error.max() <= BUDGETS["jacobian_scaled"]),
        "worst_jacobian": {"row": row, "output": ["B","alpha","A","R"][component],
            "coordinate": (NAMES+[last_coordinate])[parameter], "inputs": coordinates[row].double().tolist(),
            "actual": float(jacobian[row,component,parameter]),
            "reference": float(derivative[row,component,parameter]),
            "scaled_error": float(gradient_error[row,component,parameter])}}


def quantization_effect(quantized_reference, intended_reference):
    qv, qj = quantized_reference
    iv, ij = intended_reference
    return {"max_value_absolute_by_output": (qv-iv).abs().amax(0).tolist(),
        "max_scaled_jacobian": float(((qj-ij).abs()/(1+ij.abs())).max()),
        "scope": "both evaluations use original FP64 kernel; only supplied inputs differ"}


def encoding_resolution(boundary):
    anchor = boundary.float()
    ulp = torch.nextafter(anchor, torch.full_like(anchor, float("inf")))-anchor
    records = []
    for margin in [-1e-6, -1e-8, 0., 1e-12, 1e-8, 1e-6, .01]:
        intended = torch.tensor(margin, dtype=torch.float64)
        stored_v = (anchor.double()*torch.exp(intended)).float()
        naive = torch.log(stored_v/anchor)
        log1p = torch.log1p((stored_v-anchor)/anchor)
        records.append({"intended_margin": margin, "direct_float32_margin": float(intended.float()),
            "stored_asset": float(stored_v), "asset_equals_stored_boundary": bool(stored_v == anchor),
            "log_ratio_float32": float(naive), "log1p_float32": float(log1p),
            "exact_margin_of_stored_pair_float64": float(torch.log(stored_v.double()/anchor.double()))})
    selected = next(row for row in records if row["intended_margin"] == 1e-8)
    return {"anchor_semantics": "encode V about an already stored FP32 boundary, isolating representation loss from pricing error",
        "boundary_reference_float64": float(boundary), "stored_boundary_float32": float(anchor),
        "asset_ulp": float(ulp), "ulp_over_boundary": float(ulp/anchor), "rows": records,
        "margin_1e8_absolute_error": abs(selected["log1p_float32"]-1e-8),
        "margin_1e8_budget_pass": abs(selected["log1p_float32"]-1e-8) <= BUDGETS["encoded_margin_1e8_absolute"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new output; prior results must be preserved")
    torch.set_num_threads(1)
    original, private, identity = kernels(args.repo.resolve())
    options = dict(dtype=torch.float64, device="cpu")
    lower, upper = torch.tensor(original.LOWER, **options), torch.tensor(original.UPPER, **options)
    center, halfwidth = (lower+upper)/2, (upper-lower)/2
    generator = torch.Generator(device="cpu").manual_seed(2026121403)
    sampled = center+.8*halfwidth*(2*torch.rand((8,8), generator=generator, **options)-1)
    profiles = torch.cat((center[None], sampled))
    margins = torch.tensor([-.1,-.05,-1e-8,0.,1e-12,1e-8,1e-6,.01,.1,.3], **options)
    margins[0] = torch.nextafter(torch.tensor(-.1, dtype=torch.float32), torch.tensor(float("inf"), dtype=torch.float32)).double()
    margins[-1] = torch.nextafter(torch.tensor(.3, dtype=torch.float32), torch.tensor(-float("inf"), dtype=torch.float32)).double()
    intended = torch.cat((profiles.repeat_interleave(margins.numel(), 0), margins.repeat(profiles.shape[0])[:,None]), -1)
    input32 = intended.float()
    reference = evaluate(original.contact_values, input32.double())
    unquantized = evaluate(original.contact_values, intended)
    actual = evaluate(private.contact_values, input32)
    state = comparison(actual, reference, input32, "x")
    small = (input32[:,8] > 0) & (input32[:,8] <= 1e-6)
    relative = (actual[0][small,2].double()/reference[0][small,2]-1).abs()
    state["small_positive_A_relative_error"] = float(relative.max())
    state["small_positive_A_rows"] = int(small.sum())
    state["small_positive_A_within_budget"] = bool(relative.max() <= BUDGETS["small_positive_A_relative"])
    near_row = int(torch.nonzero(small)[int(relative.argmax()),0])
    state["worst_small_positive_A"] = {"inputs": input32[near_row].double().tolist(),
        "actual": float(actual[0][near_row,2]), "reference": float(reference[0][near_row,2])}

    with torch.no_grad():
        boundary = original.contact_values(torch.cat((center, center.new_tensor([0.]))))[0]
    asset_margins = center.new_tensor([-1e-6,0.,1e-8,1e-6,.01,.1])
    assets = boundary*torch.exp(asset_margins)
    asset_intended = torch.cat((center.expand(assets.numel(),8), assets[:,None]), -1)
    asset32 = asset_intended.float()
    original_asset = lambda row: original.asset_values(row[:,:8], row[:,8])
    private_asset = lambda row: private.asset_values(row[:,:8], row[:,8])
    asset_reference = evaluate(original_asset, asset32.double())
    asset_unquantized = evaluate(original_asset, asset_intended)
    asset_actual = evaluate(private_asset, asset32)
    fixed = comparison(asset_actual, asset_reference, asset32, "V")
    fixed["intended_log_margins"] = asset_margins.tolist()
    fixed["same_input_reference_log_margins"] = torch.log(asset32[:,8].double()/asset_reference[0][:,0]).tolist()
    fixed["private_fp32_log_margins"] = torch.log(asset32[:,8]/asset_actual[0][:,0]).double().tolist()
    resolution = encoding_resolution(boundary)
    try:
        original.contact_values(input32[:1])
    except ValueError:
        original_rejects_float32 = True
    else:
        original_rejects_float32 = False
    arithmetic_checks = {"state_values": state["values_within_budget"],
        "state_jacobian": state["jacobian_within_budget"],
        "small_positive_equity": state["small_positive_A_within_budget"],
        "fixed_asset_values": fixed["values_within_budget"],
        "fixed_asset_jacobian": fixed["jacobian_within_budget"]}
    checks = {**arithmetic_checks, "original_api_still_rejects_float32": original_rejects_float32,
        "private_outputs_and_gradients_are_float32": all(t.dtype == torch.float32 for t in (*actual,*asset_actual)),
        "original_source_unchanged": hashlib.sha256((args.repo/identity["source_path"]).read_bytes()).hexdigest() == EXPECTED_KERNEL_SHA,
        "asset_encoding_preserves_margin_1e8": resolution["margin_1e8_budget_pass"]}
    report = {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "arithmetic_budget_status": "pass" if all(arithmetic_checks.values()) else "fail",
        "scope": "one private CPU FP32 diagnostic; not production support, CUDA qualification or a speed benchmark",
        "device": "cpu", "torch": torch.__version__, "cuda_tested": False, "production_float32_supported": False,
        "budgets_fixed_before_run": BUDGETS, "identity": identity,
        "diagnostic_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "diagnostic_execution_path": str(Path(__file__).resolve()),
        "physical_sampling": "midpoint plus 8 seed-2026121403 bounded samples at 0.8 halfwidth",
        "intended_physical_profiles": profiles.tolist(), "intended_state_margins": margins.tolist(),
        "state_rows": input32.shape[0], "state_jacobian_entries": actual[1].numel(),
        "same_input_reference": "FP32-representable input cast exactly to FP64, evaluated by unchanged original kernel",
        "state_arithmetic": state, "state_input_quantization": quantization_effect(reference,unquantized),
        "fixed_asset_rows": asset32.shape[0], "fixed_asset_arithmetic": fixed,
        "fixed_asset_input_quantization": quantization_effect(asset_reference,asset_unquantized),
        "asset_encoding_resolution": resolution,
        "endpoint_contract": "nominal -0.1 and 0.3 moved one float32 step inward before sampling; original FP64 guards also execute"}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks, "arithmetic_budget_status": report["arithmetic_budget_status"],
        "state_value_errors": state["max_value_absolute_by_output"], "state_jacobian_error": state["max_scaled_jacobian"],
        "near_equity_relative_error": state["small_positive_A_relative_error"],
        "asset_value_errors": fixed["max_value_absolute_by_output"], "asset_jacobian_error": fixed["max_scaled_jacobian"],
        "asset_ulp": resolution["asset_ulp"], "margin_1e8_encoding_error": resolution["margin_1e8_absolute_error"]}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
