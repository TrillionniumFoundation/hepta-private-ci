"""Audit archived SCAN C receipts; never contact a provider or open F data.

The r20 collectors, selection order and scalar-budget implementation remain
authoritative. This wrapper binds them and the existing 48 candidates to an
immutable continuation lock, then accepts only previously uncollected shards.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCK_SHA256 = "73252687b808ed0dfc936154cff567adbabc85c7e423b3718e400a4e84ca37d3"
R19 = Path("qualification/wsp_joint_20261214/cloud")
R20 = Path("qualification/wsp_r20_20261214/cloud")
SOURCE = Path("qualification/wsp_semantic_20261214/cloud")

if not __debug__:
    raise RuntimeError("The reused r20 checks require Python assertions")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_pins(root):
    raw = (HERE / "continuation_lock.json").read_bytes()
    require(digest(raw) == LOCK_SHA256, "Continuation lock changed")
    lock = json.loads(raw)
    for name, expected in lock["files"].items():
        path = root / name
        require(path.resolve().is_relative_to(root.resolve()), "Pin escapes checkout")
        require(digest(path.read_bytes()) == expected, "Pinned source or receipt changed: " + name)
    return lock


def audit(root, extras):
    root = root.resolve()
    lock = verify_pins(root)
    # Import only after all source dependencies have passed the lock.
    sys.path.insert(0, str(root / R20))
    core = importlib.import_module("inspect_arms")
    budget = importlib.import_module("budget")
    require(Path(core.__file__).resolve().parent == root / R20,
            "Verifier modules already loaded from another checkout; use a fresh process")
    protocol = json.loads((root / SOURCE / "scan_sharding_protocol.json").read_bytes())
    require(protocol["sources"] == core.SOURCES, "Original source grid changed")

    baseline_files = [root / R20 / "colab_5.json"]
    original, _ = core.inspect(baseline_files)
    require(canonical(original) == canonical(json.loads((root / R20 / "c_48.json").read_bytes())),
            "Archived C summary does not reproduce")
    baseline_budget = budget.analyze(baseline_files)
    require(baseline_budget == json.loads((root / R20 / "budget_48.json").read_bytes()),
            "Archived write-budget summary does not reproduce")

    extra_hashes = {}
    for path in extras:
        raw = path.read_bytes()
        extra_hashes[str(path.resolve())] = digest(raw)
        rows = json.loads(raw)
        require(isinstance(rows, list) and rows, "Supplement must be a nonempty receipt array")
        for row in rows:
            require(row.get("state") == "COLLECTED" and row.get("compute_succeeded") is True,
                    "Observations or incomplete jobs are not collected receipts")
            study = row.get("study") or {}
            shard = study.get("shard", {}).get("index")
            require(shard in original["missing"], "Duplicate or already archived shard")
            require(row.get("provider") == "colab" and study.get("device", {}).get("device") == "cuda"
                    and study["device"].get("name") == "Tesla T4", "CPU or other-device result cannot fill T4 ledger")
            require(row.get("source_sha256") == core.SOURCES[str(shard)], "Supplement source hash changed")
    files = baseline_files + extras
    report, receipt_set = core.inspect(files)
    write_budget = budget.analyze(files)
    records = core.read("scan_receipts.json") + receipt_set.items
    collected = [r for r in records if r.get("state") == "COLLECTED" and r.get("compute_succeeded")
                 and (r.get("study") or {}).get("shard")]
    cells = {c["key"]: digest(canonical(c)) for r in collected for c in r["study"]["candidates"]}
    require(len(cells) == report["candidates"], "Repeated candidate identity")
    require(all(cells.get(k) == h for k, h in lock["candidate_sha256"].items()),
            "A previously archived candidate changed")
    require(all(r["provider"] == "colab" and r["study"]["device"]["name"] == "Tesla T4"
                for r in collected), "Device identity differs from the T4 comparison")

    selection = None
    try:
        selection = core.freeze(files)
        require(not report["missing"] and report["candidates"] == protocol["candidate_count"],
                "Freezer accepted an incomplete comparison")
        freeze_reason = None
    except ValueError as error:
        if not report["missing"]:
            raise
        freeze_reason = str(error)
    # An input cannot be replaced between summary, budget and freeze checks.
    for name, expected in extra_hashes.items():
        require(digest(Path(name).read_bytes()) == expected, "Supplement changed during audit")
    verify_pins(root)

    states = {
        6: "REMOTE_TERMINAL observed; COLLECTED artifact not archived",
        7: "Earlier REQUEST_NOT_FOUND; later recovery timed out; registration unresolved",
    }
    continuation = [{
        "shard": i, "source_sha256": core.SOURCES[str(i)],
        "source_path": str(SOURCE / f"scan_shard_{i}.py"),
        "archived_observation": states[i],
        "original_request_id_in_checked_archive": False,
        "allowed_next_action": "reconcile original request, then inspect or collect it",
        "new_job_or_rerun_authorized_by_this_audit": False,
    } for i in report["missing"]]
    result = {
        "schema": "wsp.scan.continuation-audit.v1", "lock_sha256": LOCK_SHA256,
        "baseline_commit": lock["baseline_commit"], "upstream_commit": lock["upstream_commit"],
        "archived_summary_reproduced": True, "archived_budget_reproduced": True,
        "source_files_verified": 8, "pinned_files_verified": len(lock["files"]),
        "candidate_identity_sha256": digest(canonical(cells)),
        "shards": sorted(map(int, report["shards"])), "candidates": report["candidates"],
        "missing": report["missing"], "missing_candidate_records": 64 - report["candidates"],
        "archived_trajectories": 2 * len(collected), "planned_trajectories": 16,
        "unarchived_trajectories_are_not_a_request_to_recompute": True,
        "comparison": report, "write_budget": write_budget,
        "supplement_sha256": extra_hashes, "continuation": continuation,
        "selection_freezable": selection is not None, "freeze_refusal": freeze_reason,
        "proposed_selection_sha256": digest(core.canonical(selection)) if selection else None,
        "parameter_archives_verified": False, "provider_identity_attested": False,
        "F_examples_read": False, "F_predictions_evaluated": False,
        "private_checkpoint_read": False, "provider_calls": 0, "jobs_launched": 0,
    }
    return result, selection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", nargs="*", type=Path,
                        help="New collect_colab.py exports for shards 6 and 7 only")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--freeze", type=Path, help="Create a C selection only after all eight shards validate")
    args = parser.parse_args()
    try:
        result, selection = audit(args.root, args.receipts)
        if (args.require_complete or args.freeze) and selection is None:
            raise ValueError(result["freeze_refusal"])
        if args.freeze:
            with args.freeze.open("xb") as stream:
                stream.write(canonical(selection))
            result["frozen_selection_written"] = str(args.freeze)
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (AssertionError, ValueError, KeyError, OSError, TypeError) as error:
        print(json.dumps({"accepted": False, "error": str(error) or type(error).__name__,
                          "F_examples_read": False, "jobs_launched": 0}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
