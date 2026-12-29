"""Prospective resource estimate from the source/env-bound synthetic qualification.

This is a conservative scheduling heuristic, never a worst-case time proof.
It reads retained numeric receipts only and does not import Torch or decode media.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


def plan(root, manifest_sha256):
    root = Path(root)
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("Complete qualification manifest hash")
    manifest = json.loads(raw)
    for name, identity in manifest["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Relative qualification path")
        words = (root/path).read_bytes()
        if {"bytes": len(words), "sha256": hashlib.sha256(words).hexdigest()} != identity:
            raise ValueError("Qualification original changed")
    result = json.loads((root/"RESULT.json").read_bytes())
    pooled = json.loads((root/"POOLED.json").read_bytes())
    archive = json.loads((root/"ARCHIVE_CHECK.json").read_bytes())
    admission = json.loads((root/"ADMISSION.json").read_bytes())
    if result["passed"] is not True or pooled["status"] != "passed" or archive["passed"] is not True:
        raise ValueError("Both complete source-bound qualifications must pass")
    times = result["seconds"]
    names = ("legacy_actual_tree", "memory_actual_tree", "actual_score", "soft_tree_and_reward",
             "one_full_backward", "two_actual_tree_writes")
    if any(type(times[n]) not in (float, int) or not math.isfinite(times[n]) or times[n] < 0 for n in names):
        raise ValueError("Finite actual timing measurements")
    generation = max(times["legacy_actual_tree"], times["memory_actual_tree"])
    estimates = {
        "prepare": 2*(8*times["soft_tree_and_reward"]+16*times["one_full_backward"])+90,
        "train": 2*(64*(generation+times["actual_score"])+56*times["soft_tree_and_reward"]
                     +32*times["two_actual_tree_writes"])+90,
        "eval": 2*(64*(generation+times["actual_score"])+56*times["soft_tree_and_reward"]
                    +32*times["two_actual_tree_writes"])+90,
    }
    return {"schema": "natural-memory-prospective-time-admission-v1",
            "qualification_manifest_sha256": manifest_sha256,
            "source_manifest_sha256": admission["source_manifest_sha256"],
            "environment_lock_sha256": admission["environment_lock_sha256"],
            "freeze_commit": admission["freeze_commit"], "measurements": times,
            "estimated_seconds": estimates, "admission_threshold_seconds": 500,
            "all_phases_admitted": all(t <= 500 for t in estimates.values()),
            "native_hard_seconds_each": 600, "cooperative_work_seconds": 570,
            "measured_basis_is_synthetic_same_shapes": True,
            "factor_two_and_90_seconds_reserve_are_scheduling_assumptions": True,
            "worst_case_wall_time_proved": False,
            "on_rejection": "Preserve this receipt; revise only execution partition before private study, never truncate cohort"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--qualification-root", required=True)
    parser.add_argument("--qualification-manifest-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = plan(args.qualification_root, args.qualification_manifest_sha256)
    with open(args.output, "x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
