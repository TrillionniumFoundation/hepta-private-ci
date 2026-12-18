"""Two-cell CPU research fixture for the V2 hybrid wire; never a publisher."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import struct
import sys

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BENCHMARK = HERE / "recall_benchmark.py"
PROTOCOL = HERE / "recall_protocol.json"
KERNEL = ROOT / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
PINS = {
    BENCHMARK: "68d92961b63e277afa47e4253e247b6a9ae8ccb4d178eea0f6d0d2a90c49a74c",
    PROTOCOL: "947a06f919174ee79ceb760f7901fcc4a1b5eb03b8ce8ff14c59762de3078ffc",
    KERNEL: "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3",
}
BINDING = b"hepta.hcsn.hybrid-binding.v2\0sum-squared/all-head-ridge/f64be\0"
CANDIDATE = b"hepta.hcsn.hybrid-candidate.v2\0"
WITNESS = b"hepta.hcsn.hybrid-witness.v2\0"
HANDOFF = b"hepta.hcsn.hybrid-handoff.v2\0"
SOURCE_NAMES = ("request", "training_code", "solver_code", "runtime_tuple", "graph",
                "parameter_layout", "dataset", "target_matrix", "base_checkpoint")
COUNT_NAMES = ("generation", "steps", "cells", "independent", "rows", "features", "outputs")
FLOAT_NAMES = ("lambda", "atol", "rtol")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def f64(values):
    if isinstance(values, torch.Tensor):
        values = values.detach().cpu().numpy()
    values = np.asarray(values, dtype=np.float64).reshape(-1).copy()
    if not np.isfinite(values).all():
        raise ArithmeticError("nonfinite array cannot enter V2 wire")
    values[values == 0] = 0.0
    return values.astype(">f8").tobytes()


def binding_digest(binding):
    counts = [binding[name] for name in COUNT_NAMES]
    counts.append(binding["independent"] + binding["features"] * binding["outputs"])
    wire = BINDING + hashlib.sha256(binding["operation"].encode()).digest()
    wire += b"".join(bytes.fromhex(binding[name]) for name in SOURCE_NAMES)
    wire += struct.pack(">8Q", *counts) + f64([binding[name] for name in FLOAT_NAMES])
    return sha(wire)


def host_text(binding):
    lines = ["hepta.hcsn.hybrid-host.v2", binding["operation"]]
    lines += [binding[name] for name in SOURCE_NAMES]
    lines += [str(binding[name]) for name in COUNT_NAMES]
    lines += [f64([binding[name]]).hex() for name in FLOAT_NAMES]
    return ("\n".join(lines + [binding_digest(binding)]) + "\n").encode()


def write_new(path, data):
    with path.open("xb") as target:
        target.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError("fixture destination must be fresh")
    for path, digest in PINS.items():
        if sha(path.read_bytes()) != digest:
            raise ValueError(f"frozen source identity mismatch: {path.name}")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("frozen_recall", BENCHMARK)
    benchmark = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    seed, steps, strength = 2026121407, 3, 0.2
    config = json.loads(PROTOCOL.read_text())
    config.update(hidden_units=2, training_rows=16, evaluation_rows=4,
                  training_length=12, long_evaluation_length=24)
    x, y = benchmark.datasets(seed, config)["train"]
    torch.manual_seed(seed)
    model = benchmark.RecallModel("financial_endogenous_ridge", config)
    named = list(model.named_parameters())
    if {name for name, _ in named} != {"channel_weights", "physical_q", "drive.weight",
                                      "drive.bias", "rate.weight", "rate.bias"}:
        raise ValueError("unexpected independent parameter layout")
    if any(p.shape[0] != 2 or not p.requires_grad for _, p in named):
        raise ValueError("expected two-cell independent parameter blocks")
    d = sum(p.numel() for _, p in named)
    if d != 26 or tuple(model.readout.shape) != (3, 2):
        raise ValueError("unexpected independent/derived shape")
    def theta():
        return torch.cat([p.detach().reshape(-1) for _, p in named])
    initial_theta = theta().clone()
    base_state, _ = benchmark.packed_state(model)
    runtime = canonical({"python": platform.python_version(), "torch": torch.__version__,
                         "numpy": np.__version__, "device": "cpu", "dtype": "float64",
                         "threads": 1, "deterministic_algorithms": True})
    source_bundle = canonical({"schema": "exact-source-bundle-v1", "files": [
        {"path": str(path.relative_to(ROOT)), "sha256": PINS[path],
         "utf8": path.read_text()} for path in PINS]})
    graph = canonical({"arm": model.arm, "cells": 2, "sequence_length": 12,
                       "features": ["h[0]", "h[1]", "1"], "source_bundle": sha(source_bundle),
                       "recurrence": "frozen RecallModel.features; gated recurrence, not exact ODE",
                       "objective": "sum((HW-Y)^2)+lambda*sum(W^2), all head coefficients",
                       "optimizer": {"kind": "SGD", "lr": 0.01, "momentum": 0.0,
                                     "gradient_clipping": False}, "lambda": strength})
    offset, blocks = 0, []
    for name, parameter in named:
        blocks.append({"name": name, "shape": list(parameter.shape), "offset": offset,
                       "count": parameter.numel(), "role": "independent", "cell_axis": 0})
        offset += parameter.numel()
    layout = canonical({"independent": blocks, "derived": {"name": "readout",
                        "shape": [3, 2], "role": "ridge-solved", "order": "row-major"}})
    dataset = canonical({"seed": seed, "origin": "frozen datasets() training split; independent marked values",
                         "inputs": {"shape": list(x.shape), "values": x.reshape(-1).tolist()},
                         "targets": {"shape": list(y.shape), "values": y.reshape(-1).tolist()}})
    base = canonical(base_state)
    training_source = Path(__file__).read_bytes()
    request = canonical({"operation": "hcsn-two-cell-recall-20261214", "seed": seed,
                         "steps": steps, "graph": sha(graph), "layout": sha(layout),
                         "data": sha(dataset), "scope": "research fixture; no publication authority"})
    binding = dict(zip(SOURCE_NAMES, map(sha, [request, training_source, source_bundle,
                       runtime, graph, layout, dataset, f64(y), base])))
    binding.update(operation="hcsn-two-cell-recall-20261214", generation=1, steps=steps,
                   cells=2, independent=d, rows=len(y), features=3, outputs=2,
                   **{"lambda": strength, "atol": 1e-10, "rtol": 1e-12})
    output = args.output_dir.resolve()
    (output / "host").mkdir(parents=True)
    (output / "worker").mkdir()
    # The fixture retains expected facts before optimizer updates. This one-process
    # demonstration is not a production separation of host/worker authority.
    for name, data in [("admitted.txt", host_text(binding)), ("request.json", request),
                       ("runtime.json", runtime), ("base_checkpoint.json", base)]:
        write_new(output / "host" / name, data)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.01, momentum=0.0)
    gradients, updates = [], []
    for step in range(steps):
        optimizer.zero_grad(set_to_none=True)
        h = model.features(x)
        with torch.no_grad():
            model.readout.copy_(benchmark.ridge_head(h.detach(), y, strength))
        loss = (h @ model.readout - y).square().sum() + strength * model.readout.square().sum()
        loss.backward()
        if any(p.grad is None or not bool(torch.isfinite(p.grad).all()) for _, p in named):
            raise ArithmeticError("missing or nonfinite independent gradient")
        gradient = torch.cat([p.grad.detach().reshape(-1) for _, p in named])
        before = sha(f64(theta()))
        gradients.append(gradient)
        optimizer.step()
        updates.append({"step": step + 1, "objective_sum_before_update": float(loss.detach()),
                        "gradient_count": gradient.numel(), "per_cell_gradient_count": [
                            sum(p.grad[cell].numel() for _, p in named) for cell in range(2)],
                        "gradient_sha256": sha(f64(gradient)), "theta_before_sha256": before,
                        "theta_after_sha256": sha(f64(theta()))})
    with torch.no_grad():
        h = model.features(x)
        model.readout.copy_(benchmark.ridge_head(h, y, strength))
        normal = h.T @ (h @ model.readout - y) + strength * model.readout
        final_objective = float((h @ model.readout - y).square().sum()
                                + strength * model.readout.square().sum())
    if not bool(torch.isfinite(normal).all()) or float(normal.abs().max()) > binding["atol"]:
        raise ArithmeticError("fresh final ridge stationarity failed its fixed budget")
    if torch.equal(initial_theta, theta()):
        raise ArithmeticError("no independent parameter changed")
    bound = bytes.fromhex(binding_digest(binding))
    candidate = CANDIDATE + bound + f64(theta()) + f64(model.readout)
    witness = WITNESS + bound + hashlib.sha256(candidate).digest()
    witness += struct.pack(">QQ", steps, 2) + f64(torch.stack(gradients)) + f64(h) + f64(y)
    receipt = canonical({"schema": "hcsn-two-cell-recall-execution-v2", "status": "produced",
                         "scope": "actual small CPU recurrence and wire fixture; not a production worker/publisher",
                         "objective": "squared sum; differs from benchmark run_one only by omitted whole-objective /N",
                         "seed": seed, "independent": d, "derived": 6, "total": d + 6,
                         "updates": updates, "final_objective_sum": final_objective,
                         "final_stationarity_max": float(normal.abs().max()),
                         "final_theta_change_norm": float(torch.linalg.vector_norm(theta() - initial_theta)),
                         "candidate_sha256": sha(candidate), "witness_sha256": sha(witness),
                         "binding_sha256": bound.hex(), "frozen_source_sha256": {
                             str(path.relative_to(ROOT)): digest for path, digest in PINS.items()},
                         "limits": ["source identity is not execution attestation", "no held-out quality or speed claim",
                                    "Rust checks supplied H/Y stationarity, not graph or derivative replay"]})
    handoff = HANDOFF + bound + b"".join(hashlib.sha256(b).digest() for b in (candidate, witness, receipt))
    blobs = dict(zip(("training_source", "solver_source", "graph", "parameter_layout", "dataset",
                      "candidate", "witness", "receipt", "handoff"),
                     (training_source, source_bundle, graph, layout, dataset, candidate, witness, receipt, handoff)))
    manifest = {"binding_sha256": bound.hex(), "host_written_before_training": True,
                "host_worker_process_separation": False, "transport": "strict lowercase hex plus one newline",
                "blobs": {}, "counts": {"independent": d, "derived": 6, "total": d + 6, "steps": steps}}
    for name, blob in blobs.items():
        transport = blob.hex().encode() + b"\n"
        write_new(output / "worker" / f"{name}.hex", transport)
        manifest["blobs"][name] = {"wire_bytes": len(blob), "wire_sha256": sha(blob),
                                   "transport_sha256": sha(transport)}
    write_new(output / "fixture_manifest.json", canonical(manifest) + b"\n")
    print(json.dumps({"status": "produced", **manifest["counts"], "binding_sha256": bound.hex(),
                      "normal_residual_max": float(normal.abs().max())}))


if __name__ == "__main__":
    main()
