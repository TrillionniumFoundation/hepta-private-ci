"""Frozen N16 boundary-only synthetic qualification; no training or labels."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smooth_receiver import SmoothNoisyFlow
from speech_boundary_models import make_model

TABLE = ROOT/"reference/liquidity_field_table_v1.json"
THETA = np.array([.5, .7, .0004, 2.], dtype=np.float64)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value, dtype=np.float64).tobytes()).hexdigest()


def compare(actual, expected, absolute, relative=0.):
    actual, expected = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ValueError("finite shape-aligned qualification arrays required")
    difference, budget = np.abs(actual-expected), absolute+relative*np.abs(expected)
    return {"pass": bool(np.all(difference <= budget)), "max_absolute_error": float(difference.max()),
            "maximum_budget_fraction": float(np.max(difference/budget))}


def new_model(name, seed, substeps=16):
    torch.manual_seed(seed)
    return make_model(name, TABLE, substeps).to(dtype=torch.float64, device="cpu")


def flatten_tensors(values):
    return np.concatenate([value.detach().numpy().ravel().copy() for value in values])


def assign(parameters, flat):
    if not np.isfinite(flat).all():
        raise ValueError("finite derivative-probe parameters required")
    offset = 0
    with torch.no_grad():
        for parameter in parameters:
            count = parameter.numel()
            parameter.copy_(torch.from_numpy(flat[offset:offset+count].reshape(parameter.shape)))
            offset += count
    if offset != len(flat):
        raise ValueError("complete parameter layout required")


def loss_from_logits(logits):
    return .5*logits.square().mean()


def message_check(protocol):
    model = new_model("hcsn", protocol["identity_seed"])
    z = np.array(protocol["message_z"], dtype=np.float64)
    state = model.flow.initial_state(1, len(z)).detach()
    state[..., 2] = torch.from_numpy(z)
    state.requires_grad_()
    message = model.emitted_boundary(state)
    gradient = torch.autograd.grad(message.sum(), state)[0].detach().numpy()
    reference = SmoothNoisyFlow(np.zeros((1, 1)))
    expected, derivative, _ = reference.boundary_differentials(z, THETA)
    expected_gradient = np.zeros((1, len(z), 4))
    expected_gradient[..., 2] = derivative
    checks = {"actual_message": compare(message.detach().numpy()[0], expected, protocol["message_value_tolerance"]),
              "full_state_first_derivative": compare(gradient, expected_gradient, protocol["message_derivative_tolerance"])}
    return {"pass": all(row["pass"] for row in checks.values()), "checks": checks,
            "z": z.tolist(), "torch_message": message.detach().tolist(), "numpy_message": expected.tolist(),
            "torch_state_gradient": gradient.tolist(), "numpy_z_derivative": derivative.tolist(),
            "scope": "Actual emitted pre-projection boundary and analytic first derivatives, including both z-domain endpoints; no inverse or ideal-state replacement."}


def initialization_check(protocol):
    snapshots, layouts = {}, {}
    for name in ("hcsn", "linearized_hcsn", "lif"):
        model = new_model(name, protocol["identity_seed"])
        snapshots[name] = {key: value.detach().numpy().copy() for key, value in model.named_parameters()}
        layouts[name] = {key: list(value.shape) for key, value in snapshots[name].items()}
        del model
    base = snapshots["hcsn"]
    equal = {name: set(values) == set(base) and all(np.array_equal(values[key], base[key]) for key in base)
             for name, values in snapshots.items()}
    counts = {name: sum(value.size for value in values.values()) for name, values in snapshots.items()}
    hashes = {name: {key: array_sha(value) for key, value in values.items()} for name, values in snapshots.items()}
    return {"pass": all(equal.values()) and all(value == 858 for value in counts.values()),
            "same_parameter_values": equal, "parameter_counts": counts, "layouts": layouts,
            "parameter_sha256": hashes, "seed": protocol["identity_seed"]}


def directional_check(name, protocol, checkpoint):
    began = time.perf_counter()
    model = new_model(name, protocol["derivative_model_seed"])
    parameters = list(model.parameters())
    base_parameters = flatten_tensors(parameters)
    features = np.asarray(protocol["features"], dtype=np.float64)
    tensor = torch.tensor(features, dtype=torch.float64, requires_grad=True)
    model.flow.reset_diagnostics()
    logits, _ = model(tensor)
    loss = loss_from_logits(logits)
    gradients = torch.autograd.grad(loss, tuple(parameters)+(tensor,))
    if not all(torch.isfinite(value).all().item() for value in gradients):
        raise ValueError("nonfinite complete boundary encoder BP gradient")
    parameter_gradient = flatten_tensors(gradients[:-1])
    feature_gradient = gradients[-1].detach().numpy().copy()
    base_guard = model.validate_execution()
    baseline_loss = float(loss.detach())
    del gradients, logits, loss, tensor
    records = []
    step = protocol["finite_difference_step"]
    for index, direction in enumerate(protocol["directions"]):
        for axis in ("parameters", "inputs"):
            vector = np.asarray(direction[axis], dtype=np.float64)
            if axis == "inputs":
                vector = vector.reshape(features.shape)
            if abs(float(np.linalg.norm(vector.ravel()))-1.) > 5e-15:
                raise ValueError("predeclared unit direction changed")
            actual = float(np.sum((parameter_gradient if axis == "parameters" else feature_gradient)*vector))
            candidates = []
            for sign in (1., -1.):
                assign(parameters, base_parameters+sign*step*vector if axis == "parameters" else base_parameters)
                candidate_input = features+sign*step*vector if axis == "inputs" else features
                model.flow.reset_diagnostics()
                with torch.no_grad():
                    candidate_logits, _ = model(torch.from_numpy(candidate_input))
                    candidate_loss = float(loss_from_logits(candidate_logits))
                guard = model.validate_execution()
                if not math_finite(candidate_loss):
                    raise ValueError("nonfinite central-difference loss")
                candidates.append({"sign": int(sign), "loss": candidate_loss, "diagnostics": guard})
            expected = (candidates[0]["loss"]-candidates[1]["loss"])/(2*step)
            check = compare(actual, expected, protocol["gradient_absolute_tolerance"], protocol["gradient_relative_tolerance"])
            row = {"direction": index, "axis": axis, "direction_sha256": array_sha(vector),
                   "actual_bp_dot": actual, "complete_primal_central": expected, "check": check, "candidates": candidates}
            records.append(row)
            checkpoint(name+"_direction_"+str(index)+"_"+axis, row)
    assign(parameters, base_parameters)
    result = {"name": name, "pass": all(row["check"]["pass"] for row in records),
              "parameter_count": len(base_parameters), "baseline_loss": baseline_loss,
              "base_parameters_sha256": array_sha(base_parameters), "input_sha256": array_sha(features),
              "parameter_gradient": parameter_gradient.tolist(), "input_gradient": feature_gradient.tolist(),
              "baseline_diagnostics": base_guard, "direction_checks": records,
              "seconds": time.perf_counter()-began, "optimizer_updates": 0,
              "scope": "Two frozen unit directions separately cover the whole858-parameter vector and all original input scalars; central differences rerun complete96-step primal programs, not the custom backward."}
    del model, parameters
    gc.collect()
    return result


def math_finite(value):
    import math
    return math.isfinite(value)


def benchmark(name, protocol, checkpoint):
    spec = protocol["benchmark"]
    model = new_model(name, spec["model_seed"])
    generator = torch.Generator().manual_seed(spec["input_seed"])
    base_features = torch.randn(spec["batch"], 6, 16, generator=generator, dtype=torch.float64)
    parameters = list(model.parameters())
    records = []
    for repetition in range(spec["warmups"]+spec["repeats"]):
        model.flow.reset_diagnostics()
        began = time.perf_counter()
        model.zero_grad(set_to_none=True)
        features = base_features.clone().requires_grad_()
        logits, diagnostic_events = model(features)
        loss = loss_from_logits(logits)
        loss.backward()
        if features.grad is None or not torch.isfinite(features.grad).all().item():
            raise ValueError("finite raw-input gradient required")
        if not all(parameter.grad is not None and torch.isfinite(parameter.grad).all().item() for parameter in parameters):
            raise ValueError("finite complete parameter gradients required")
        guard = model.validate_execution()
        seconds = time.perf_counter()-began
        row = {"repetition": repetition, "warmup": repetition < spec["warmups"], "seconds": seconds,
               "loss": float(loss.detach()), "input_gradient_norm": float(features.grad.norm()),
               "parameter_gradient_norms": {key: float(parameter.grad.norm()) for key, parameter in model.named_parameters()},
               "parameter_count": sum(parameter.numel() for parameter in parameters),
               "synthetic_downcrossings": int(diagnostic_events["per_cell_events"].sum()),
               "diagnostics": guard, "process_peak_rss_bytes_cumulative": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
        records.append(row)
        checkpoint(name+"_benchmark_run_"+str(repetition), row)
        del features, logits, loss, diagnostic_events
        gc.collect()
    return {"name": name, "pass": all(row["parameter_count"] == 858 for row in records),
            "specification": spec, "runs": records, "optimizer_updates": 0,
            "scope": "Full N16 boundary encoder batch32 forward, actual96 SSPRK steps, parameter/input backward, all-stage guards and finite-gradient checks; no labels, optimizer, classification or speedup claim."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(args.protocol.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen boundary qualification source changed: "+name)
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    began, partial = time.perf_counter(), {}

    def checkpoint(name, value):
        partial[name] = value
        with (args.output_dir/"progress.jsonl").open("a") as stream:
            stream.write(json.dumps({"name": name, "elapsed_seconds": time.perf_counter()-began, "value": value}, allow_nan=False)+"\n")
            stream.flush()
        print(json.dumps({"completed": name, "seconds": time.perf_counter()-began}), flush=True)
        if time.perf_counter()-began > protocol["cooperative_seconds"]:
            raise TimeoutError("frozen boundary qualification budget")

    try:
        checkpoint("message", message_check(protocol))
        checkpoint("initialization", initialization_check(protocol))
        for name in ("hcsn", "linearized_hcsn"):
            checkpoint(name+"_directions", directional_check(name, protocol, checkpoint))
            checkpoint(name+"_benchmark", benchmark(name, protocol, checkpoint))
        checks = {"actual_boundary_message": partial["message"]["pass"],
                  "same_initial_weights": partial["initialization"]["pass"],
                  "both_complete_directional_gradients": all(partial[name+"_directions"]["pass"] for name in ("hcsn", "linearized_hcsn")),
                  "both_complete_benchmarks": all(partial[name+"_benchmark"]["pass"] for name in ("hcsn", "linearized_hcsn"))}
        result = {"complete": True, "pass": all(checks.values()), "checks": checks, "results": partial}
    except Exception as error:
        result = {"complete": False, "pass": False, "error_type": type(error).__name__, "error": str(error),
                  "traceback": traceback.format_exc(), "partial": partial}
    result.update(schema="hcsn-boundary-encoder-qualification-v1", source_sha256=protocol["source_sha256"],
                  protocol_sha256=sha(args.protocol), seconds=time.perf_counter()-began,
                  process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                  runtime={"python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__,
                           "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()},
                  optimizer_updates=0, real_dataset_opened=False,
                  scope="Frozen synthetic boundary-only implementation qualification; random scalar objective only, no class labels or training.")
    with (args.output_dir/"summary.json").open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: result.get(key) for key in ("complete", "pass", "checks", "seconds", "error")}), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
