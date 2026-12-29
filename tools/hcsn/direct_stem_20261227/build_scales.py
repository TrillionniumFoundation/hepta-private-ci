"""Materialize pure assigned event stems on CPU in isolated fresh processes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


def build_one(preset, output):
    from .program import build, compiler_source_hash

    started = time.perf_counter()
    manifest = build(preset, output, chunk_mib=8)
    if "torch" in sys.modules:
        raise RuntimeError("weight construction unexpectedly imported Torch")
    return {
        "preset": preset, "output": str(Path(output).resolve()),
        "counts": manifest["counts"],
        "manifest_sha256": hashlib.sha256((Path(output) / "manifest.json").read_bytes()).hexdigest(),
        "compiler_source_sha256": compiler_source_hash(),
        "construction_wall_seconds": time.perf_counter() - started,
        "python": platform.python_version(), "platform": platform.platform(),
        "process_id": os.getpid(), "torch_imported": False,
        "model_forward_calls": 0, "optimizer_steps": 0,
        "gpu_visibility": {key: os.environ.get(key) for key in
                           ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES")},
        "interpretation": "All F32 arrays assigned by the fixed analytic program; no task-quality claim.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--one", choices=("smoke", "0.1B", "0.5B", "1B"))
    args = parser.parse_args()
    root = Path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    if args.one:
        print(json.dumps(build_one(args.one, root / args.one)))
        return
    environment = dict(os.environ)
    for key in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES"):
        environment[key] = ""
    receipts = []
    for preset in ("smoke", "0.1B", "0.5B", "1B"):
        child = subprocess.run([sys.executable, "-m", __package__ + ".build_scales",
                                "--root", str(root), "--one", preset],
                               env=environment, check=True, capture_output=True, text=True)
        receipt = json.loads(child.stdout)
        receipts.append(receipt)
        (root / "construction_receipt.json").write_text(json.dumps(
            {"schema": "hepta.hcsn.direct-stem.cpu-construction.v1", "models": receipts},
            indent=2) + "\n")
        print(json.dumps(receipt), flush=True)
        if preset == "smoke":
            # A separate process validates the real Torch meta-to-CPU loading
            # contract before spending disk and time on the full-scale builds.
            smoke_code = (
                "import json,sys,torch; torch.set_num_threads(2); "
                "from tools.hcsn.direct_stem_20261227.consumer import load_direct_stem; "
                "model,receipt=load_direct_stem(sys.argv[1]); "
                "assert sum(p.numel() for p in model.parameters())==receipt['assigned_scalars']; "
                "print(json.dumps(receipt))")
            loaded = subprocess.run([sys.executable, "-c", smoke_code, str(root / preset)],
                                    env=environment, check=True, capture_output=True, text=True)
            smoke_receipt = json.loads(loaded.stdout)
            (root / "smoke_cpu_load.json").write_text(json.dumps(smoke_receipt, indent=2) + "\n")
            print(json.dumps({"smoke_cpu_load": smoke_receipt}), flush=True)


if __name__ == "__main__":
    main()
