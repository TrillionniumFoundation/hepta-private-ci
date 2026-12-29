"""Future metadata-only freezer. Missing actual provenance/pins cannot become runnable inputs."""
import argparse
from pathlib import Path
import sys

from .config import INPUT_SCHEMA, PROFILE, INPUT_FILES, COHORT_ROOT
from .io_bound import Budget, Writer, canonical, observe_for_input_freeze, read_pinned, sha, strict_json
from .binding import require, verify_provenance, verify_input_freeze, read_sources, verify_collection


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-bytes", type=int, required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--original-provenance", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    budget, writer = Budget(), None
    progress = {"phase": "metadata_admission", "observed_files": [], "input_rows": [],
        "first_error": None, "cleanup_errors": [], "complete": False,
        "tree_analysis_entries": 0, "model_entries": 0, "H_dispatches": 0}
    try:
        root, source_root = Path(args.input_root).resolve(strict=True), Path(args.source_root).resolve(strict=True)
        destination = Path(args.output).resolve(strict=False)
        require(not destination.is_relative_to(root) and not destination.is_relative_to(source_root),
                "freeze_output_outside_readonly_inputs")
        require(0 < args.source_freeze_bytes <= 131072, "source_freeze_cap")
        writer = Writer(destination, budget)
        source_pin = {"bytes": args.source_freeze_bytes, "sha256": args.source_freeze_sha256}
        source_freeze = strict_json(read_pinned(args.source_freeze, source_pin, budget))
        source_before, metadata = read_sources(source_root, source_freeze, budget)
        provenance_raw = observe_for_input_freeze(args.original_provenance, 131072, budget)
        provenance = verify_provenance(strict_json(provenance_raw))
        documents, pins, rows = {}, {}, progress["input_rows"]
        for name, maximum in INPUT_FILES:
            progress["phase"] = "observe_original:" + name
            raw = observe_for_input_freeze(root / name, maximum, budget)
            pin = {"bytes": len(raw), "sha256": sha(raw)}
            pins[name], documents[name] = pin, strict_json(raw)
            row = {"name": name, "relative_path": name, **pin,
                "original_remote_path": COHORT_ROOT + (
                    "/" if name in {"OUTER_RESULT.json", "ARTIFACT_INDEX.json"} else "/result/") + name}
            rows.append(row)
            progress["observed_files"].append(name)
        before_metadata = {r["path"]: r["metadata_before"] for r in budget.read_prefix if r["complete"]}
        progress["phase"] = "same_original_owner_joins"
        bindings = verify_collection(documents, pins,
            metadata["public_tree/COHORT_OWNER_CONFIG.json"], metadata["public_tree/DATA_LAW.json"])
        freeze = {"schema": INPUT_SCHEMA, "status": "FROZEN_ACTUAL_COHORT_INPUTS",
            "profile": PROFILE, "analysis_source_freeze": source_pin, "provenance": provenance,
            "provenance_local_observation_pin": {"bytes": len(provenance_raw), "sha256": sha(provenance_raw)},
            "files": rows, "only_metadata_and_identities_checked": True,
            "numeric_tree_analysis_already_executed": False}
        verify_input_freeze(freeze, source_pin)
        source_after, _ = read_sources(source_root, source_freeze, budget)
        require(source_after == source_before, "source_changed_during_metadata_freeze")
        read_pinned(args.source_freeze, source_pin, budget)
        read_pinned(args.original_provenance, freeze["provenance_local_observation_pin"], budget)
        for row in rows:
            read_pinned(root / row["name"], row, budget)
        for observed in budget.read_prefix:
            if observed["complete"] and observed["path"] in before_metadata:
                require(observed["metadata_before"] == before_metadata[observed["path"]],
                        "input_metadata_changed_during_freeze")
        require(not budget.cleanup_errors, "metadata_freeze_cleanup_error")
        progress["input_freeze_file"] = writer.json("INPUT_FREEZE.json", freeze, maximum=524288)
        progress["bindings"] = bindings
        progress["complete"] = True
    except BaseException as error:
        progress["first_error"] = budget.fail(progress["phase"], error)
    finally:
        progress["unprocessed_names"] = [name for name, _ in INPUT_FILES if name not in progress["observed_files"]]
        progress["budget"] = budget.snapshot()
        if writer is not None:
            progress["output_prefix"] = list(writer.files)
            try:
                progress["receipt_file"] = writer.json("INPUT_FREEZE_RECEIPT.json", progress, failure=True, maximum=524288)
            except BaseException as cleanup:
                progress["complete"] = False
                progress["cleanup_errors"].append({"phase": "freeze_receipt", "type": type(cleanup).__name__, "message": str(cleanup)[:1024]})
                if progress["first_error"] is None:
                    progress["first_error"] = budget.fail("freeze_receipt", cleanup)
        print(canonical({"complete": progress["complete"], "first_error": progress["first_error"],
            "cleanup_errors": progress["cleanup_errors"], "input_freeze_file": progress.get("input_freeze_file"),
            "receipt_file": progress.get("receipt_file"), "tree_analysis_entries": 0,
            "model_entries": 0, "H_dispatches": 0}).decode(), end="", flush=True)
    return 0 if progress["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
