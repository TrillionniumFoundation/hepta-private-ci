"""Isolate the observed hidden mismatch without changing weights or tolerances."""
import argparse
import gc
import json
from pathlib import Path

import numpy as np

from compile_weights import digest
from evaluate import fixture
from runtime import DirectStemRuntime
from structured_model import load_structured


def diagnose(parent, structured, output):
    import torch

    target = Path(output)
    if target.exists():
        raise FileExistsError(target)
    torch.set_num_threads(4)
    torch.set_grad_enabled(False)
    torch.backends.cuda.matmul.allow_tf32 = False
    runtime = DirectStemRuntime(parent, "cuda")
    dense = runtime.model
    fast, manifest = load_structured(structured, "cuda")
    assert manifest["parent_identity"] == runtime.identity
    values = torch.from_numpy(fixture()).to("cuda")

    def difference(left, right):
        return float((left - right).abs().max().item())

    def summary(left, right):
        delta = (left["hidden"] - right["hidden"]).abs()
        return {"hidden_max_difference": float(delta.max().item()),
                "maximum_at": [int(x) for x in np.unravel_index(int(delta.argmax().item()), tuple(delta.shape))],
                "rules_max_difference": difference(left["heads"]["rules"], right["heads"]["rules"]),
                "state_max_difference": max(difference(a, b) for x, y in zip(left["state"], right["state"]) for a, b in zip(x, y))}

    with torch.inference_mode():
        original = dense(values, return_edit_cache=True)
        candidate = fast(values, return_edit_cache=True)
        layers = []
        for i, block in enumerate(fast.blocks):
            left, right = original["cache"]["blocks"][i], candidate["cache"]["blocks"][i]
            row = {"layer": i, "input_rms_min": float(left["input"].square().mean(-1).sqrt().min().item()),
                   "input_rms_max": float(left["input"].square().mean(-1).sqrt().max().item())}
            for name in ("input", "normalized_input", "drive_pre", "time_pre", "gate_pre",
                         "b", "ready", "gate", "mix", "out_linear", "output"):
                row[name + "_difference"] = difference(left[name], right[name])
            for site in ("drive", "time", "gate"):
                row[site + "_same_input_error"] = difference(
                    getattr(block, site)(left["normalized_input"]), left[site + "_pre"])
            row["out_same_input_error"] = difference(block.out(left["mix"]), left["out_linear"])
            layers.append(row)
        report = {"schema": "hcsn.structured.hidden-mismatch-diagnosis.v1",
                  "parent_identity": runtime.identity, "structured_identity": manifest["identity"],
                  "config": manifest["config"], "original_factorization": summary(original, candidate),
                  "layers": layers, "source_sha256": digest(Path(__file__)),
                  "disk_weights_modified": False, "training_or_fitting": False,
                  "experimental_forward_ablations_only": True}
        original["cache"] = None
        candidate["cache"] = None
        gc.collect()
        saved = [{site: getattr(block, site) for site in ("drive", "time", "gate", "out")} for block in fast.blocks]
        alternate = [(torch.zeros((16, dense.config.width), device="cuda"),
                      torch.zeros((16, dense.config.width), device="cuda")) for _ in dense.blocks]
        dense_alternate = dense(values, state=alternate)
        for label, replacements in (("fft_with_original_dense_out", ("out",)),
                                    ("factored_out_with_original_dense_dct", ("drive", "time", "gate"))):
            for i, block in enumerate(fast.blocks):
                for site, module in saved[i].items():
                    setattr(block, site, getattr(dense.blocks[i], site) if site in replacements else module)
            report[label] = summary(original, fast(values))
            report[label + "_alternate"] = summary(dense_alternate, fast(values, state=alternate))
        for i, block in enumerate(fast.blocks):
            for site, module in saved[i].items():
                setattr(block, site, module)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "layers"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--structured", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    diagnose(args.parent, args.structured, args.output)
