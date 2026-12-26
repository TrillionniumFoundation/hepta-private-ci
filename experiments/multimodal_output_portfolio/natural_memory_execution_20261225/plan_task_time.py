"""Use one retained qualification for the fixed smaller execution tasks."""
import argparse
import json
import math
from pathlib import Path
from execution_binding import checked_json, identity, verify_files


def plan(root, manifest_sha256):
    root = Path(root)
    manifest = checked_json(root/"FILE_MANIFEST.json", manifest_sha256)
    verify_files(root, manifest["files"])
    required = {"RESULT.json", "ADMISSION.json", "POOLED.json", "ARCHIVE_CHECK.json"}
    if not required <= set(manifest["files"]) or "FAILURE.json" in manifest["files"]:
        raise ValueError("Complete original unified qualification required")
    result, admission, pooled, archive = (
        json.loads((root/name).read_bytes())
        for name in ("RESULT.json", "ADMISSION.json", "POOLED.json", "ARCHIVE_CHECK.json"))
    if (result["passed"] is not True or pooled["status"] != "passed" or archive["passed"] is not True
            or admission["execution_io_qualification"]["passed"] is not True):
        raise ValueError("Unified qualification has not passed")
    measured = result["seconds"]
    keys = ("legacy_actual_tree", "memory_actual_tree", "actual_score", "soft_tree_and_reward",
            "one_full_backward", "two_actual_tree_writes")
    if any(type(measured[k]) not in (int, float) or not math.isfinite(measured[k]) or measured[k] < 0 for k in keys):
        raise ValueError("Finite same-shape measured qualification times required")
    actual = max(measured["legacy_actual_tree"], measured["memory_actual_tree"])
    estimates = {"prepare": 2*(8*measured["soft_tree_and_reward"]+16*measured["one_full_backward"])+90,
        "candidate": 2*(8*(actual+measured["actual_score"])+8*measured["soft_tree_and_reward"]
                          +4*measured["two_actual_tree_writes"])+90}
    keys = ("freeze_commit", "source_manifest_sha256", "environment_lock_sha256",
            "execution_freeze_commit", "execution_manifest_sha256")
    return {"schema": "natural-memory-candidate-time-admission-v1",
        **{key: admission[key] for key in keys}, "qualification_manifest_sha256": manifest_sha256,
        "measurements": measured, "estimated_seconds": estimates,
        "all_roles_admitted": all(t <= 500 for t in estimates.values()),
        "admission_threshold_seconds": 500, "native_wall_seconds": 600,
        "native_cpu_soft_seconds": 550, "native_cpu_hard_seconds": 560,
        "cooperative_seconds_from_entry": 520,
        "factor_two_and_90_seconds_reserve_are_scheduling_assumptions": True,
        "worst_case_wall_or_cpu_bound_proved": False,
        "on_rejection": "Preserve the receipt; revise only execution partition before scientific tasks"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("qualification-root", "qualification-manifest-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    result = plan(args.qualification_root, args.qualification_manifest_sha256)
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with open(args.output, "xb") as stream:
        stream.write(raw)
    print(json.dumps(identity(raw), sort_keys=True))
