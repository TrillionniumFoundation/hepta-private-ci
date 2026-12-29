"""One bounded stdlib analysis entry; SOURCE_ONLY until separately authorized."""
import argparse
import json
import math
import os
from pathlib import Path
import sys

from .binding import read_metadata, verify_evaluation, verify_run
from .bounded_io import Work, read_pinned, strict_json, write_new
from .config import LIMITS, SECONDS, SNAPSHOTS, TOLERANCES
from .math_profile import analyze_row


def groups(rows, work):
    result = []
    fields = ("p_dom", "counterfactual_gain", "analytic_bound_float_estimate",
              "saved_ndu", "reconstructed_ndu", "counterfactual_ndu")
    by_group = {}
    for row in rows:
        if row["status"] != "COMPLETE":
            raise ValueError("incomplete row cannot enter aggregate")
        by_group.setdefault((row["split"], row["context"]), []).append(row)
    for (split, context), members in sorted(by_group.items()):
        work.charge("groups")
        if len(members) != 4 or sorted(row["observed_mode"] for row in members) != [0, 1, 2, 3]:
            raise ValueError("context group must contain four declared observations")
        result.append({"split": split, "context": context, "requests": 4,
            "means": {key: math.fsum(row[key] for row in members) / 4 for key in fields},
            "maximum_ndu_reconstruction_error": max(
                row["ndu_reconstruction_absolute_error"] for row in members),
            "negative_gain_modes": [row["observed_mode"] for row in members
                                    if row["negative_float_gain"]],
            "zero_gain_positive_mass_modes": [row["observed_mode"] for row in members
                                             if row["positive_mass_with_zero_float_gain"]]})
    if len(result) != 16:
        raise ValueError("sixteen fixed context groups")
    summaries = {}
    for split in ("train", "eval"):
        selected = [row for row in result if row["split"] == split]
        if len(selected) != 8:
            raise ValueError("eight historical contexts per split")
        summaries[split] = {
            "original_context_groups": 8, "requests": 32,
            "means": {key: math.fsum(row["means"][key] for row in selected) / 8 for key in fields},
            "maximum_ndu_reconstruction_error": max(
                row["maximum_ndu_reconstruction_error"] for row in selected),
            "negative_contexts": [row["context"] for row in selected
                                  if row["means"]["counterfactual_gain"] < 0],
            "fresh_holdout": False, "independence_claim": False,
            "confidence_interval": None, "required_positive_gain": False}
    return result, summaries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-bytes", required=True, type=int)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    work = Work()
    result = {"schema": "ndu.natural-fixed.saved-counterfactual.v1",
        "complete": False, "first_error": None, "cleanup_errors": [],
        "phase": "source_binding", "snapshots": [], "current_snapshot": None,
        "tolerances": TOLERANCES, "limits": LIMITS, "absolute_seconds": SECONDS,
        "scope": "six frozen paired-example empirical snapshots; not a physical conditional outcome law",
        "model_forwards": 0, "model_backwards": 0, "training_entries": 0,
        "sparse_execution_performed": False, "fixed_mu_actor_analyzed_as_deployed": False,
        "numeric_bound_certificate": False, "all_negative_values_retained": True}
    destination, active, created = None, None, False
    try:
        source_root = Path(args.source_root).resolve(strict=True)
        if Path(__file__).resolve() != source_root / "natural_counterfactual/run.py":
            raise ValueError("analysis source origin")
        freeze_pin = {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}
        freeze = strict_json(read_pinned(args.freeze, freeze_pin, work, 131072))
        if freeze["schema"] != "ndu.natural-fixed.counterfactual-source-freeze.v1":
            raise ValueError("analysis freeze schema")
        if freeze["tolerances"] != TOLERANCES or freeze["limits"] != LIMITS:
            raise ValueError("analysis profile changed")
        identities, reference, binding = read_metadata(source_root, freeze, work)
        result["source_identities"] = identities
        result["input_binding"] = binding
        destination = Path(args.output)
        input_root = Path(args.input_root).resolve(strict=True)
        resolved_destination = destination.resolve(strict=False)
        if (resolved_destination == input_root or input_root in resolved_destination.parents or
                resolved_destination == source_root or source_root in resolved_destination.parents):
            raise ValueError("output must not alter the input/source tree")
        os.umask(0o077)
        destination.mkdir(mode=0o700, parents=False, exist_ok=False)
        created = True
        result["phase"] = "successful_original_run"
        input_pins = {item["name"]: item for item in binding["files"]}
        original = strict_json(read_pinned(input_root / "RUN_RESULT.json",
            input_pins["RUN_RESULT.json"], work, 2 * 1024 * 1024))
        first_metadata = {"RUN_RESULT.json": work.reads[-1]["metadata_after"]}
        verify_run(original, reference, binding)
        result["original_run_accepted"] = True
        for snapshot in SNAPSHOTS:
            work.charge("snapshots")
            active = {"snapshot": snapshot, "complete": False,
                      "phase": "read_evaluation", "rows": []}
            result["current_snapshot"] = snapshot
            result["phase"] = "snapshot:" + snapshot["label"]
            evaluation = strict_json(read_pinned(input_root / snapshot["filename"],
                input_pins[snapshot["filename"]], work, 512000))
            first_metadata[snapshot["filename"]] = work.reads[-1]["metadata_after"]
            active["phase"] = "original_identity"
            verify_evaluation(evaluation, snapshot, original, reference)
            active["phase"] = "row_reconstruction_and_last_step_fold"
            for split in ("train", "eval"):
                for source_row in evaluation["splits"][split]["rows"]:
                    observed = {}
                    active["rows"].append(observed)
                    analyze_row(source_row, work, observed)
            active["phase"] = "context_summaries"
            active["context_groups"], active["splits"] = groups(active["rows"], work)
            active["negative_rows"] = [
                {key: row[key] for key in ("context", "split", "observed_mode", "counterfactual_gain")}
                for row in active["rows"] if row["negative_float_gain"]]
            active["complete"] = True
            active["phase"] = "complete"
            saved = write_new(destination, snapshot["label"] + "-counterfactual.json", active, work)
            result["snapshots"].append({"snapshot": snapshot, "complete": True,
                "file": saved, "splits": active["splits"], "negative_rows": active["negative_rows"]})
            active = None
        result["phase"] = "final_input_identity"
        for item in binding["files"]:
            read_pinned(input_root / item["name"], item, work,
                        2 * 1024 * 1024 if item["name"] == "RUN_RESULT.json" else 512000)
            if work.reads[-1]["metadata_after"] != first_metadata[item["name"]]:
                raise ValueError("input physical identity changed between reads")
        after, _, _ = read_metadata(source_root, freeze, work)
        if after != identities:
            raise ValueError("analysis source changed")
        read_pinned(args.freeze, freeze_pin, work, 131072)
        for key, expected in (("snapshots", 6), ("rows", 384), ("groups", 96)):
            if work.counts[key] != expected:
                raise ValueError("incomplete frozen analysis domain")
        work.check()
        result["current_snapshot"] = None
        result["complete"] = True
        result["phase"] = "complete"
    except BaseException as error:
        result["first_error"] = work.failure(result["phase"], error)
        result["complete"] = False
        if created and active is not None:
            try:
                result["current_prefix_file"] = write_new(destination,
                    "CURRENT_SNAPSHOT_PREFIX.json", active, work, failure=True)
            except BaseException as cleanup:
                work.failure("save_current_snapshot_prefix", cleanup, cleanup=True)
    result["work"] = work.report()
    result["cleanup_errors"] = list(work.cleanup_errors)
    result["unprocessed_snapshots"] = [
        item for item in SNAPSHOTS if item not in [
            row["snapshot"] for row in result["snapshots"]]]
    final_file = None
    if created:
        try:
            final_file = write_new(destination, "COUNTERFACTUAL_RESULT.json",
                                   result, work, failure=True)
        except BaseException as error:
            result["complete"] = False
            work.failure("save_final_report", error)
            result["first_error"] = work.first_error
    print(json.dumps({
        "complete": result["complete"], "first_error": result["first_error"],
        "cleanup_errors": work.cleanup_errors, "counts": work.counts,
        "completed_snapshots": len(result["snapshots"]), "final_file": final_file,
        "model_forwards": 0, "model_backwards": 0, "training_entries": 0},
        allow_nan=False, sort_keys=True))
    return 0 if result["complete"] and not work.first_error else 1


if __name__ == "__main__":
    raise SystemExit(main())
