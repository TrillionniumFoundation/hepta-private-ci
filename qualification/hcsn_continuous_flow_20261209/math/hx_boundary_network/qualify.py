"""Registered first execution of the 26-parameter Torch boundary network."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
JOURNAL = {"stage": "not_started"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_json(value):
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


def run(expected_sha):
    JOURNAL.update(stage="verify_sources", began=time.monotonic())
    manifest_path = HERE/"SOURCE_MANIFEST.json"
    if digest(manifest_path) != expected_sha:
        raise RuntimeError("Manifest identity mismatch before numerical/model imports")
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest["source_sha256"].items():
        if digest(ROOT/name) != expected:
            raise RuntimeError("Frozen dependency changed: "+name)
    JOURNAL["source_sha256"] = manifest["source_sha256"]
    JOURNAL["stage"] = "import_modules"
    sys.path.insert(0, str(ROOT))
    import mpmath as mp
    import numpy as np
    import scipy
    import torch
    from hx_boundary_network.model import (
        BoundaryNetwork, FeedbackBlock, BoundaryNetworkDomainError,
        boundary_message, build_blocks,
    )
    from hx_boundary_network.oracle import FeedbackOracle

    torch.set_num_threads(1)
    mp.mp.dps = 80
    roster = json.loads((HERE/"cases.json").read_text())
    checks, block_rows, gradient_rows, refusals = [], [], [], []
    JOURNAL.update(checks=checks, block_rows=block_rows, gradient_rows=gradient_rows,
                   rejection_checks=refusals)
    gates = {
        "network_gradient": (2e-6, 2e-4, 1e-6, False),
        "threshold": (1e-10, None, None, True),
        "block_value": (3e-8, 3e-6, 1e-7, False),
        "block_gradient": (2e-8, 2e-6, 1e-8, False),
    }

    def check(label, actual, reference, gate, identity):
        limit, relative_limit, floor, absolute_gate = gates[gate]
        a, ref = mp.mpf(actual), mp.mpf(reference)
        absolute = abs(a-ref)
        normalized = absolute/(1+abs(ref))
        relative = None if ref == 0 else absolute/abs(ref)
        extra = relative_limit is not None and abs(ref) >= floor
        passed = bool(mp.isfinite(a) and mp.isfinite(ref)
                      and (absolute if absolute_gate else normalized) <= limit
                      and (not extra or relative <= relative_limit))
        checks.append({
            "label": label, "identity": identity, "gate": gate,
            "actual": float(a), "reference_80digit": mp.nstr(ref, 78),
            "absolute_error": float(absolute), "normalized_error": float(normalized),
            "relative_error": None if relative is None else float(relative),
            "absolute_gate": absolute_gate, "primary_limit": limit,
            "relative_limit": relative_limit, "relative_gate_applied": bool(extra),
            "passed": passed,
        })
        return len(checks)-1

    JOURNAL["stage"] = "construct_network"
    blocks = build_blocks(roster)
    JOURNAL["live_block_traces"] = {b.name: b.traces for b in blocks}
    JOURNAL["live_failed_solve_attempts"] = {b.name: b.failed_solve_attempts for b in blocks}
    model = BoundaryNetwork(blocks, roster)
    named_parameters = list(model.named_parameters())
    parameters = [p for _, p in named_parameters]
    parameter_count = sum(p.numel() for p in parameters)
    initial_parameters = {name: p.detach().numpy().tolist() for name, p in named_parameters}
    inputs = torch.tensor(roster["inputs"], dtype=torch.float64)
    coordinates = []
    parameter_slots = []
    for name, p in named_parameters:
        for index in range(p.numel()):
            parameter_slots.append((p, index))
            coordinates.append(name+"["+str(index)+"]")
    coordinates.extend("input["+str(index)+"]" for index in range(inputs.numel()))

    def autograd_jacobian(omit_denominator=False):
        x = inputs.detach().clone().requires_grad_(True)
        y = model(x, omit_denominator=omit_denominator)
        rows = []
        for index in range(y.numel()):
            grads = torch.autograd.grad(
                y.reshape(-1)[index], parameters+[x],
                retain_graph=index+1 < y.numel(), allow_unused=False)
            rows.append(np.concatenate([g.detach().numpy().reshape(-1) for g in grads]))
        return y.detach().numpy(), np.stack(rows)

    JOURNAL["stage"] = "full_first_order_backward"
    output, analytic = autograd_jacobian()
    JOURNAL.update(initial_parameters=initial_parameters, base_output=output.tolist(),
                   full_autograd_jacobian=analytic.tolist(), coordinates=coordinates)
    finite_jacobians = {}
    finite_progress = []
    JOURNAL["finite_difference_progress"] = finite_progress
    for base_step in roster["finite_difference_base_steps"]:
        JOURNAL.update(stage="network_finite_difference", base_step=base_step)
        finite = np.zeros_like(analytic)
        progress = {"base_step": base_step, "completed_columns": [], "completed": False}
        finite_progress.append(progress)
        for column, (p, flat_index) in enumerate(parameter_slots):
            original = float(p.detach().reshape(-1)[flat_index])
            step = base_step*max(1., abs(original))
            active = {"column": column, "coordinate": coordinates[column],
                      "original": original, "scaled_step": step, "phase": "plus"}
            JOURNAL["active_fd_perturbation"] = active
            try:
                with torch.no_grad():
                    p.reshape(-1)[flat_index] = original+step
                    plus = model(inputs).numpy().reshape(-1)
                    active.update(plus=plus.tolist(), phase="minus")
                    p.reshape(-1)[flat_index] = original-step
                    minus = model(inputs).numpy().reshape(-1)
            finally:
                with torch.no_grad():
                    p.reshape(-1)[flat_index] = original
            finite[:, column] = (plus-minus)/(2*step)
            active.update(minus=minus.tolist(), derivative=finite[:, column].tolist(), phase="completed")
            progress["completed_columns"].append(dict(active))
        for index in range(inputs.numel()):
            original = float(inputs.reshape(-1)[index])
            step = base_step*max(1., abs(original))
            column = parameter_count+index
            active = {"column": column, "coordinate": coordinates[column],
                      "original": original, "scaled_step": step, "phase": "plus"}
            JOURNAL["active_fd_perturbation"] = active
            plus_input, minus_input = inputs.clone(), inputs.clone()
            plus_input.reshape(-1)[index] += step
            minus_input.reshape(-1)[index] -= step
            with torch.no_grad():
                plus = model(plus_input).numpy().reshape(-1)
                active.update(plus=plus.tolist(), phase="minus")
                minus = model(minus_input).numpy().reshape(-1)
            finite[:, parameter_count+index] = (plus-minus)/(2*step)
            active.update(minus=minus.tolist(), derivative=finite[:, column].tolist(), phase="completed")
            progress["completed_columns"].append(dict(active))
        finite_jacobians[base_step] = finite
        progress.update(completed=True, matrix=finite.tolist())
        for output_index in range(analytic.shape[0]):
            for column, coordinate in enumerate(coordinates):
                identity = {"output_index": output_index, "coordinate": coordinate,
                            "base_step": base_step}
                index = check("full first-order network Jacobian",
                              analytic[output_index, column], finite[output_index, column],
                              "network_gradient", identity)
                gradient_rows.append({**identity, "check": index})
        print("completed network FD step %.1e; elapsed %.3fs" %
              (base_step, time.monotonic()-JOURNAL["began"]), flush=True)

    JOURNAL["stage"] = "independent_block_oracles"
    omitted_block_controls = []
    high_precision_bounds = []
    for block_index, block in enumerate(blocks):
        oracle = FeedbackOracle(block)
        ge_tensor, gn_tensor = model.gains(block_index)
        ge, gn = float(ge_tensor.detach()), float(gn_tensor.detach())
        bounds = oracle.bounds(mp.mpf(ge), mp.mpf(gn))
        high_precision_bounds.append({
            "block": block.name,
            "values_80digit": {k: mp.nstr(v, 78) for k, v in bounds.items()},
            "q_below_point_four": bool(bounds["q_bound"] < mp.mpf(".4")),
        })
        for offset in roster["oracle_logit_offsets"]:
            z = float(block.center+offset)
            identity = {"block": block.name, "center_offset": offset}
            z_tensor = torch.tensor(z, dtype=torch.float64, requires_grad=True)
            e_tensor = torch.tensor(ge, dtype=torch.float64, requires_grad=True)
            n_tensor = torch.tensor(gn, dtype=torch.float64, requires_grad=True)
            message = boundary_message(z_tensor, e_tensor, n_tensor, block)
            gradients = torch.autograd.grad(message, (z_tensor, e_tensor, n_tensor))
            actual = block.solve(z, ge, gn)
            reference = oracle.solve(mp.mpf(z), mp.mpf(ge), mp.mpf(gn))
            row_checks = [check("block threshold", actual["threshold"],
                                reference["threshold"], "threshold", identity)]
            for field in ("cost", "value", "risk", "message"):
                row_checks.append(check("block "+field, actual[field], reference[field],
                                        "block_value", identity))
            derivative_rows = []
            for coordinate, name in enumerate(("z", "g_E", "g_N")):
                derivative, step = oracle.derivative(mp.mpf(z), mp.mpf(ge), mp.mpf(gn), coordinate)
                row_checks.append(check("block message derivative "+name,
                    float(gradients[coordinate]), derivative, "block_gradient", identity))
                derivative_rows.append({"coordinate": name, "step_80digit": mp.nstr(step, 30),
                                        "reference_80digit": mp.nstr(derivative, 78)})
                if coordinate == 0:
                    wrong = actual["wrong_message_z_omitting_denominator"]
                    relative = abs(mp.mpf(wrong)-derivative)/abs(derivative)
                    omitted_block_controls.append({
                        **identity, "wrong_derivative": wrong,
                        "reference_80digit": mp.nstr(derivative, 78),
                        "relative_separation": float(relative),
                    })
            block_rows.append({**identity, "z": z, "g_E": ge, "g_N": gn,
                               "actual": actual, "checks": row_checks,
                               "oracle_derivatives": derivative_rows})
        print("completed independent block "+block.name+"; elapsed %.3fs" %
              (time.monotonic()-JOURNAL["began"]), flush=True)

    JOURNAL["stage"] = "negative_controls"
    wrong_output, wrong_jacobian = autograd_jacobian(omit_denominator=True)
    middle = roster["finite_difference_base_steps"][1]
    fd_reference = finite_jacobians[middle]
    wrong_errors = np.abs(wrong_jacobian-fd_reference)/(1+np.abs(fd_reference))
    with torch.no_grad():
        disabled_output = model(inputs, disable_feedback=True).numpy()
    disabled_errors = np.abs(disabled_output-output)/(1+np.abs(output))
    negative_controls = {
        "omitted_implicit_denominator": {
            "forward_identical": bool(np.array_equal(wrong_output, output)),
            "wrong_jacobian": wrong_jacobian.tolist(),
            "reference_step": middle,
            "normalized_discrepancies": wrong_errors.tolist(),
            "maximum_normalized_discrepancy": float(wrong_errors.max()),
            "required_above": 1e-4,
            "independent_block_rows": omitted_block_controls,
            "maximum_block_relative_discrepancy":
                max(r["relative_separation"] for r in omitted_block_controls),
            "block_required_above": 1e-3,
        },
        "disabled_feedback": {
            "output": disabled_output.tolist(),
            "normalized_discrepancies": disabled_errors.tolist(),
            "maximum_normalized_discrepancy": float(disabled_errors.max()),
            "required_above": 1e-4,
        },
    }
    negative_passed = (
        negative_controls["omitted_implicit_denominator"]["forward_identical"]
        and wrong_errors.max() > 1e-4
        and max(r["relative_separation"] for r in omitted_block_controls) > 1e-3
        and disabled_errors.max() > 1e-4
    )
    JOURNAL["negative_controls"] = negative_controls

    JOURNAL["stage"] = "domain_and_autograd_refusals"
    block = blocks[0]
    ge, gn = model.gains(0)
    g_e, g_n = ge.detach(), gn.detach()
    scalar = torch.tensor(block.center, dtype=torch.float64)
    def double_backward():
        z = scalar.clone().requires_grad_(True)
        value = boundary_message(z, g_e, g_n, block)
        first = torch.autograd.grad(value, z, create_graph=True)[0]
        return torch.autograd.grad(first, z)

    operations = [
        ("float32", lambda: boundary_message(scalar.float(), g_e, g_n, block), BoundaryNetworkDomainError),
        ("non_CPU_meta", lambda: boundary_message(torch.empty((), device="meta", dtype=torch.float64),
                                                  g_e, g_n, block), BoundaryNetworkDomainError),
        ("nonfinite_input", lambda: boundary_message(torch.tensor(float("nan"), dtype=torch.float64),
                                                    g_e, g_n, block), BoundaryNetworkDomainError),
        ("negative_gain", lambda: boundary_message(scalar, torch.tensor(-1., dtype=torch.float64),
                                                  g_n, block), BoundaryNetworkDomainError),
        ("over_budget_gain", lambda: boundary_message(
            scalar, torch.tensor(.5/(block.kappa_lip*block.n_max), dtype=torch.float64),
            torch.tensor(0., dtype=torch.float64), block), BoundaryNetworkDomainError),
        ("observation_at_window", lambda: FeedbackBlock(
            "invalid", block.cell, observation=block.c_max,
            window_fraction=roster["window_span_fraction"], gain_budget=.4,
            initial_raw=roster["initial_raw_gains"]), BoundaryNetworkDomainError),
        ("saturated_argument", lambda: block.solve(100., 0., 0.), BoundaryNetworkDomainError),
        ("double_backward", double_backward, RuntimeError),
    ]
    for label, operation, expected_type in operations:
        try:
            operation()
            refusals.append({"label": label, "passed": False, "reason": "unsupported operation accepted"})
        except expected_type as exc:
            refusals.append({"label": label, "passed": True, "reason": str(exc),
                             "exception_type": type(exc).__name__})
        except Exception as exc:
            refusals.append({"label": label, "passed": False,
                             "reason": "unexpected "+type(exc).__name__+": "+str(exc)})

    JOURNAL["stage"] = "audit_all_solved_traces"
    traces = []
    for block in blocks:
        for row in block.traces:
            invariant = {
                "root_strict_window": block.c_min < row["threshold"] < block.c_max,
                "cost_strict_window": block.k_low < row["cost"] < block.k_high,
                "active_margin": row["active_gap"] >= block.x-block.c_max > 0,
                "q_lower_bound": row["q_derivative"] >= block.q_min*(1-1e-10),
                "gain_budget": row["q_bound"] <= .4+1e-12,
                "actual_gain_slope": abs(row["g_k"]) <= row["q_bound"]+1e-10,
                "implicit_denominator": row["implicit_denominator"] >= 1-row["q_bound"]-1e-10,
                "feedback_residual": row["feedback_residual_normalized"] <= 1e-10,
                "sigmoid_argument": abs(row["argument"]) <= 30,
            }
            traces.append({**row, "invariant_checks": invariant,
                           "invariants_passed": all(invariant.values())})
    JOURNAL["all_solved_block_traces"] = traces

    failed_checks = [i for i, r in enumerate(checks) if not r["passed"]]
    shape_passed = (parameter_count == roster["expected_trainable_parameter_count"]
                    and analytic.shape == (8, 34)
                    and len(gradient_rows) == roster["expected_network_gradient_checks"]
                    and len(block_rows) == 12)
    result = {
        "schema": "hepta.hcsn.hx-boundary-network.qualification.v1",
        "expected_manifest_sha256": expected_sha,
        "source_sha256": manifest["source_sha256"],
        "scope": "first-order CPU float64 stationary feedback; frozen financial/a/tau/x",
        "versions": {"python": sys.version, "torch": torch.__version__,
                     "torch_cuda_build": torch.version.cuda, "torch_module_path": torch.__file__,
                     "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__},
        "torch_num_threads": torch.get_num_threads(),
        "trainable_parameter_count": parameter_count,
        "trainable_parameter_shapes": {name: list(p.shape) for name, p in named_parameters},
        "initial_parameters": initial_parameters,
        "coordinates": coordinates, "inputs": roster["inputs"],
        "output": output.tolist(), "full_autograd_jacobian": analytic.tolist(),
        "finite_difference_jacobians": {str(k): v.tolist() for k, v in finite_jacobians.items()},
        "finite_difference_progress": finite_progress,
        "network_gradient_rows": gradient_rows,
        "block_bounds": [b.bounds() for b in blocks],
        "independent_high_precision_bounds": high_precision_bounds,
        "independent_block_rows": block_rows,
        "checks": checks, "failed_check_indices": failed_checks,
        "all_solved_block_traces": traces,
        "failed_solve_attempts": {b.name: b.failed_solve_attempts for b in blocks},
        "negative_controls": negative_controls, "rejection_checks": refusals,
        "wall_seconds": time.monotonic()-JOURNAL["began"],
        "higher_order_autograd_supported": False,
        "financial_or_population_gradients_qualified": False,
        "dataset_quality_or_training_speed_claim": False,
    }
    result["passed"] = bool(
        shape_passed and not failed_checks and negative_passed
        and all(r["passed"] for r in refusals)
        and all(r["q_below_point_four"] for r in high_precision_bounds)
        and all(r["invariants_passed"] for r in traces)
        and not any(b.failed_solve_attempts for b in blocks)
    )
    result["summary"] = {
        "passed": result["passed"], "parameter_count": parameter_count,
        "jacobian_shape": list(analytic.shape), "network_gradient_comparisons": len(gradient_rows),
        "independent_block_cases": len(block_rows), "numeric_checks": len(checks),
        "failed_numeric_checks": len(failed_checks),
        "solved_block_trace_count": len(traces),
        "trace_invariant_checks": sum(len(r["invariant_checks"]) for r in traces),
        "trace_invariant_failures": sum(not v for r in traces for v in r["invariant_checks"].values()),
        "rejections_passed": sum(r["passed"] for r in refusals), "rejections": len(refusals),
        "maximum_normalized_error_by_gate": {
            gate: max((r["normalized_error"] for r in checks if r["gate"] == gate), default=0)
            for gate in gates},
        "maximum_gated_relative_error_by_gate": {
            gate: max((r["relative_error"] for r in checks
                       if r["gate"] == gate and r["relative_gate_applied"]), default=0)
            for gate in gates},
        "maximum_feedback_residual": max(r["feedback_residual_normalized"] for r in traces),
        "maximum_q_bound": max(r["q_bound"] for r in traces),
        "maximum_actual_abs_g_k": max(abs(r["g_k"]) for r in traces),
        "minimum_implicit_denominator": min(r["implicit_denominator"] for r in traces),
        "negative_control_network_gradient_gap": float(wrong_errors.max()),
        "negative_control_block_relative_gap": max(r["relative_separation"] for r in omitted_block_controls),
        "negative_control_disabled_feedback_output_gap": float(disabled_errors.max()),
        "wall_seconds": result["wall_seconds"],
    }
    JOURNAL["stage"] = "completed"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-manifest-sha", required=True)
    parser.add_argument("--out", type=Path, default=HERE/"result_v1.json")
    args = parser.parse_args()
    summary_path = args.out.with_name(args.out.stem+"_summary.json")
    if args.out.exists() or summary_path.exists():
        raise FileExistsError("Create-only qualification result already exists")
    try:
        result = run(args.expected_manifest_sha)
    except Exception as exc:
        result = {
            "schema": "hepta.hcsn.hx-boundary-network.qualification.v1",
            "passed": False, "expected_manifest_sha256": args.expected_manifest_sha,
            "fatal_failure": {"stage": JOURNAL["stage"], "type": type(exc).__name__,
                              "message": str(exc), "traceback": traceback.format_exc()},
            "partial_journal": JOURNAL,
            "summary": {"passed": False, "fatal_stage": JOURNAL["stage"],
                        "fatal_type": type(exc).__name__, "fatal_message": str(exc),
                        "wall_seconds": time.monotonic()-JOURNAL.get("began", time.monotonic())},
        }
    result = safe_json(result)
    with args.out.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    summary = {**result["summary"], "result_sha256": digest(args.out),
               "manifest_sha256": args.expected_manifest_sha}
    with summary_path.open("x") as handle:
        json.dump(summary, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(summary, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()

