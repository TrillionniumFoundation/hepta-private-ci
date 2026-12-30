"""Frozen FP64 CUDA qualification of a truly dynamic liquidity field.

This is a finite numerical/graph comparison, not training or a uniform proof.
Run the separately frozen CPU gate before allocating the single cloud request.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = {
    "tools/hcsn/native_contact_20261213/tensor_kernel.py": "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3",
    "research/hcsn_free_boundary_20261214/polynomial_contact.py": "954db98baf29a9ff55e0297561a6c0c0f5ec5f875e5f1e224f4fa9f305cc9693",
    "research/hcsn_free_boundary_20261214/vectorized_contact.py": "c8b41ad4c42366e898b40e7bab86765a6d7c9a8a7d1288d4053502d0da0f31b8",
    "research/hcsn_free_boundary_20261214/liquidity_field.py": "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903",
    "research/hcsn_free_boundary_20261214/liquidity_field_table_v1.json": "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8",
    "research/hcsn_free_boundary_20261214/adaptive_field_cloud_protocol_v1.json": "78334932a666418c150ecb2da6f6b0f6ba488cc181c6cc3b5a67e8a7067b658e",
}
OUTPUT = "adaptive_field_cloud_result.json"
ARRAYS = "adaptive_field_cloud_arrays.npz"
BUNDLE = "adaptive_field_cloud_bundle.zip"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def qualify(report, arrays):
    import numpy as np
    import torch

    started = time.monotonic()
    for relative, digest in PINS.items():
        if hashlib.sha256((ROOT/relative).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen source identity mismatch: " + relative)
    protocol = json.loads((HERE/"adaptive_field_cloud_protocol_v1.json").read_bytes())
    report.update(protocol=protocol, sources=PINS, harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_REQUIRED: no CPU substitute is admitted")
    device = torch.device("cuda:0")
    torch.manual_seed(protocol["seed"])
    report["runtime"] = {"device": str(device), "gpu": torch.cuda.get_device_name(device),
        "capability": list(torch.cuda.get_device_capability(device)), "torch": torch.__version__,
        "cuda": torch.version.cuda, "numpy": np.__version__, "python": platform.python_version(),
        "dtype": "float64", "device_total_memory_bytes": torch.cuda.get_device_properties(device).total_memory}
    old = load_module("tensor_kernel", ROOT/"tools/hcsn/native_contact_20261213/tensor_kernel.py")
    load_module("polynomial_contact", HERE/"polynomial_contact.py")
    vector = load_module("vectorized_contact", HERE/"vectorized_contact.py")
    field = load_module("liquidity_field", HERE/"liquidity_field.py")
    t0 = time.perf_counter()
    static_cpu = field.prepare_numpy(HERE/"liquidity_field_table_v1.json", PINS[
        "research/hcsn_free_boundary_20261214/liquidity_field_table_v1.json"])
    table_read_seconds = time.perf_counter()-t0
    if static_cpu["document"]["fixed_center_binary64"] != protocol["physical_center"]:
        raise ValueError("seven frozen financial coordinates do not match")
    torch.cuda.synchronize(device)
    before = torch.cuda.memory_allocated(device)
    torch.cuda.reset_peak_memory_stats(device)
    t0 = time.perf_counter()
    static = field.prepare_torch(static_cpu, device, torch.float64)
    torch.cuda.synchronize(device)
    report["static_table"] = {"sha256": static_cpu["sha256"], "read_validate_seconds": table_read_seconds,
        "upload_seconds": time.perf_counter()-t0, "tensor_bytes": static["matrix"].numel()*static["matrix"].element_size(),
        "allocated_delta_bytes": torch.cuda.memory_allocated(device)-before,
        "peak_increment_bytes": torch.cuda.max_memory_allocated(device)-before,
        "generation_seconds_from_frozen_table": static_cpu["document"]["prepare_seconds"],
        "generation_reexecuted_here": False, "generation_source_hashes": static_cpu["document"]["sources"]}
    center = torch.tensor(protocol["physical_center"], device=device, dtype=torch.float64)
    with torch.no_grad():
        base_boundary = old._model(center)[0].detach()
        table_boundary = center.new_tensor(static_cpu["document"]["base_boundary_binary64"])
        field_shift = torch.log(table_boundary/base_boundary)
    report["boundary_coordinate"] = {"original_center_B0": float(base_boundary),
        "table_center_B0": float(table_boundary), "field_constant_log_shift": float(field_shift),
        "rule": "b_field=table_b+log(table_B0/original_B0); corrected b is passed to channels and used in x=a-b"}
    variants = protocol["variants"]
    point = protocol["point_qualification"]
    graph = protocol["graph"]
    timing = protocol["timing"]
    rng = np.random.default_rng(protocol["seed"])

    def check(name, passed, **details):
        report["checks"].append({"name": name, "passed": bool(passed), **details})

    def time_left():
        if time.monotonic()-started > protocol["resource"]["scientific_timeout_seconds"]-10:
            raise TimeoutError("preserving partial evidence before the 300-second scientific limit")

    def physical(liquidity):
        return torch.cat((center[:6].expand(liquidity.shape+(6,)), liquidity.unsqueeze(-1),
                          center[7:].expand(liquidity.shape+(1,))), -1)

    def evaluate(variant, liquidity, coordinate, *, absolute=False):
        # Exactly one dynamic preparation per call, including each RK4 stage.
        if variant == "liquidity_field":
            prepared = field.condition_torch(static, liquidity)
            prepared["b"] = prepared["b"]+field_shift
            boundary = prepared["b"]
        else:
            parameters = physical(liquidity)
            prepared = old._model(parameters) if variant == "original_quadrature" else vector.prepare(parameters, 32)
            boundary = torch.log(prepared[0]/base_boundary)
        margin = coordinate-boundary if absolute else coordinate
        # The common experiment domain is narrower than the field's negative-side API.
        old._require(torch.isfinite(margin) & (margin >= point["margin_interval"][0])
                     & (margin <= point["margin_interval"][1]), "common cloud margin profile")
        if variant == "liquidity_field":
            values = field.channels_torch(prepared, margin)
        else:
            values = old._channels(prepared, margin) if variant == "original_quadrature" else vector.channels(prepared, margin)
            values = torch.stack((boundary, values[..., 2], values[..., 3]), -1)
        return values, margin

    coordinates = np.column_stack((rng.uniform(*point["liquidity_interval"], point["random_points"]),
                                   rng.uniform(*point["margin_interval"], point["random_points"])))
    extra = np.asarray(list(itertools.product(point["additional_liquidities"], point["additional_margins"])))
    coordinates = np.concatenate((coordinates, extra))
    arrays["point_inputs_ell_x"] = coordinates
    points_gpu = torch.tensor(coordinates, device=device, dtype=torch.float64)
    for variant in variants:
        time_left()
        leaf = points_gpu.detach().clone().requires_grad_(True)
        values, _ = evaluate(variant, leaf[:, 0], leaf[:, 1])
        jacobian = torch.stack([torch.autograd.grad(values[:, k].sum(), leaf, retain_graph=k < 2)[0]
                                for k in range(3)], -2)
        arrays[variant+"_point_values"] = values.detach().cpu().numpy()
        arrays[variant+"_point_jacobian"] = jacobian.detach().cpu().numpy()
        check(variant+"_point_finite", bool(torch.isfinite(values).all() & torch.isfinite(jacobian).all()))
        del leaf, values, jacobian
    for variant in variants[1:]:
        ref_v, ref_j = arrays[variants[0]+"_point_values"], arrays[variants[0]+"_point_jacobian"]
        error = np.abs(arrays[variant+"_point_values"]-ref_v).max(axis=0)
        jac_error = (np.abs(arrays[variant+"_point_jacobian"]-ref_j)/(1+np.abs(ref_j))).max(axis=0)
        check(variant+"_point_values", np.max(error) <= point["max_value_absolute_error"],
              max_absolute_by_output=error.tolist(), limit=point["max_value_absolute_error"])
        check(variant+"_point_jacobian", np.max(jac_error) <= point["max_jacobian_scaled_error"],
              max_scaled_by_output_input=jac_error.tolist(), limit=point["max_jacobian_scaled_error"])
    report["point_scope"] = {"points": len(coordinates), "outputs_per_point": 3, "inputs_per_point": 2,
        "jacobian_entries_per_variant": int(len(coordinates)*6), "scaled_error": "abs(candidate-reference)/(1+abs(reference))"}

    relative_initial = np.asarray(graph["relative_initial"])+rng.uniform(-1, 1, (graph["batch"], 6))*np.asarray(graph["initial_uniform_halfwidth"])
    initial = torch.tensor(relative_initial, device=device, dtype=torch.float64).reshape(-1, 2, 3)
    theta_base = center.new_tensor(graph["theta"])
    with torch.no_grad():
        liquidity = center[6]+theta_base[2]*torch.tanh(initial[..., 2])
        model = old._model(physical(liquidity))
        reference_b = torch.log(model[0]/base_boundary)
        initial = torch.stack((initial[..., 0]+reference_b, initial[..., 1], initial[..., 2]), -1).detach()
    arrays["relative_initial"] = relative_initial
    arrays["absolute_initial"] = initial.cpu().numpy().reshape(-1, 6)
    arrays["theta"] = np.asarray(graph["theta"], dtype=np.float64)
    target, weights = center.new_tensor(graph["terminal_target"]), center.new_tensor(graph["terminal_weights"])

    def run_graph(variant, backward, capture=False):
        with torch.enable_grad() if backward else torch.no_grad():
            theta = theta_base.detach().clone().requires_grad_(backward)
            start = initial.detach().clone().requires_grad_(backward)
            state = start
            path, stage_states, stage_values, stage_margins, stage_ell = [state.detach()], [], [], [], []

            def rhs(current):
                liquidity = center[6]+theta[2]*torch.tanh(current[..., 2])
                values, margin = evaluate(variant, liquidity, current[..., 0], absolute=True)
                b, call, risk = values.unbind(-1)
                drive = torch.stack((torch.zeros_like(b[:, 0]), theta[0]*b[:, 0]/.001), -1)
                da = -(1+.25*call/(1+call))*(margin-.05)-1.62*risk+current[..., 1]+drive
                dh = .03*(1.62*risk-current[..., 1])
                dz = theta[1]*(2*margin-current[..., 2])
                if capture:
                    stage_states.append(current.detach())
                    stage_values.append(values.detach())
                    stage_margins.append(margin.detach())
                    stage_ell.append(liquidity.detach())
                return torch.stack((da, dh, dz), -1)

            for _ in range(graph["steps"]):
                dt = graph["dt"]
                k1 = rhs(state)
                k2 = rhs(state+dt*k1/2)
                k3 = rhs(state+dt*k2/2)
                k4 = rhs(state+dt*k3)
                state = state+dt*(k1+2*k2+2*k3+k4)/6
                if capture:
                    path.append(state.detach())
            loss = (.5*((state.reshape(-1, 6)-target).square()*weights).sum(-1)).mean()
            result = {"loss": loss.detach()}
            if backward:
                theta_gradient, initial_gradient = torch.autograd.grad(loss, (theta, start))
                result.update(theta_gradient=theta_gradient.detach(), initial_gradient=initial_gradient.detach().reshape(-1, 6))
            if capture:
                with torch.no_grad():
                    terminal_ell = center[6]+theta[2]*torch.tanh(state[..., 2])
                    terminal_values, terminal_margin = evaluate(variant, terminal_ell, state[..., 0], absolute=True)
                result.update(trajectory=torch.stack(path).reshape(graph["steps"]+1, -1, 6),
                    stage_states=torch.stack(stage_states).reshape(graph["steps"], 4, -1, 6),
                    stage_values=torch.stack(stage_values).reshape(graph["steps"], 4, graph["batch"], 2, 3),
                    stage_margins=torch.stack(stage_margins).reshape(graph["steps"], 4, -1, 2),
                    stage_liquidity=torch.stack(stage_ell).reshape(graph["steps"], 4, -1, 2),
                    terminal_values=terminal_values, terminal_margins=terminal_margin, terminal_liquidity=terminal_ell)
            return result

    report["graph_observations"] = {}
    for variant in variants:
        time_left()
        result = run_graph(variant, True, capture=True)
        data = {key: value.detach().cpu().numpy() for key, value in result.items()}
        arrays.update({variant+"_"+key: value for key, value in data.items()})
        boundary_change = np.abs(data["terminal_values"][..., 0]-data["stage_values"][0, 0, ..., 0])
        check(variant+"_graph_finite", all(np.isfinite(value).all() for value in data.values()))
        check(variant+"_dynamic_boundary", boundary_change.max() >= graph["required_minimum_boundary_change"],
              statistic="maximum absolute terminal-minus-initial b over batch and cells", maximum=float(boundary_change.max()),
              minimum_over_batch_cells=float(boundary_change.min()), limit=graph["required_minimum_boundary_change"])
        report["graph_observations"][variant] = {"loss": float(data["loss"]),
            "margin_range_at_all_rk4_stages": [float(data["stage_margins"].min()), float(data["stage_margins"].max())],
            "liquidity_range_at_all_rk4_stages": [float(data["stage_liquidity"].min()), float(data["stage_liquidity"].max())],
            "theta_gradients": data["theta_gradient"].tolist(), "initial_gradient_count": int(data["initial_gradient"].size),
            "preparations_per_graph": graph["steps"]*4, "one_preparation_covers_both_cells": True,
            "extra_terminal_observation_outside_timing": True}
        del result, data
    for variant in variants[1:]:
        trajectory_error = float(np.max(np.abs(arrays[variant+"_trajectory"]-arrays[variants[0]+"_trajectory"])))
        check(variant+"_trajectory", trajectory_error <= graph["max_trajectory_absolute_error"],
              max_absolute_error=trajectory_error, limit=graph["max_trajectory_absolute_error"],
              loss_absolute_difference=float(abs(arrays[variant+"_loss"]-arrays[variants[0]+"_loss"])),
              separate_loss_error_budget_in_protocol=False)
        for key in ("theta_gradient", "initial_gradient"):
            reference = arrays[variants[0]+"_"+key]
            error = float(np.max(np.abs(arrays[variant+"_"+key]-reference)/(1+np.abs(reference))))
            check(variant+"_"+key, error <= graph["max_theta_or_initial_gradient_scaled_error"],
                  max_scaled_error=error, limit=graph["max_theta_or_initial_gradient_scaled_error"])
    report["scientific_checks_passed"] = all(item["passed"] for item in report["checks"])
    if not report["scientific_checks_passed"]:
        report["timing_skipped"] = "one or more frozen scientific checks failed"
        return

    report["timing_samples"] = []
    permutations = list(itertools.permutations(variants))
    if len(permutations) != timing["repetitions_per_variant"]:
        raise ValueError("timing permutation count differs from protocol")
    for mode in timing["modes"]:
        backward = mode == "forward_and_backward"
        for _ in range(timing["warmups_per_variant"]):
            for variant in variants:
                time_left()
                run_graph(variant, backward)
                torch.cuda.synchronize(device)
        for round_index, order in enumerate(permutations):
            for position, variant in enumerate(order):
                time_left()
                torch.cuda.synchronize(device)
                before = torch.cuda.memory_allocated(device)
                torch.cuda.reset_peak_memory_stats(device)
                t0 = time.perf_counter()
                result = run_graph(variant, backward)
                torch.cuda.synchronize(device)
                elapsed = time.perf_counter()-t0
                report["timing_samples"].append({"mode": mode, "round": round_index, "position": position,
                    "variant": variant, "seconds": elapsed, "allocated_before_bytes": before,
                    "peak_allocated_bytes": torch.cuda.max_memory_allocated(device),
                    "peak_increment_bytes": torch.cuda.max_memory_allocated(device)-before,
                    "peak_reserved_bytes": torch.cuda.max_memory_reserved(device)})
                del result
    report["timing_summary"] = {}
    for mode in timing["modes"]:
        summary = {}
        for variant in variants:
            values = [row["seconds"] for row in report["timing_samples"] if row["mode"] == mode and row["variant"] == variant]
            summary[variant] = {"samples": len(values), "median_seconds": float(np.median(values)),
                                "min_seconds": min(values), "max_seconds": max(values)}
        for variant in variants:
            summary[variant]["original_over_variant_median_ratio"] = summary[variants[0]]["median_seconds"]/summary[variant]["median_seconds"]
        report["timing_summary"][mode] = summary
    report["timing_completed"] = True
    report["passed"] = True


def json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path.cwd())
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if any((args.output_dir/name).exists() for name in (OUTPUT, ARRAYS, BUNDLE)):
        raise FileExistsError("fresh scientific output filenames required")
    report = {"schema": "hcsn-adaptive-field-cloud-result-v1", "passed": False,
        "scientific_checks_passed": False, "timing_completed": False, "checks": [],
        "scope": {"finite_cuda_qualification": True, "seven_financial_coordinates_frozen": True,
            "gradient_coordinates": "3 shared theta and 768 independent absolute initial coordinates",
            "optimizer_updates": 0, "fp32_qualified": False, "uniform_financial_error_proof": False,
            "cycle_proof": False, "energy_or_large_model_speedup_claim": False, "speed_is_acceptance_gate": False}}
    arrays = {}
    started = time.monotonic()
    try:
        qualify(report, arrays)
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report["elapsed_seconds"] = time.monotonic()-started
    import numpy as np
    with (args.output_dir/ARRAYS).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    raw = (args.output_dir/ARRAYS).read_bytes()
    report["raw_arrays"] = {"file": ARRAYS, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "entries": {key: {"shape": list(value.shape), "dtype": str(value.dtype)} for key, value in arrays.items()}}
    with (args.output_dir/OUTPUT).open("x", encoding="utf-8") as stream:
        json.dump(json_safe(report), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    with zipfile.ZipFile(args.output_dir/BUNDLE, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in (OUTPUT, ARRAYS):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, (args.output_dir/name).read_bytes())
    print(json.dumps({"passed": report["passed"], "scientific_checks_passed": report["scientific_checks_passed"],
        "artifact": BUNDLE, "artifact_sha256": hashlib.sha256((args.output_dir/BUNDLE).read_bytes()).hexdigest(),
        "result_sha256": hashlib.sha256((args.output_dir/OUTPUT).read_bytes()).hexdigest()}))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
