#!/usr/bin/env python3
"""CPU fixtures only; no checkpoint loading or scientific data generation."""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"


def main(args):
    started = time.perf_counter()
    output = Path(args.output).resolve()
    if output.exists():
        raise ValueError("engineering output must be absent")
    output.parent.mkdir(parents=True, exist_ok=True)
    result = {"complete": False, "scope": "CPU engineering fixtures only",
              "scientific_training_executed": False, "scientific_data_or_checkpoints_opened": False,
              "source_manifest_sha256": args.source_manifest_sha256}
    try:
        bundle = Path(args.bundle).resolve()
        path = bundle / "source_manifest.json"
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        if digest(path) != args.source_manifest_sha256:
            raise ValueError("source manifest mismatch")
        manifest = json.loads(path.read_text())
        for role, entry in manifest["sources"].items():
            if Path(entry["file"]).name != entry["file"]:
                raise ValueError("source basename required")
            p = bundle / entry["file"]
            if digest(p) != entry["sha256"] or p.stat().st_size != entry["bytes"]:
                raise ValueError("source binding mismatch: " + role)
            if p.suffix == ".py":
                ast.parse(p.read_text(), filename=p.name)
        import numpy
        import torch
        if torch.__version__ != args.expected_torch or numpy.__version__ != args.expected_numpy:
            raise ValueError("CPU dependency version mismatch")
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        if torch.get_default_dtype() != torch.float32:
            raise ValueError("float32 default required")
        result["runtime"] = {"torch": torch.__version__, "numpy": numpy.__version__, "python": sys.version,
                             "device": "cpu", "threads": torch.get_num_threads(),
                             "deterministic": torch.are_deterministic_algorithms_enabled()}
        runner_path = bundle / manifest["sources"]["runner"]["file"]
        spec = importlib.util.spec_from_file_location("projection_cpu_driver_runner", runner_path)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        args.source_manifest = str(path)
        modules, _, _ = runner.load_sources(args)
        result["checks"] = modules["preflight"].run(modules["base"], modules["helper"], modules["contract"],
                                                   modules["projection"], torch.device("cpu"))
        result["complete"] = bool(result["checks"]["complete"])
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    result["elapsed_seconds_before_receipt_write"] = time.perf_counter() - started
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": result["complete"], "output": str(output),
                      "observed_completion_seconds": time.perf_counter() - started,
                      "scientific_training_executed": False}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bundle", required=True)
    p.add_argument("--source-manifest-sha256", required=True)
    p.add_argument("--expected-torch", required=True)
    p.add_argument("--expected-numpy", required=True)
    p.add_argument("--output", required=True)
    raise SystemExit(main(p.parse_args()))
