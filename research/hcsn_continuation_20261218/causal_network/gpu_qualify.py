"""Colab entry function; frozen source and NumPy oracles are embedded by prepare_gpu."""

import json
import platform
import time
import traceback
from pathlib import Path

import numpy as np
import torch

from .torch_transport import profile, run


def parameters(vector, config, steps, constants=None):
    tensor = lambda v: torch.as_tensor(v, dtype=vector.dtype, device=vector.device)
    result = {"boundary_weights": vector[:4].reshape(2, 2),
              "flux_weights": vector[4:8].reshape(2, 2),
              "input_weights": vector[8:12].reshape(2, 2), "bias": vector[12:14],
              "physical": vector[14:22].reshape(2, 4), "initial_boundary": vector[22:24]}
    result.update(constants if constants is not None else
                  {name: tensor(config[name]) for name in ("velocity", "anchors", "scales")})
    return result, vector[24:].reshape(1, steps, 2)


def signed_objective(result, p, intensity=None):
    values = result["intensity"] if intensity is None else intensity
    n = torch.arange(values.shape[1], dtype=values.dtype, device=values.device)
    upstream = torch.stack((0.1 * torch.cos(n + 0.4), -0.07 * torch.sin(n + 0.2)), dim=-1)
    value = (values * upstream).sum()
    state = result["state"]
    for i in range(2):
        density_bar = p["weights"] * torch.sin((7 + i) * p["grid"])
        queue_bar = torch.linspace(-0.2, 0.3, p["delay"] + 1, dtype=values.dtype,
                                   device=values.device) * (1 + 0.3 * i)
        value = value + (state["density"][:, i] * density_bar).sum()
        value = value + (state["queue"][:, i] * queue_bar).sum()
        value = value + ((0.37 - 0.1 * i) * state["count"][:, i]).sum()
        value = value + ((-0.41 + 0.2 * i) * state["boundary"][:, i]).sum()
    return value


