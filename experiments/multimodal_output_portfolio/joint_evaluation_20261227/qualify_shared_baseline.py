"""Qualify the parity comparator and both original-RN bridges on original training."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import numpy as np

import evaluate_joint as joint_eval
import verify_shared_baseline as parity


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def qualify(args):
    started = time.monotonic()
    records = {}
    last_moment, last_ids = None, None
    for seed in parity.SEEDS:
        options = SimpleNamespace(r2_source=args.r2_source, r2_method=args.r2_method,
                                  joint_source=args.joint_source, input_root=args.input_root,
                                  legacy_source=args.legacy_source, seed=seed,
                                  candidate_dir=args.candidate_root / ("r3_seed" + str(seed)) / "result")
        context = joint_eval.load_context(options)
        candidates, seal, data = joint_eval.load_candidates(options, context)
        direct, bridged = [], []
        for first in range(0, len(data["id"]), 32):
            last = min(first + 32, len(data["id"]))
            x, target, label = data["x"][first:last], data["target"][first:last], data["label"][first:last]
            tree = context.model.forward_tree(x)
            rewards = context.model.offline_rewards(tree, target, label)
            direct.append(context.model.canonical.score(tree, rewards, policy=context.model.incumbent))
            full = joint_eval.exact_batch(context, candidates, seal["margin"], x, target, label)
            bridged.append({field: value[-1] for field, value in full.items()})
        left = {field: np.concatenate([chunk[field] for chunk in direct]) for field in parity.FIELDS}
        right = {field: np.concatenate([chunk[field] for chunk in bridged]) for field in parity.FIELDS}
        checks = {field: parity.compare_field(left[field], right[field], data["id"]) for field in parity.FIELDS}
        records[str(seed)] = {"rows": len(data["id"]), "checks": checks,
                              "candidate_seal_sha256": digest(options.candidate_dir / "CANDIDATE_SEAL.json"),
                              "training_array_identities": seal["training_array_identities"]}
        last_moment, last_ids = left["moment"], data["id"]
    changed = last_moment.copy()
    changed[7] += 1e-6
    perturbation = parity.compare_field(last_moment, changed, last_ids)
    if perturbation["passed"] or perturbation["failed_rows"] != 1 or perturbation["first_failed_row_ids"] != [int(last_ids[7])]:
        raise AssertionError("Comparator failed to reject a changed real-row moment")
    rejection_checks = {}
    nonfinite = last_moment.copy()
    nonfinite[0] = np.nan
    for label, bad in (("nonfinite", nonfinite), ("different_shape", last_moment[:-1])):
        try:
            parity.compare_field(last_moment, bad, last_ids)
        except ValueError:
            rejection_checks[label] = True
        else:
            raise AssertionError("Comparator accepted " + label)
    passed = all(check["passed"] for seed in records.values() for check in seed["checks"].values())
    result = {"schema": "hepta.ndu.shared-baseline-qualification.v1", "passed": passed,
              "scope": "All1078 original training rows, all3 checkpoints, independent calls through R2 canonical and frozen R3 evaluation bridge. This is not the new benchmark acceptance.",
              "absolute_tolerance": parity.TOLERANCE, "records": records,
              "single_changed_real_row_rejected": perturbation, "malformed_arrays_rejected": rejection_checks,
              "new_dataset_parsed": False, "wall_seconds": time.monotonic() - started,
              "source_sha256": {name: digest(Path(__file__).with_name(name)) for name in
                                 ("qualify_shared_baseline.py", "verify_shared_baseline.py", "evaluate_joint.py")}}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": passed, "output": str(args.output), "wall_seconds": result["wall_seconds"]}), flush=True)
    if not passed:
        raise SystemExit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r2-source", type=Path, required=True)
    parser.add_argument("--r2-method", type=Path, required=True)
    parser.add_argument("--joint-source", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--legacy-source", type=Path, required=True)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    qualify(parser.parse_args())
