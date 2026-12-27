"""One frozen CUDA comparison, reusing the existing independent NumPy oracles."""

import gc
import json
import platform
import time
import traceback
from pathlib import Path

import numpy as np
import torch

from . import torch_transport as dense
from . import torch_factorized as factored
from .factorized_checks import array, one_oracle, warm_pair, guards
from .gpu_qualify import parameters


def timing_case(payload, steps, batch, arrays, deadline, checkpoint):
    config, protocol = payload["config"], payload["factorized_protocol"]
    oracle = payload["oracles"][str(steps)]
    vector = torch.tensor(oracle["vector"], dtype=torch.float64, device="cuda", requires_grad=True)
    cached, original = parameters(vector, config, steps)
    signals = original.detach().repeat(batch, 1, 1).requires_grad_(True)
    p = dense.profile(config, steps, "cuda")
    constants = {name: cached[name] for name in ("velocity", "anchors", "scales")}

    def execute(module):
        vector.grad, signals.grad = None, None
        params, _ = parameters(vector, config, steps, constants=constants)
        output = module.run(p, params, signals)
        loss = output["intensity"].square().mean() + 0.17 * output["state"]["count"].mean()
        loss = loss + 0.1 * output["state"]["boundary"].mean()
        loss = loss + 0.05 * (output["state"]["density"] * p["weights"]).sum(-1).mean()
        loss.backward()
        return loss.detach()

    modules = {"dense": dense, "factorized": factored}
    for _ in range(protocol["timing_warmups"]):
        for module in modules.values():
            if time.perf_counter() > deadline:
                raise TimeoutError("frozen scientific budget exhausted during warmup")
            execute(module)
    torch.cuda.synchronize()
    records = {name: [] for name in modules}
    gradients = {name: [] for name in modules}
    losses = {name: [] for name in modules}
    for repeat in range(protocol["timing_repeats"]):
        order = ("dense", "factorized") if repeat % 2 == 0 else ("factorized", "dense")
        for name in order:
            if time.perf_counter() > deadline:
                raise TimeoutError("frozen scientific budget exhausted during paired timing")
            vector.grad, signals.grad = None, None
            gc.collect()
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            baseline = torch.cuda.memory_allocated()
            tick = time.perf_counter()
            loss = execute(modules[name])
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - tick
            peak, reserved = torch.cuda.max_memory_allocated(), torch.cuda.memory_reserved()
            losses[name].append(float(loss))
            gradients[name].append(np.concatenate((array(vector.grad), array(signals.grad).ravel())))
            records[name].append({"seconds": elapsed, "baseline_allocated_bytes": baseline,
                                  "peak_allocated_bytes": peak, "incremental_peak_bytes": peak-baseline,
                                  "reserved_bytes": reserved})
            del loss
            prefix = f"timing_{steps}_{batch}_{name}_"
            arrays[prefix+"gradient"] = np.array(gradients[name])
            arrays[prefix+"loss"] = np.array(losses[name])
            arrays[prefix+"seconds"] = np.array([r["seconds"] for r in records[name]])
            arrays[prefix+"memory"] = np.array([[r[k] for k in ("baseline_allocated_bytes",
                "peak_allocated_bytes", "incremental_peak_bytes", "reserved_bytes")] for r in records[name]])
            checkpoint()
    passed, maximum_gradient_error = True, 0.0
    for name in modules:
        gradients[name], losses[name] = np.array(gradients[name]), np.array(losses[name])
        arrays[f"timing_{steps}_{batch}_{name}_gradient"] = gradients[name]
        arrays[f"timing_{steps}_{batch}_{name}_loss"] = losses[name]
        passed &= np.isfinite(gradients[name]).all() and np.isfinite(losses[name]).all()
    if passed:
        ge = np.abs(gradients["dense"] - gradients["factorized"])
        le = np.abs(losses["dense"] - losses["factorized"])
        passed &= np.all(ge <= protocol["gradient_atol"] + protocol["gradient_rtol"] * np.abs(gradients["dense"]))
        passed &= np.all(le <= protocol["value_atol"] + protocol["value_rtol"] * np.abs(losses["dense"]))
        maximum_gradient_error = float(ge.max())
    ratios = [a["seconds"]/b["seconds"] for a, b in zip(records["dense"], records["factorized"])]
    return bool(passed), {"records": records, "paired_dense_over_factorized": ratios,
                          "median_paired_ratio": float(np.median(ratios)),
                          "maximum_gradient_error": maximum_gradient_error if passed else None,
                          "timing_scope": protocol["timing_scope"], "memory_scope": protocol["memory_scope"]}


