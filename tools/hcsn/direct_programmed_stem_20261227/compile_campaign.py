"""Materialize three CPU-authored models and CPU patches, without GPU imports."""
import argparse
import json
from pathlib import Path
import sys

from compile_weights import canonical, compile_model
from edit_rules import compile_discount_patch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--presets", nargs="+", default=["0.1B", "0.5B", "1B"])
    args = parser.parse_args()
    root = Path(args.root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    entries = []
    for preset in args.presets:
        name = preset.replace(".", "p")
        model = compile_model(preset, root / "models" / name)
        patch = compile_discount_patch(root / "models" / name, root / "patches" / name)
        if "torch" in sys.modules:
            raise RuntimeError("CPU construction unexpectedly imported the GPU evaluation stack")
        entry = {"preset": preset, "directory": str(root / "models" / name),
                 "model_identity": model["identity"], "parameters": model["total_parameters"],
                 "tensor_payload_bytes": model["tensor_payload_bytes"],
                 "patch_directory": str(root / "patches" / name), "patch_identity": patch["identity"],
                 "construction_seconds": model["construction_seconds"],
                 "torch_imported_during_construction": False}
        entries.append(entry)
        print(json.dumps(entry), flush=True)
    result = {"schema": "hepta.hcsn.direct-programmed-campaign.v1", "models": entries,
              "construction_device": "cpu", "optimizer_steps": 0, "gpu_weight_updates": 0,
              "training_examples": 0, "model_quality_evaluated_here": False}
    (root / "CONSTRUCTION.json").write_bytes(canonical(result) + b"\n")


if __name__ == "__main__":
    main()
