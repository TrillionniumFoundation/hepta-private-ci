"""One saved-data analysis entry. Source-only until actual input freeze is supplied."""
import argparse
from pathlib import Path
import sys

from .config import SCHEMA, PROFILE, EXACT_COUNTS, SNAPSHOTS, INPUT_FILES
from .io_bound import Budget, Writer, canonical, read_pinned, sha, strict_json
from .binding import require, verify_input_freeze, read_sources, verify_collection
from .validate import Comparisons
from .analysis import analyze


def forbidden_modules():
    prefixes = ("torch", "numpy", "public_cohort", "natural_fixed",
                "experiments.multimodal_output_portfolio", "tools.hcsn")
    return sorted(name for name in sys.modules if any(name == p or name.startswith(p + ".") for p in prefixes))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-bytes", type=int, required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--input-freeze", required=True)
    parser.add_argument("--input-freeze-bytes", type=int, required=True)
    parser.add_argument("--input-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    budget, writer = Budget(), None
    comparisons = Comparisons(budget)
    state = {"phase": "source_and_input_admission", "snapshot": None, "current": None,
        "loaded_input_names": [], "completed_snapshots": [], "analysis_prefix": None,
        "snapshot_report": None, "observation_prefix": None,
        "current_reconstruction": None, "current_recursion_prefix": None, "current_Jensen_prefix": None}
    result = {"schema": SCHEMA, "profile": PROFILE, "complete": False,
        "first_error": None, "cleanup_errors": [], "saved_data_analysis_attempts": 0,
        "original_scientific_candidate_imports": 0, "model_entries": 0,
        "forward_backward_updates": 0, "H_dispatches": 0,
        "python_version": sys.version, "interval_certificate": False}
    try:
        source_root, input_root = Path(args.source_root).resolve(strict=True), Path(args.input_root).resolve(strict=True)
        destination = Path(args.output).resolve(strict=False)
        require(not destination.is_relative_to(source_root) and not destination.is_relative_to(input_root),
                "output_must_be_outside_readonly_sources_and_inputs")
        require(not forbidden_modules(), "no_original_scientific_modules_loaded")
        require(0 < args.source_freeze_bytes <= 131072 and 0 < args.input_freeze_bytes <= 524288,
                "freeze_file_bounds")
        writer = Writer(destination, budget)
        source_pin = {"bytes": args.source_freeze_bytes, "sha256": args.source_freeze_sha256}
        input_pin = {"bytes": args.input_freeze_bytes, "sha256": args.input_freeze_sha256}
        source_raw = read_pinned(args.source_freeze, source_pin, budget)
        source_freeze = strict_json(source_raw)
        source_before, metadata = read_sources(source_root, source_freeze, budget)
        input_raw = read_pinned(args.input_freeze, input_pin, budget)
        input_freeze = strict_json(input_raw)
        files = verify_input_freeze(input_freeze, source_pin)
        documents, pins = {}, {}
        for row in files:
            state["current"] = {"phase": "read_saved_input", "name": row["name"]}
            raw = read_pinned(input_root / row["relative_path"], row, budget)
            documents[row["name"]] = strict_json(raw)
            pins[row["name"]] = {"bytes": len(raw), "sha256": sha(raw)}
            state["loaded_input_names"].append(row["name"])
        before_metadata = {r["path"]: r["metadata_before"] for r in budget.read_prefix if r["complete"]}
        owner, law = metadata["public_tree/COHORT_OWNER_CONFIG.json"], metadata["public_tree/DATA_LAW.json"]
        bindings = verify_collection(documents, pins, owner, law)
        result["input_provenance"] = input_freeze["provenance"]
        result["bindings"] = bindings
        writer.json("SOURCE_ADMISSION.json", {"source_freeze": source_pin,
            "source_identity": source_before, "original_scientific_modules_loaded": forbidden_modules()}, maximum=131072)
        writer.json("INPUT_ADMISSION.json", {"input_freeze": input_pin, "files": files,
            "provenance": input_freeze["provenance"], "bindings": bindings,
            "upstream_H_response_pins_are_Root_reviewed_provenance_not_replayed_here": True}, maximum=262144)
        state["phase"] = "saved_data_analysis"
        result["saved_data_analysis_attempts"] = 1
        result["analysis"] = analyze(documents, law, bindings, budget, writer, comparisons, state)
        state["phase"] = "final_readonly_identity"
        source_after, _ = read_sources(source_root, source_freeze, budget)
        require(source_after == source_before, "analysis_source_changed")
        read_pinned(args.source_freeze, source_pin, budget)
        read_pinned(args.input_freeze, input_pin, budget)
        for row in files:
            read_pinned(input_root / row["relative_path"], row, budget)
        for row in budget.read_prefix:
            if row["complete"] and row["path"] in before_metadata:
                require(row["metadata_before"] == before_metadata[row["path"]], "input_or_source_metadata_changed")
        require(not forbidden_modules(), "original_scientific_module_loaded_during_analysis")
        require(all(budget.counts[k] == v for k, v in EXACT_COUNTS.items()), "exact_analysis_operation_counts")
        require(not budget.cleanup_errors, "analysis_cleanup_error")
        result["final_source_identity"] = source_after
        result["all_selected_input_bytes_and_metadata_unchanged"] = True
        result["exact_operation_counts"] = dict(EXACT_COUNTS)
        result["complete"] = True
    except BaseException as error:
        result["first_error"] = budget.fail(state["phase"], error)
        result["complete"] = False
        if writer is not None:
            try:
                result["failure_prefix_file"] = writer.json("FAILURE_PREFIX.json", {
                    "state": state, "comparison_stats": comparisons.stats,
                    "last_comparison": comparisons.last, "budget": budget.snapshot(),
                    "output_prefix": list(writer.files), "no_numeric_or_model_retry": True},
                    failure=True, maximum=4 * 1024**2)
            except BaseException as cleanup:
                result["cleanup_errors"].append({"phase": "failure_prefix_write", "type": type(cleanup).__name__, "message": str(cleanup)[:1024]})
    finally:
        result["comparison_stats"] = comparisons.stats
        result["last_comparison"] = comparisons.last
        result["completed_snapshots"] = list(state["completed_snapshots"])
        result["unfinished_snapshots"] = [label for _, _, _, label in SNAPSHOTS
                                            if label not in state["completed_snapshots"]]
        result["unloaded_input_names"] = [name for name, _ in INPUT_FILES
                                           if name not in state["loaded_input_names"]]
        result["budget"] = budget.snapshot()
        if writer is not None:
            result["output_prefix"] = list(writer.files)
            try:
                result["final_result_file"] = writer.json("ANALYSIS_RESULT.json", result, failure=True, maximum=2 * 1024**2)
            except BaseException as cleanup:
                result["complete"] = False
                result["cleanup_errors"].append({"phase": "final_result_write", "type": type(cleanup).__name__, "message": str(cleanup)[:1024]})
                if result["first_error"] is None:
                    result["first_error"] = budget.fail("final_result_write", cleanup)
        print(canonical({"complete": result["complete"], "first_error": result["first_error"],
            "cleanup_errors": result["cleanup_errors"], "saved_data_analysis_attempts": result["saved_data_analysis_attempts"],
            "counts": budget.counts, "final_result_file": result.get("final_result_file"),
            "model_entries": 0, "H_dispatches": 0}).decode(), end="", flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
