"""Validate a separate NumPy replay against the immutable official FNO1d."""
import ast
import hashlib
import importlib.util
import io
import json
import os
import platform
import resource
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import scipy
import torch

from numpy_reference import forward, read_safe, rel_per_row


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def download(url, size, expected):
    req = urllib.request.Request(url, headers={"User-Agent": "Hepta-public-numerical-parity/1"})
    with urllib.request.urlopen(req, timeout=45) as response:
        data = response.read(size + 1)
    if len(data) != size or sha(data) != expected:
        raise ValueError("immutable public asset does not match protocol")
    return data


def main():
    here = Path(__file__).resolve().parent
    protocol_raw = (here / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    out = here / "result"
    out.mkdir(exist_ok=False)
    (out / "PROTOCOL.json").write_bytes(protocol_raw)
    wall0, cpu0 = time.monotonic(), time.process_time()
    raw = download(protocol["archive_url"], protocol["archive_size"], protocol["archive_sha256"])
    source = download(protocol["source_url"], protocol["source_size"], protocol["source_sha256"])
    # The reviewed upstream module has only its license, imports and classes.
    for item in ast.parse(source).body:
        if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str):
            continue
        if not isinstance(item, (ast.Import, ast.ImportFrom, ast.ClassDef)):
            raise ValueError("unexpected upstream module-level execution")
    source_path = out / "official_fno.py"
    source_path.write_bytes(source)
    paths = ["data/burgers/inputs.npz", "data/burgers/targets/E.npz", "models/burgers/architecture.json"]
    paths += ["models/burgers/" + name + ".safetensors" for name in protocol["checkpoint_names"]]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive entries")
        for path in paths:
            target = out / "public_inputs" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read("HypoLoop/" + path))
    root = out / "public_inputs"
    architecture = json.loads((root / "models/burgers/architecture.json").read_text())
    if architecture["model_kwargs"] != {"num_channels": 1, "modes": 12, "width": 20, "initial_step": 10}:
        raise ValueError("unexpected published FNO architecture")
    with np.load(root / "data/burgers/inputs.npz", allow_pickle=False) as z:
        ids, x, grid = z["ids"].tolist(), z["x"], z["grid"]
    with np.load(root / "data/burgers/targets/E.npz", allow_pickle=False) as z:
        e_ids, targets = z["ids"].tolist(), z["y"]
    assert len(ids) == protocol["all_inputs"] and len(e_ids) == protocol["published_E_inputs"]
    assert x.ndim == 3 and x.shape[-1] == architecture["model_kwargs"]["initial_step"]
    idx = {value: i for i, value in enumerate(ids)}
    assert len(idx) == len(ids)
    e = np.array([idx[value] for value in e_ids])
    torch.set_num_threads(protocol["execution"]["torch_threads"])
    torch.set_num_interop_threads(1)
    torch.manual_seed(protocol["execution"]["seed"])
    torch.use_deterministic_algorithms(True)
    spec = importlib.util.spec_from_file_location("pinned_official_fno", source_path)
    official = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(official)
    tx = torch.from_numpy(np.asarray(x, np.float32))
    tg = torch.from_numpy(np.broadcast_to(np.asarray(grid, np.float32)[None, :, None], (*x.shape[:2], 1)).copy())
    threshold = protocol["decision_fixed_before_original_pytorch_replay"]
    rows, predictions = [], {"ids": np.asarray(ids)}
    for name in protocol["checkpoint_names"]:
        weights, weight_sha = read_safe(root / "models/burgers" / (name + ".safetensors"))
        model = official.FNO1d(**architecture["model_kwargs"])
        model.load_state_dict({key: torch.from_numpy(value.copy()) for key, value in weights.items()}, strict=True)
        model.eval()
        twall, tcpu = time.monotonic(), time.process_time()
        with torch.inference_mode():
            original = model(tx, tg).squeeze(-1).squeeze(-1).numpy()
        torch_time = {"wall_seconds": time.monotonic() - twall, "cpu_seconds": time.process_time() - tcpu}
        nwall, ncpu = time.monotonic(), time.process_time()
        independent = forward(weights, x, grid)
        numpy_time = {"wall_seconds": time.monotonic() - nwall, "cpu_seconds": time.process_time() - ncpu}
        assert original.shape == independent.shape == x.shape[:2]
        finite = bool(np.isfinite(original).all() and np.isfinite(independent).all())
        diff = float(np.max(np.abs(original.astype(float) - independent.astype(float))))
        torch_metric = float(rel_per_row(original[e], targets).mean())
        numpy_metric = float(rel_per_row(independent[e], targets).mean())
        metric_diff = abs(torch_metric - numpy_metric)
        passed = finite and diff <= threshold["maximum_absolute_prediction_difference"] and metric_diff <= threshold["maximum_mean_relative_l2_difference_on_E"]
        rows.append({"checkpoint": name, "sha256": weight_sha, "max_prediction_difference": diff,
                     "torch_E_mean_relative_l2": torch_metric, "numpy_E_mean_relative_l2": numpy_metric,
                     "metric_difference": metric_diff, "all_finite": finite, "passed": passed,
                     "torch_forward_cost": torch_time, "numpy_forward_cost": numpy_time})
        predictions[name + "_torch"] = original
        predictions[name + "_numpy"] = independent
    np.savez_compressed(out / "predictions.npz", **predictions)
    result = {"schema": protocol["schema"], "protocol_sha256": sha(protocol_raw),
              "official_source_sha256": sha(source), "archive_sha256": sha(raw),
              "all_passed": all(row["passed"] for row in rows), "comparisons": rows,
              "measured_wall_seconds": time.monotonic() - wall0, "measured_cpu_seconds": time.process_time() - cpu0,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "torch": torch.__version__, "numpy": np.__version__, "scipy": scipy.__version__,
              "python": sys.version, "platform": platform.platform(),
              "commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
              "new_training_steps": 0, "new_llm_calls": 0, "published_previously_observed_E": True}
    (out / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    inventory = {str(p.relative_to(out)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                 for p in out.rglob("*") if p.is_file()}
    (out / "MANIFEST.json").write_text(json.dumps(inventory, indent=2) + "\n")
    print("HEPTA_PUBLIC_PARITY_RESULT=" + json.dumps(result, allow_nan=False))
    if not result["all_passed"]:
        raise ArithmeticError("original-framework parity failed fixed tolerances")


if __name__ == "__main__":
    main()
