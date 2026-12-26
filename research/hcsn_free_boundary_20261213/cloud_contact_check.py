"""CUDA-only diagnostic for the pinned Dec12 dual-contact Hermite table.

Run:
  python -B cloud_contact_check.py --reference cloud_contact_reference.npz \
    --output cloud_contact_result.json --expected-reference-sha256 SHA256

This is a forward/first-order-BP precision check, not a network-quality or
speed benchmark. The optional 80-step default fit uses a synthetic teacher
fixture only. --teacher-steps 0 disables it. No CPU fallback is admitted.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import time

SOURCE_COMMIT = "1936e7e39c4f7ad82e2cb064086b5a04b290747d"
LIMITS = {
    "float32": {"forward_abs": 1e-5, "derivative_abs": 2e-4},
    "float64": {"forward_abs": 2e-8, "derivative_abs": 2e-6},
}
GPU_BUDGET_SECONDS = 55.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-reference-sha256")
    parser.add_argument("--teacher-steps", type=int, choices=(0, 60, 80, 100, 120), default=80)
    args = parser.parse_args()
    started = time.perf_counter()
    receipt = {
        "schema": "hepta.cloud_contact_check.v1", "status": "FAIL", "cuda_executed": False,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reference_path": str(args.reference), "source_commit_required": SOURCE_COMMIT,
        "limits_fixed_before_execution": LIMITS, "gpu_budget_seconds": GPU_BUDGET_SECONDS,
        "scope": "Fixed-parameter C1 Hermite channels K,R and d/dx; not the implicit recurrent model.",
        "no_speed_generalization_or_energy_claim": True,
        "memory_scope": "PyTorch allocator bytes, not board power or whole-machine peak memory.",
    }
    try:
        import numpy as np

        raw = args.reference.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        receipt["reference_sha256"] = digest
        if args.expected_reference_sha256 and digest != args.expected_reference_sha256.lower():
            raise RuntimeError("Reference SHA256 mismatch")
        with np.load(args.reference, allow_pickle=False) as z:
            meta = json.loads(str(z["metadata"].item()))
            data = {key: z[key] for key in ("table", "x", "group", "exact64", "exact32",
                                           "teacher_features", "teacher_theta", "teacher_values")}
        if meta["schema"] != "hepta.cloud_contact_reference.v1" or meta["source_commit"] != SOURCE_COMMIT:
            raise RuntimeError("Wrong reference schema or source commit")
        if meta["limits_fixed_before_gpu_execution"] != LIMITS or meta["scale"] != 256:
            raise RuntimeError("Reference altered the fixed diagnostic contract")
        table, x = data["table"], data["x"]
        if table.shape != (4096, 8) or table.dtype != np.dtype("<f8"):
            raise RuntimeError("Wrong table shape/dtype")
        if hashlib.sha256(table.tobytes()).hexdigest() != meta["table_sha256"]:
            raise RuntimeError("Table SHA256 mismatch")
        if x.ndim != 1 or np.max(np.abs(x)) >= 8 or data["group"].shape != x.shape:
            raise RuntimeError("Invalid sample coordinates")
        if any(not np.isfinite(a).all() for a in data.values()):
            raise RuntimeError("Nonfinite fixture data")
        if any(data[key].shape != (len(x), 4) for key in ("exact64", "exact32")):
            raise RuntimeError("Wrong reference shape")
        receipt["reference_metadata"] = meta
        import torch

        receipt["torch_version"] = str(torch.__version__)
        receipt["cuda_runtime_version"] = torch.version.cuda
        receipt["cuda_available"] = bool(torch.cuda.is_available())
        if not receipt["cuda_available"]:
            raise RuntimeError("CUDA_REQUIRED: CPU execution cannot pass this diagnostic")
        device = torch.device("cuda:0")
        torch.cuda.set_device(device)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.cuda.synchronize(device)
        props = torch.cuda.get_device_properties(device)
        receipt["device"] = {
            "name": torch.cuda.get_device_name(device), "index": 0,
            "compute_capability": list(torch.cuda.get_device_capability(device)),
            "total_memory_bytes": int(props.total_memory),
            "multiprocessor_count": int(props.multi_processor_count),
        }
        receipt["tf32_enabled"] = False
        receipt["cuda_context_initialized"] = True
        receipt["cuda_forward_backward_completed_dtypes"] = []
        gpu_started = time.perf_counter()

        def budget():
            if time.perf_counter() - gpu_started > GPU_BUDGET_SECONDS:
                raise RuntimeError("GPU_DIAGNOSTIC_TIME_BUDGET_EXCEEDED")

        def channels(v, coefficients):
            # Integer selection is piecewise constant. Shared Hermite knot values
            # and slopes give a C1 interpolant; no step surrogate is introduced.
            z = (v + 8.0) * 256.0
            index = torch.floor(z).to(torch.long)
            d = z - index.to(v.dtype)
            a, b, c, e, f, g, h, j = coefficients[index].unbind(dim=-1)
            return torch.stack((a+d*(b+d*(c+d*e)), f+d*(g+d*(h+d*j))), dim=-1)

        def measure(callback):
            budget()
            torch.cuda.synchronize(device)
            torch.cuda.reset_peak_memory_stats(device)
            base = torch.cuda.memory_allocated(device)
            start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
            wall = time.perf_counter()
            start.record()
            answer = callback()
            end.record()
            torch.cuda.synchronize(device)
            answer["synchronized_wall_seconds"] = time.perf_counter() - wall
            answer["cuda_event_ms"] = float(start.elapsed_time(end))
            answer["memory_baseline_allocated_bytes"] = int(base)
            answer["peak_allocated_bytes"] = int(torch.cuda.max_memory_allocated(device))
            answer["peak_reserved_bytes"] = int(torch.cuda.max_memory_reserved(device))
            answer["timing_scope"] = "Diagnostic phase, including transfers, Python launch and checks; not a throughput benchmark."
            budget()
            return answer

        def precision(name):
            dtype = getattr(torch, name)
            coefficients = torch.as_tensor(table, dtype=dtype, device=device)
            v = torch.tensor(x, dtype=dtype, device=device, requires_grad=True)
            y = channels(v, coefficients)
            dk = torch.autograd.grad(y[:, 0].sum(), v, retain_graph=True)[0]
            dr = torch.autograd.grad(y[:, 1].sum(), v)[0]
            actual = torch.cat((y.detach(), torch.stack((dk, dr), dim=-1)), dim=-1)
            if not bool(torch.isfinite(actual).all().item()):
                raise RuntimeError(name + " nonfinite forward/first-order gradient")
            receipt["cuda_executed"] = True
            receipt["cuda_forward_backward_completed_dtypes"].append(name)
            got = actual.detach().cpu().double().numpy()
            want = data["exact32" if name == "float32" else "exact64"]
            error = np.abs(got-want)
            maximum = error.max(axis=0)
            worst = error.argmax(axis=0)
            groups = {
                label: error[data["group"] == i].max(axis=0).tolist()
                for i, label in enumerate(meta["group_names"])
            }
            cast_x = x.astype(np.float32).astype(np.float64) if name == "float32" else x
            return {
                "dtype": name, "samples": len(x), "finite_forward_and_gradients": True,
                "max_abs_by_column": maximum.tolist(),
                "max_normalized_by_column": (error/(1+np.abs(want))).max(axis=0).tolist(),
                "worst_x_by_column": cast_x[worst].tolist(),
                "group_max_abs_by_column": groups,
                "end_to_end_max_abs_vs_original_float64_inputs": np.abs(got-data["exact64"]).max(axis=0).tolist(),
                "max_input_cast_error": float(np.max(np.abs(cast_x-x))),
                "unique_input_count": int(len(np.unique(cast_x))),
                "pass": bool(max(maximum[:2]) <= LIMITS[name]["forward_abs"]
                             and max(maximum[2:]) <= LIMITS[name]["derivative_abs"]),
            }

        receipt["precision"] = []
        for name in ("float32", "float64"):
            receipt["active_stage"] = name
            receipt["precision"].append(measure(lambda name=name: precision(name)))

        def gradcheck():
            coefficients = torch.as_tensor(table, dtype=torch.float64, device=device)
            points = (np.array([-211, -55, 7, 81, 177, 311], dtype=float) + 0.37)/256.0
            v = torch.tensor(points, dtype=torch.float64, device=device, requires_grad=True)
            ok = torch.autograd.gradcheck(lambda t: channels(t, coefficients), (v,),
                                          eps=1e-6, atol=1e-6, rtol=1e-4,
                                          raise_exception=False)
            return {"pass": bool(ok), "points": points.tolist(), "eps": 1e-6,
                    "atol": 1e-6, "rtol": 1e-4, "scope": "Interior points, first derivatives of the GPU interpolant"}
        receipt["active_stage"] = "float64_gradcheck"
        receipt["float64_gradcheck"] = measure(gradcheck)

        def teacher_fit():
            coefficients = torch.as_tensor(table, dtype=torch.float32, device=device)
            features = torch.tensor(data["teacher_features"], dtype=torch.float32, device=device)
            target = torch.tensor(data["teacher_values"], dtype=torch.float32, device=device)
            theta = torch.zeros(features.shape[1], dtype=torch.float32, device=device, requires_grad=True)
            optimizer = torch.optim.Adam([theta], lr=0.03)
            initial, largest_gradient = None, 0.0
            for step in range(args.teacher_steps):
                budget()
                optimizer.zero_grad(set_to_none=True)
                prediction = channels(0.6*torch.tanh(features @ theta), coefficients)
                loss = (prediction-target).square().mean()
                if initial is None:
                    initial = float(loss.detach().item())
                loss.backward()
                if not bool(torch.isfinite(loss).item() and torch.isfinite(theta.grad).all().item()):
                    raise RuntimeError("Nonfinite teacher loss or upstream parameter gradient")
                largest_gradient = max(largest_gradient, float(theta.grad.detach().abs().max().item()))
                optimizer.step()
            with torch.no_grad():
                final = float((channels(0.6*torch.tanh(features @ theta), coefficients)-target).square().mean().item())
            if not np.isfinite(final):
                raise RuntimeError("Nonfinite final teacher loss")
            return {
                "role": "synthetic analytic teacher fixture; chain diagnostic only",
                "steps": args.teacher_steps, "examples": len(features), "trainable_parameters": theta.numel(),
                "initial_mse": initial, "final_mse": final, "largest_abs_parameter_gradient": largest_gradient,
                "theta": theta.detach().cpu().tolist(), "teacher_theta": data["teacher_theta"].tolist(),
                "pass": bool(final < initial and largest_gradient > 0),
                "no_heldout_task_or_bp_replacement_claim": True,
            }
        receipt["active_stage"] = "synthetic_teacher"
        receipt["teacher"] = measure(teacher_fit) if args.teacher_steps else {"status": "NOT_RUN", "pass": True}
        receipt["gpu_diagnostic_wall_seconds"] = time.perf_counter() - gpu_started
        all_checks = receipt["precision"] + [receipt["float64_gradcheck"], receipt["teacher"]]
        receipt["status"] = "PASS" if all(check["pass"] for check in all_checks) else "FAIL"
        receipt["peak_allocated_bytes"] = max(check.get("peak_allocated_bytes", 0) for check in all_checks)
        receipt["peak_reserved_bytes"] = max(check.get("peak_reserved_bytes", 0) for check in all_checks)
        receipt["active_stage"] = "completed"
    except Exception as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc)}
    receipt["ended_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt["total_wall_seconds"] = time.perf_counter() - started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": receipt["status"], "cuda_executed": receipt["cuda_executed"],
                      "output": str(args.output), "error": receipt.get("error")}))
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