def main(payload):
    protocol = payload["factorized_protocol"]
    start, records, arrays, failure = time.perf_counter(), [], {}, None
    environment = {"python": platform.python_version(), "numpy": np.__version__,
                   "torch": torch.__version__, "torch_cuda": torch.version.cuda}

    def persist(status):
        summary = {"status": status, "passed": status == "complete" and failure is None
                   and len(records) == protocol["expected_records"] and all(r["passed"] for r in records),
                   "records": records, "failure": failure, "protocol": protocol,
                   "environment": environment, "source_hashes": payload["source_hashes"],
                   "payload_sha256": payload["payload_sha256"],
                   "elapsed_seconds": time.perf_counter()-start}
        np.savez_compressed("factorized_arrays.partial.npz", **arrays)
        Path("factorized_arrays.partial.npz").replace("factorized_arrays.npz")
        Path("factorized_results.partial.json").write_text(json.dumps(summary, allow_nan=False, indent=2)+"\n")
        Path("factorized_results.partial.json").replace("factorized_results.json")
        return summary

    def emit(name, passed, **values):
        records.append({"name": name, "passed": bool(passed), **values})
        persist("running")
        print(json.dumps({"stage": name, "passed": bool(passed)}), flush=True)

    def compare(name, actual, expected, gradient=False):
        actual, expected = np.asarray(actual), np.asarray(expected)
        arrays[name+"_actual"], arrays[name+"_expected"] = actual, expected
        prefix = "gradient" if gradient else "value"
        finite, match = np.isfinite(actual).all() and np.isfinite(expected).all(), actual.shape == expected.shape
        error = np.abs(actual-expected) if finite and match else None
        passed = error is not None and np.all(error <= protocol[prefix+"_atol"] + protocol[prefix+"_rtol"]*np.abs(expected))
        emit(name, passed, maximum_error=None if error is None else float(error.max()),
             gradient=gradient, shape=list(actual.shape), expected_shape=list(expected.shape), finite=bool(finite))

    try:
        torch.set_num_threads(protocol["cpu_threads"])
        torch.set_num_interop_threads(1)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.use_deterministic_algorithms(True)
        if not torch.cuda.is_available():
            raise RuntimeError("frozen CUDA comparison requires an actual CUDA device")
        props = torch.cuda.get_device_properties(0)
        environment.update({"device": props.name, "device_bytes": props.total_memory,
                            "cpu_threads": torch.get_num_threads()})
        deadline = start + protocol["scientific_budget_seconds"]
        for steps in protocol["case_steps"]:
            for device in protocol["devices"]:
                for backend in ("dense", "factorized"):
                    if time.perf_counter() > deadline:
                        raise TimeoutError("frozen scientific budget exhausted during qualification")
                    one_oracle(payload, steps, device, backend, compare, arrays)
                if time.perf_counter() > deadline:
                    raise TimeoutError("frozen scientific budget exhausted before warm-state comparison")
                warm_pair(payload, steps, device, compare, arrays)
        guards(payload, emit)
        if len(records) != protocol["pre_timing_records"] or not all(r["passed"] for r in records):
            raise ArithmeticError("complete numerical and domain qualification required before timing")
        gc.collect()
        torch.cuda.empty_cache()
        for steps in protocol["case_steps"]:
            for batch in protocol["timing_batches"]:
                passed, record = timing_case(payload, steps, batch, arrays, deadline, lambda: persist("running"))
                emit(f"timing_{steps}_{batch}", passed, **record)
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    summary = persist("complete")
    print(json.dumps({"complete": True, "passed": summary["passed"], "failure": failure}), flush=True)
    return summary
