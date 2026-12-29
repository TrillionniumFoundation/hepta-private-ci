"""Exact identity joins; no numeric experiment is called by this module."""
from pathlib import Path

from .bounded_io import flat_name, read_pinned, strict_json
from .config import SCIENTIFIC_FREEZE_SHA, SNAPSHOTS, SOURCE_BUNDLE


def read_metadata(source_root, freeze, work):
    identities = []
    for item in freeze["files"]:
        path = Path(item["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("source freeze path")
        raw = read_pinned(source_root / path, item, work, 262144)
        identities.append({"path": str(path), "bytes": len(raw), "sha256": item["sha256"]})
    if len({item["path"] for item in identities}) != len(identities):
        raise ValueError("duplicate source file")
    by_name = {item["path"]: item for item in freeze["files"]}
    reference = strict_json(read_pinned(source_root / "REFERENCE_BINDING.json",
        by_name["REFERENCE_BINDING.json"], work, 131072))
    binding = strict_json(read_pinned(source_root / "INPUT_BINDING.json",
        by_name["INPUT_BINDING.json"], work, 131072))
    if (reference["scientific_source_bundle"] != SOURCE_BUNDLE or
            reference["scientific_source_freeze"]["sha256"] != SCIENTIFIC_FREEZE_SHA):
        raise ValueError("wrong original scientific profile")
    expected_names = ["RUN_RESULT.json"] + [item["filename"] for item in SNAPSHOTS]
    if [item["name"] for item in binding["files"]] != expected_names:
        raise ValueError("exact seven inputs required")
    for item in binding["files"]:
        flat_name(item["name"])
    if binding["source_job"] != reference["source_job"]:
        raise ValueError("original job identity")
    if binding["status"] != "CONTENT_PINS_FROM_COMPLETED_ORIGINAL_INDEX":
        raise ValueError("unbound actual inputs")
    return identities, reference, binding


def verify_run(result, reference, binding):
    if (result["schema"] != reference["profile"]["schema"] or
            result["complete"] is not True or result["first_error"] is not None or
            result["cleanup_errors"] != [] or
            result["scientific_entry_attempted"] is not True):
        raise ValueError("original run did not complete")
    if result["profile"] != reference["profile"]:
        raise ValueError("original profile changed")
    if result["exact_entry_counts"] != reference["exact_entry_counts"]:
        raise ValueError("original entry counts")
    if (result["final_source_identity"] != reference["original_source_identities"] or
            result["final_feature_pins_unchanged"] is not True):
        raise ValueError("original final input identity")
    budget = result["budget"]
    if budget["first_error"] is not None or budget["cleanup_errors"] != []:
        raise ValueError("original budget failure")
    for key, value in reference["exact_entry_counts"].items():
        if budget["counts"][key] != value:
            raise ValueError("actual entry count: " + key)
    wanted = [(seed, arm) for seed in reference["profile"]["seeds"]
              for arm in reference["profile"]["arms"]]
    if [(row["seed"], row["arm"]) for row in result["arms"]] != wanted:
        raise ValueError("all original arms must be retained")
    for row in result["arms"]:
        if row["complete"] is not True or row["steps"] != 32:
            raise ValueError("incomplete original arm")
    outputs = {}
    for row in result["output_prefix"]:
        if row["name"] in outputs:
            raise ValueError("duplicate original output")
        if (row["complete"] is not True or row["first_error"] is not None or
                row["written_bytes"] != row["bytes"]):
            raise ValueError("original output prefix not complete")
        outputs[row["name"]] = row
    for item in binding["files"][1:]:
        row = outputs[item["name"]]
        if row["bytes"] != item["bytes"] or row["sha256"] != item["sha256"]:
            raise ValueError("evaluation not bound to successful run")


def verify_evaluation(evaluation, snapshot, original, reference):
    if (evaluation["label"] != snapshot["label"] or
            evaluation["arm"] != snapshot["arm"] or
            evaluation["data_role"] != "historical_development"):
        raise ValueError("wrong fixed snapshot")
    if any(evaluation[name] is not None for name in
           ("fixed_global_path", "fixed_global_path_index", "path_selection_data")):
        raise ValueError("fixed-mu path is outside this analyzer")
    if set(evaluation["splits"]) != {"train", "eval"}:
        raise ValueError("evaluation splits")
    compact = {key: evaluation[key] for key in
               ("label", "arm", "fixed_global_path", "fixed_global_path_index",
                "same_parameter_public_root_repeats")}
    compact["splits"] = {split: {key: value for key, value in report.items() if key != "rows"}
                         for split, report in evaluation["splits"].items()}
    candidates = original["initial_evaluations"] + [
        row["final"] for row in original["arms"]]
    joined = [row for row in candidates if row["label"] == snapshot["label"]]
    if len(joined) != 1 or joined[0] != compact:
        raise ValueError("RUN_RESULT compact evaluation mismatch")
    signatures, repeats = {}, []
    for split in ("train", "eval"):
        rows = evaluation["splits"][split]["rows"]
        expected = [row for row in reference["requests"] if row["split"] == split]
        if len(rows) != 32 or len(expected) != 32:
            raise ValueError("exact 32 requests per split")
        for row, identity in zip(rows, expected):
            actual = {key: row[key] for key in identity}
            if actual != identity or type(row["context"]) is not int or type(row["observed_mode"]) is not int:
                raise ValueError("public request identity or order")
            key = row["public_root"]
            signature = (row["observed_mode"], row["path_probabilities"])
            if key in signatures:
                if signature != signatures[key]:
                    raise ValueError("same public root changed policy")
                repeats.append(key)
            else:
                signatures[key] = signature
    if len(signatures) != 63 or repeats != reference["repeated_public_roots"]:
        raise ValueError("cross-split public root domain")
    if evaluation["same_parameter_public_root_repeats"] != repeats:
        raise ValueError("original public root repeat record")
