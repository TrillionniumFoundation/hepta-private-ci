"""Bound the exact objective error of two previously saved coefficient files."""
import argparse
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import resource
import time
import traceback
import numpy as np
import core
from core import BITS, GATE_SCALE, gradient_bounds


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def serialize(value):
    if isinstance(value, Fraction):
        output = {"numerator": str(value.numerator), "denominator": str(value.denominator)}
        for name, rounding in [("decimal_lower", ROUND_FLOOR), ("decimal_upper", ROUND_CEILING)]:
            with localcontext() as context:
                context.prec, context.rounding = 24, rounding
                output[name] = str(Decimal(value.numerator) / Decimal(value.denominator))
        return output
    if isinstance(value, dict):
        return {str(key): serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    arguments = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = Path(arguments.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.fixed-logit-strict-gradient.v1", "status": "started",
              "new_fits": 0, "new_candidate_selections": 0, "paths": {},
              "bits": BITS, "python": platform.python_version(), "numpy": np.__version__,
              "scope": "exact real objective on frozen Q24 gates and saved dyadic coefficients"}
    try:
        if Path(core.__file__).resolve() != root / "core.py":
            raise ValueError("interval module outside frozen source directory")
        manifest = json.loads((root / "FROZEN_MANIFEST.json").read_text())
        result["manifest_sha256"] = digest(root / "FROZEN_MANIFEST.json")
        for name, entry in manifest["files"].items():
            path = root / name
            if path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]:
                raise ValueError("source or input identity mismatch: " + name)
        with np.load(root / "input/train_only.npz", allow_pickle=False) as arrays:
            if sorted(arrays.files) != ["gates", "ids", "labels"]:
                raise ValueError("train-only schema mismatch")
            gates, labels, ids = [arrays[key].copy() for key in ("gates", "labels", "ids")]
        if gates.shape != (1347, 8) or gates.dtype.kind not in "iu":
            raise ValueError("Q24 gate schema mismatch")
        if labels.shape != (1347,) or labels.dtype.kind not in "iu" or np.any((labels < 0) | (labels > 9)):
            raise ValueError("labels mismatch")
        if ids.shape != (1347,) or ids.dtype.kind not in "iu" or len(np.unique(ids)) != 1347:
            raise ValueError("original sample IDs mismatch")
        if np.any(gates < 0) or np.any(gates > GATE_SCALE) or np.any(gates.sum(axis=1) != GATE_SCALE):
            raise ValueError("Q24 partition mismatch")
        for name in ("central", "logical_shards"):
            path = root / ("input/" + name + "_B.npy")
            coefficients = np.load(path, allow_pickle=False)
            if coefficients.shape != (8, 10) or coefficients.dtype != np.dtype("<f8") or not np.all(np.isfinite(coefficients)):
                raise ValueError("saved coefficient schema mismatch")
            path_start = time.monotonic()
            bounds = gradient_bounds(gates, labels, coefficients, deadline=start + 180)
            bounds["B_file_sha256"] = digest(path)
            bounds["wall_seconds"] = time.monotonic() - path_start
            result["paths"][name] = serialize(bounds)
            (output / "checkpoint.json").write_text(json.dumps(result, indent=2) + "\n")
        for name, entry in manifest["files"].items():
            if digest(root / name) != entry["sha256"]:
                raise ValueError("postrun source or input changed: " + name)
        result["status"] = "completed"
    except Exception as error:
        result["status"] = "failed"
        result["error_type"] = type(error).__name__
        result["error"] = str(error)
        result["traceback"] = traceback.format_exc()
    result["wall_seconds"] = time.monotonic() - start
    result["cpu_seconds"] = time.process_time() - cpu
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"],
                      "result_sha256": digest(output / "result.json")}))
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