def main(payload):
    protocol, config = payload["gpu_protocol"], payload["config"]
    start, records, arrays, failure = time.perf_counter(), [], {}, None
    environment = {"python": platform.python_version(), "numpy": np.__version__,
                   "torch": torch.__version__, "torch_cuda": torch.version.cuda}

    def persist(summary):
        np.savez_compressed("hcsn_gpu_arrays.partial.npz", **arrays)
        Path("hcsn_gpu_arrays.partial.npz").replace("hcsn_gpu_arrays.npz")
        temporary = Path("hcsn_gpu_results.partial.json")
        temporary.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
        temporary.replace("hcsn_gpu_results.json")

    def emit(name, passed, **data):
        records.append({"name": name, "passed": bool(passed), **data})
        persist({"status": "running", "passed": False, "protocol": protocol,
                 "environment": environment, "records": records,
                 "elapsed_seconds": time.perf_counter() - start,
                 "payload_sha256": payload["payload_sha256"], "sources": payload["source_hashes"]})
        print(json.dumps({"stage": name, "passed": bool(passed)}), flush=True)

    def compare(name, actual, expected, gradient=False):
        actual, expected = np.asarray(actual), np.asarray(expected)
        prefix = "gradient" if gradient else "value"
        arrays[name + "_actual"] = actual
        arrays[name + "_expected"] = expected
        finite = np.isfinite(actual).all() and np.isfinite(expected).all()
        shape_match = actual.shape == expected.shape
        if finite and shape_match:
            error = np.abs(actual - expected)
            allowed = protocol[prefix + "_atol"] + protocol[prefix + "_rtol"] * np.abs(expected)
            passed, maximum = bool(np.all(error <= allowed)), float(error.max())
        else:
            passed, maximum = False, None
        emit(name, passed, maximum_error=maximum, finite=bool(finite), shape_match=shape_match,
             shape=list(actual.shape), expected_shape=list(expected.shape))

    def numpy(value):
        return value.detach().cpu().numpy()

    try:
        torch.set_num_threads(protocol["cpu_threads"])
        torch.set_num_interop_threads(1)
        torch.backends.cuda.matmul.allow_tf32 = False
        if not torch.cuda.is_available():
            raise RuntimeError("requested CUDA device is unavailable")
        torch.use_deterministic_algorithms(True)
        props = torch.cuda.get_device_properties(0)
        environment.update({"device": props.name, "device_bytes": props.total_memory,
                            "cpu_threads": torch.get_num_threads()})
        for steps in protocol["case_steps"]:
            oracle = payload["oracles"][str(steps)]
            for device in ("cpu", "cuda"):
                tag = f"{device}_{steps}"
                vector = torch.tensor(oracle["vector"], dtype=torch.float64, device=device, requires_grad=True)
                params, inputs = parameters(vector, config, steps)
                p = profile(config, steps, device)
                result = run(p, params, inputs)
                signed_objective(result, p).backward()
                compare(tag + "_gradient", numpy(vector.grad), oracle["gradient"], gradient=True)
                compare(tag + "_intensity", numpy(result["intensity"])[0], oracle["intensity"])
                compare(tag + "_boundary", numpy(result["boundary"])[0], oracle["boundary"])
                for field in ("density", "queue", "count", "boundary"):
                    compare(tag + "_terminal_" + field, numpy(result["state"][field])[0],
                            [state[field] for state in oracle["terminal"]])
                arrays[tag + "_diagnostics"] = numpy(result["diagnostics"])
                vector2 = vector.detach().clone().requires_grad_(True)
                params2, input2 = parameters(vector2, config, steps)
                cut = p["delay"] + 1
                first = run(p, params2, input2[:, :cut])
                second = run(p, params2, input2[:, cut:], state=first["state"])
                joined = torch.cat((first["intensity"], second["intensity"]), dim=1)
                signed_objective(second, p, intensity=joined).backward()
                compare(tag + "_split_gradient", numpy(vector2.grad), oracle["gradient"], gradient=True)
                batch_oracle = payload["batches"][str(steps)]
                vector3 = vector.detach().clone().requires_grad_(True)
                params3, _ = parameters(vector3, config, steps)
                input3 = torch.tensor(batch_oracle["inputs"], dtype=torch.float64,
                                      device=device, requires_grad=True)
                three = run(p, params3, input3)
                signed_objective(three, p).backward()
                compare(tag + "_batch_intensity", numpy(three["intensity"]), batch_oracle["intensity"])
                compare(tag + "_batch_parameter_gradient", numpy(vector3.grad)[:24],
                        batch_oracle["shared_gradient"], gradient=True)
                compare(tag + "_batch_input_gradient", numpy(input3.grad),
                        batch_oracle["input_gradient"], gradient=True)

        if not all(r["passed"] for r in records):
            raise ArithmeticError("parity qualification failed; timing not admitted")
        for steps in protocol["case_steps"]:
            oracle = payload["oracles"][str(steps)]
            for batch in protocol["timing_batches"]:
                if time.perf_counter() - start > protocol["deadline_seconds"]:
                    raise TimeoutError("frozen scientific budget exhausted")
                tensors = {}
                for device in ("cpu", "cuda"):
                    v = torch.tensor(oracle["vector"], dtype=torch.float64, device=device, requires_grad=True)
                    params, u = parameters(v, config, steps)
                    inputs = u.detach().repeat(batch, 1, 1).requires_grad_(True)
                    tensors[device] = (v, params, inputs, profile(config, steps, device))

                def execute(device):
                    v, cached, inputs, p = tensors[device]
                    v.grad, inputs.grad = None, None
                    constants = {name: cached[name] for name in ("velocity", "anchors", "scales")}
                    params, _ = parameters(v, config, steps, constants=constants)
                    output = run(p, params, inputs)
                    loss = output["intensity"].square().mean()
                    loss = loss + 0.17 * output["state"]["count"].mean()
                    loss = loss + 0.1 * output["state"]["boundary"].mean()
                    loss = loss + 0.05 * (output["state"]["density"] * p["weights"]).sum(-1).mean()
                    loss.backward()
                    return loss

                for _ in range(protocol["timing_warmups"]):
                    for device in ("cpu", "cuda"):
                        execute(device)
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                times = {"cpu": [], "cuda": []}
                for repeat in range(protocol["timing_repeats"]):
                    order = ("cpu", "cuda") if repeat % 2 == 0 else ("cuda", "cpu")
                    for device in order:
                        if device == "cuda":
                            torch.cuda.synchronize()
                        tick = time.perf_counter()
                        execute(device)
                        if device == "cuda":
                            torch.cuda.synchronize()
                        times[device].append(time.perf_counter() - tick)
                emit(f"timing_{steps}_{batch}", True, seconds=times,
                     median_cpu_over_cuda=float(np.median(times["cpu"]) / np.median(times["cuda"])),
                     cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                     scope=protocol["timing_scope"])
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    summary = {"status": "complete", "passed": failure is None and bool(records) and all(r["passed"] for r in records),
               "protocol": protocol, "environment": environment, "records": records,
               "failure": failure, "elapsed_seconds": time.perf_counter() - start,
               "payload_sha256": payload["payload_sha256"], "sources": payload["source_hashes"]}
    persist(summary)
    print(json.dumps({"complete": True, "passed": summary["passed"], "failure": failure}), flush=True)
    return summary
