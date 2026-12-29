"""Validate fitted candidate routing against actual lazy execution before test."""
import argparse
import json
from pathlib import Path

import numpy as np

import infer_qvi_policy as infer
import joint_model as model
from fit_visible_policy import sha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--policy-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    selection = json.loads((args.policy_directory/"selection.json").read_text())
    summary = json.loads((args.run/"run_summary.json").read_text())
    checkpoint = args.run/"checkpoint.npz"
    if sha(checkpoint) != selection["model_checkpoint_sha256"]:
        raise ValueError("checkpoint changed")
    parameters, mean = infer.load_model(checkpoint, summary["arm"])
    with np.load(args.run/"validation.npz", allow_pickle=False) as data:
        observed, outputs = data["observed"].copy(), data["outputs"].copy()
    path = args.policy_directory/selection["validation_laws_path"]
    if sha(path) != selection["validation_laws_sha256"]:
        raise ValueError("validation law bytes changed")
    with np.load(path, allow_pickle=False) as data:
        expected_exits, expected_work = data["exits"].copy(), data["work"].copy()
    results = []
    for j, candidate in enumerate(selection["candidates"]):
        if candidate["kind"] == "dynamic":
            policy = args.policy_directory/candidate["policy_path"]
            if sha(policy) != candidate["policy_sha256"]:
                raise ValueError("policy changed")
            critics, _ = infer.load_policy(policy, checkpoint)
            actual = infer.infer_dynamic(parameters, mean, observed, critics)
        else:
            depth = 0 if candidate["kind"] == "direct" else candidate["static_depth"]
            actual = infer.infer_static(parameters, mean, summary["arm"], observed, depth)
        reference = outputs[np.arange(len(observed)), expected_exits[j]]
        depths = np.asarray(model.DEPTHS)[expected_exits[j]]
        maximum = float(np.max(np.abs(actual["outputs"]-reference)))
        if (not np.array_equal(actual["exit_depth"], depths)
                or not np.array_equal(actual["charged_work"], expected_work[j]) or maximum > 2e-11):
            raise AssertionError({"candidate": candidate["candidate_id"], "maximum_output_error": maximum})
        p, image = model.probabilities(actual["outputs"][:, None])
        rp, ri = model.probabilities(reference[:, None])
        if not np.array_equal(np.rint(255*image), np.rint(255*ri)):
            raise AssertionError("quantized images changed between counterfactual and actual execution")
        results.append({"candidate_id": candidate["candidate_id"], "rows": len(observed),
                        "maximum_output_error": maximum, "maximum_probability_error": float(np.max(np.abs(p-rp))),
                        "exact_exit_and_work": True, "exact_quantized_image": True,
                        "actual_qvi_tick_examples": actual["qvi_tick_examples"],
                        "actual_controller_calls": int(actual["controller_calls"].sum())})
    result = {"selection_sha256": sha(args.policy_directory/"selection.json"),
              "checkpoint_sha256": sha(checkpoint), "candidates": results, "confirmation_read": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
