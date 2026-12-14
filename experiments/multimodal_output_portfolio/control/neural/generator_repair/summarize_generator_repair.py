"""Descriptive compact view of the completed independent generator repair audit."""
import argparse
import hashlib
import json
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main(args):
    analysis = json.loads(Path(args.audit).read_text())
    original = json.loads(Path(args.result).read_text())
    if not analysis["complete"] or digest(args.result) != analysis["result_sha256"]:
        raise AssertionError("completed audit/result binding")
    names = ["seed", "mode", "arm", "split", "selected_epoch", "requests", "utility",
             "losses", "all4correct", "all4agree", "modality_full_factor_correctness",
             "modality_individual_factor_correctness", "auxiliary_factor_accuracy",
             "auxiliary_all3correct", "auxiliary_ce"]
    rows = [{k: row[k] for k in names if k in row} for row in analysis["heldout_rows"]]
    baselines = []
    for key, entry in original["original_baselines"].items():
        seed, mode = key.split("_", 1)
        for split in ("test", "ood"):
            v = entry["evaluation"][split]
            baselines.append({"seed": int(seed), "mode": mode, "split": split,
                              **{k: v[k] for k in names if k in v}})
    result = {"schema": "generator-repair-independent-descriptive-compact-v1",
              "source_sha256": digest(__file__), "audit_sha256": digest(args.audit),
              "result_sha256": digest(args.result), "complete": True,
              "modality_order": ["text", "audio", "image", "video"],
              "factor_order": ["a", "b", "c"], "test_means_iid": True,
              "unit": "Three paired pretrained base seeds per mode; no independent 18-model inference",
              "scope": analysis["scope"], "numeric_scope": analysis["numerical_scope"],
              "actual_runtime": analysis["actual_runtime"], "cost": analysis["cost"],
              "scientific_elapsed_seconds": analysis["scientific_elapsed_seconds"],
              "original_baselines": baselines, "heldout_rows": rows,
              "seed_groups": analysis["seed_groups"],
              "seed_contrast_groups": analysis["seed_contrast_groups"]}
    output = Path(args.output)
    output.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
    print(json.dumps({"path": str(output), "bytes": output.stat().st_size,
                      "sha256": digest(output), "source_sha256": digest(__file__)}))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("audit", "result", "output"):
        p.add_argument("--" + n, required=True)
    main(p.parse_args())
