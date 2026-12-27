"""Execute only a frozen, data-independent analytic/Torch qualification."""

import argparse
import hashlib
import itertools
import json
import os
import time
from pathlib import Path

import numpy as np

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import torch

import analytic
import model


def save_progress(output, summary, raw):
    array_temporary = output / "qualification_arrays.tmp"
    with array_temporary.open("wb") as stream:
        np.savez_compressed(stream, **raw)
    array_temporary.replace(output / "qualification_arrays.npz")
    temporary = output / "summary.tmp"
    temporary.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    temporary.replace(output / "summary.json")


def classifier_case(dtype_name, device, protocol):
    gate = protocol["classifier_gate"]
    seed = protocol["seed"]
    flat = [model.make_model(name, seed) for name in model.FLAT_MODELS]
    initial = flat[0].state_dict()
    shared = all(torch.equal(value, other.state_dict()[key])
                 for other in flat[1:] for key, value in initial.items())
    batch_size = gate["synthetic_batch_size"]
    inputs = torch.sin(torch.arange(batch_size * 128 * 9, dtype=torch.float64) / 31)
    inputs = inputs.reshape(batch_size, 128, 9).to(device=device, dtype=getattr(torch, dtype_name))
    labels = torch.arange(batch_size, device=device) % 6
    checks = []
    for name in model.PARAMETER_COUNTS:
        classifier = model.make_model(name, seed).to(device=device, dtype=getattr(torch, dtype_name))
        classifier.train()
        logits = classifier(inputs)
        loss = torch.nn.functional.cross_entropy(logits, labels)
        loss.backward()
        finite = bool(torch.isfinite(logits).all() and torch.isfinite(loss)
                      and all(parameter.grad is not None and torch.isfinite(parameter.grad).all()
                              for parameter in classifier.parameters()))
        checks.append({"model": name, "shape": list(logits.shape),
                       "parameter_count": sum(p.numel() for p in classifier.parameters()),
                       "finite": finite, "passed": finite and logits.shape == (batch_size, 6)})
    return {"shared_flat_initialization": shared, "models": checks,
            "passed": shared and all(check["passed"] for check in checks)}


def population_case(dtype_name, device, protocol, parameters, raw):
    label = dtype_name + "_" + device
    p = torch.tensor(parameters, dtype=getattr(torch, dtype_name), device=device, requires_grad=True)
    values = model.primitives(p)
    derivatives = torch.stack([torch.autograd.grad(
        values[:, column].sum(), p, retain_graph=True)[0] for column in range(4)], 1)
    actual_p = p.detach().cpu().double().numpy()
    expected, expected_jacobian = analytic.evaluate(actual_p)
    actual = values.detach().cpu().double().numpy()
    jacobian = derivatives.detach().cpu().double().numpy()
    checks = {}
    for key, observed, reference in (("values", actual, expected),
                                     ("jacobian", jacobian, expected_jacobian)):
        tolerance = protocol["tolerances"][dtype_name + "_" + key]
        finite = bool(np.isfinite(observed).all() and np.isfinite(reference).all())
        error = np.abs(observed - reference)
        scaled = error / (tolerance["absolute"] + tolerance["relative"] * np.abs(reference))
        checks[key] = {"maximum_absolute_error": float(error.max()) if finite else None,
                       "maximum_scaled_error": float(scaled.max()) if finite else None,
                       "finite": finite, "passed": bool(finite and np.all(scaled <= 1))}
    tolerance = protocol["tolerances"]["domain_absolute"]
    domain = (np.all(actual[:, 0] >= -tolerance) and np.all(actual[:, 0] <= 2 + tolerance)
              and np.all(actual[:, 1:3] >= -tolerance)
              and np.all(actual[:, 1] <= 1 + tolerance)
              and np.all(actual[:, 2] <= 5 + tolerance)
              and np.all(actual[:, 3] >= -tolerance)
              and np.all(0.5 * actual[:, 3] <= 5.1 + tolerance))
    checks["domain"] = {"passed": bool(domain)}
    for suffix, array in (("parameters", actual_p), ("values", actual),
                          ("jacobian", jacobian), ("reference", expected),
                          ("reference_jacobian", expected_jacobian)):
        raw[label + "_" + suffix] = array
    return {"checks": checks, "passed": all(item["passed"] for item in checks.values())}


def run(protocol_path, output):
    started = time.perf_counter()
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("qualification protocol must be frozen before execution")
    manifest_path = protocol_path.parent / protocol["source_manifest"]
    manifest = json.loads(manifest_path.read_text())
    for entry in manifest["files"]:
        content = (protocol_path.parent / entry["path"]).read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("frozen qualification source hash mismatch")
    output.mkdir(parents=True, exist_ok=False)
    panel = protocol["panel"]
    lower, upper = np.asarray(model.LOWER), np.asarray(model.UPPER)
    points = list(itertools.product(*zip(lower, upper)))
    points.extend(np.random.default_rng(protocol["seed"]).uniform(
        lower, upper, (panel["uniform_random_count"], 4)))
    for cutoff, offset, constants in itertools.product(
            panel["cutoff_refractory"], panel["cutoff_offsets"], panel["cutoff_x_sigma_kappa"]):
        refractory = cutoff + offset
        if lower[2] <= refractory <= upper[2]:
            x, sigma, kappa = constants
            points.append((x, sigma, refractory, kappa))
    for logit in panel["logit_saturation_values"]:
        points.append(lower + (upper - lower) / (1 + np.exp(-logit)))
    parameters = np.asarray(points, dtype=np.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    records, raw = [], {"panel_float64": parameters}
    summary = {"schema": "hcsn.har.qualification-result.v1", "panel_size": len(parameters),
               "passed": False, "complete": False, "records": records,
               "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
               "source_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
               "model_sha256": hashlib.sha256(Path(model.__file__).read_bytes()).hexdigest(),
               "torch_version": torch.__version__, "cuda_version": torch.version.cuda,
               "cuda_device": None, "elapsed_seconds": time.perf_counter() - started}
    save_progress(output, summary, raw)
    cases = [("population", *item) for item in protocol["dtype_devices"]]
    cases += [("classifier", *item) for item in protocol["classifier_gate"]["dtype_devices"]]
    for kind, dtype_name, device in cases:
        label = kind + "_" + dtype_name + "_" + device
        try:
            if device == "cuda" and not torch.cuda.is_available():
                record = {"case": label, "status": "unavailable", "passed": False}
            else:
                if device == "cuda":
                    summary["cuda_device"] = torch.cuda.get_device_name()
                    summary["cuda_capability"] = list(torch.cuda.get_device_capability())
                checks = (population_case(dtype_name, device, protocol, parameters, raw)
                          if kind == "population" else classifier_case(dtype_name, device, protocol))
                record = {"case": label, "status": "evaluated", **checks}
        except Exception as error:
            record = {"case": label, "status": "failed", "passed": False,
                      "exception_type": type(error).__name__, "exception": str(error)}
        records.append(record)
        summary["elapsed_seconds"] = time.perf_counter() - started
        save_progress(output, summary, raw)
    identity_after = all(hashlib.sha256((protocol_path.parent / entry["path"]).read_bytes()).hexdigest()
                         == entry["sha256"] for entry in manifest["files"])
    summary.update({"complete": True, "frozen_identity_after": identity_after,
                    "passed": identity_after and all(record["passed"] for record in records),
                    "elapsed_seconds": time.perf_counter() - started})
    save_progress(output, summary, raw)
    print(json.dumps(summary, indent=2, allow_nan=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    result = run(arguments.protocol.resolve(), arguments.output)
    raise SystemExit(0 if result["passed"] else 2)
