"""Preregistered bounded frozen-generator entropic continuation experiment."""

import argparse
import json
import platform
import resource
import sys
import time
from pathlib import Path

import numpy as np

import canonical_generator as canonical
from evaluate import evaluate_dataset
from experiment_io import ACTUAL_STRATEGIES
from experiment_io import SEEDS
from experiment_io import STRATEGIES
from experiment_io import load_confirmation
from experiment_io import load_npz
from experiment_io import load_split
from experiment_io import sha256
from experiment_io import verify_inputs
from experiment_io import write_json
from selection import fit_and_select


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    source = Path(__file__).resolve().parent
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    manifest = json.loads((args.output / "SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["source_files"].items():
        if sha256(source / name) != expected:
            raise ValueError("Pre-run source seal changed: " + name)
    if sha256(args.inputs / "RESTORE_RECEIPT.json") != manifest["restore_receipt_sha256"]:
        raise ValueError("Restored identity seal changed")
    verify_inputs(args.inputs, protocol)
    write_json(args.output / "STATUS.json", {"stage": "train_and_validation", "complete": False})
    model, helper = canonical.load_pinned(args.inputs)
    weights = {seed: model.load_weights(args.inputs / "old_bundle/run/training" / ("seed_" + str(seed)) / "joint.npz")
               for seed in SEEDS}
    train = load_npz(args.inputs / "old_bundle/data/train.npz")
    validation = load_split(args.inputs, "validation")
    selection, qualification = fit_and_select(model, helper, weights, args.inputs, args.output, train, validation)
    if sha256(args.output / "selected_policies.json") != json.loads((args.output / "SELECTION_SEAL.json").read_text())["selected_policies_sha256"]:
        raise ValueError("Postselection policy identity changed")
    write_json(args.output / "STATUS.json", {"stage": "historical_evaluation", "complete": False})
    test = load_split(args.inputs, "test")
    if len(test["id"]) != 360 or set(test["id"]) & (set(train["id"]) | set(validation["id"])):
        raise ValueError("Original test split changed")
    test_results = evaluate_dataset(model, weights, selection, test, "historical_test360", 1, args.output)
    confirmation = load_confirmation(args.inputs)
    if len(confirmation["id"]) != 3823 or len(set(confirmation["id"])) != 3823:
        raise ValueError("Historical confirmation population changed")
    confirmation_results = evaluate_dataset(model, weights, selection, confirmation, "historical_confirmation3823", 2, args.output)
    forced = [record for seed in qualification.values() for task in seed.values() for record in task["rows"]]
    actual_count = test_results["actual_rollouts"] + confirmation_results["actual_rollouts"]
    if actual_count != 50196:
        raise AssertionError("Actual rollout population incomplete")
    write_json(args.output / "SUMMARY.json", {
        "complete": True, "eta": canonical.ETA, "fixed_generator_seeds": SEEDS,
        "generator_updated": False, "scope": "Two-output frozen-generator control on historical datasets",
        "test": test_results["contrasts"], "confirmation": confirmation_results["contrasts"],
        "actual_rollouts": actual_count,
        "actual_rollout_model_macs": test_results["actual_rollout_model_macs"] + confirmation_results["actual_rollout_model_macs"],
        "qualification_forced_rollouts": sum(row["forced_rollouts"] for row in forced),
        "qualification_executed_model_macs": sum(row["executed_model_macs"] for row in forced),
        "qualification_max_moment_difference": max(row["max_moment_absolute_difference"] for row in forced),
        "offline_enumeration_work": canonical.WORK,
        "cost_limits": "Deployment utility bills actual base/refiner/controller dense MACs. Offline enumeration, ridge fitting, resampling and artifact I/O are research compute, reported separately through work counts and total CPU/wall/RSS; no claim of zero evaluation cost.",
        "runtime": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
                    "wall_seconds": time.monotonic() - started,
                    "cpu_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                    "maximum_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}})
    write_json(args.output / "ARRAY_AXES.json", {
        "law": {"axes": "strategy,row; route_mass additionally route", "strategies": STRATEGIES, "routes": canonical.ROUTES},
        "actual": {"axes": "strategy,row; image additionally 64 pixels; trace additionally 2 decisions and scores additionally 2 action scores",
                   "strategies": ACTUAL_STRATEGIES, "routes": canonical.ROUTES, "trace_actions": ("STOP", "T", "I"),
                   "missing_trace": "token/action=-1, other fields zero; trace_length and trace_score_count delimit valid entries",
                   "forced_stop": "Original source flag means both refinements completed, not a budget error"},
        "bootstrap": {"axes": "1000 paired row draws,3 contrasts", "contrast_order": list(test_results["contrasts"])}})
    write_json(args.output / "STATUS.json", {"stage": "complete", "complete": True})
    print("COMPLETE", actual_count, "actual token/pixel outputs", flush=True)


if __name__ == "__main__":
    main()
