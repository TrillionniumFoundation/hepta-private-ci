"""Verify complete blocks, freeze public TRAIN heads, then analyze sealed CAL.

This coordinator never executes a sampled request. Its local CPU/wall cost is
reported separately from the cloud requests' complete invocation settlements.
"""

import argparse
import json
import math
from pathlib import Path
import time

from .sampled_branch_analysis_v3 import analyze_calibration, fit_train_predictors, select_global_static
from .sampled_branch_dataset_v3 import identity
from .sampled_branch_headroom_v3 import PROTOCOL, verify_study_outputs
from .sampled_branch_partition_v3 import block_cases, partitions, read_frozen
from .sampled_branch_study_v3 import StudyPlan
from .sampled_branch_worker_v3 import _cpu, _json, _sha, verify_source


def inspect_block(directory, seal_sha256, plan, source_sha256, *, phase, index, frozen=None, frozen_sha256=None):
    directory = Path(directory).resolve()
    seal_path = directory / "FINAL_SEAL.json"
    if _sha(seal_path) != seal_sha256:
        raise ValueError("Actual block final seal differs from its independently supplied pin")
    seal = json.loads(seal_path.read_text())
    inventory = directory / "ALL_FILES.json"
    if _sha(inventory) != seal["all_files_sha256"]:
        raise ValueError("Actual block inventory identity changed")
    files = json.loads(inventory.read_text())["files"]
    actual = {str(path.relative_to(directory)) for path in directory.rglob("*") if path.is_file()}
    if actual != set(files) | {"ALL_FILES.json", "FINAL_SEAL.json"}:
        raise ValueError("Block has undeclared or missing actual files")
    for relative, pin in files.items():
        path = directory / relative
        if (Path(relative).is_absolute() or ".." in Path(relative).parts or path.is_symlink()
                or any(parent.is_symlink() for parent in path.parents if parent.is_relative_to(directory))
                or not path.resolve().is_relative_to(directory) or _sha(path) != pin):
            raise ValueError("A block file changed, is linked or escapes its tree")
    declaration = json.loads((directory / "PLAN.json").read_text())
    block, cases = block_cases(plan, phase, index, None if frozen is None else frozen["global_static"]["choices"])
    if (declaration["block"] != block or identity(declaration["population"]) != identity(plan.declaration())
            or declaration["source_manifest_sha256"] != source_sha256 or seal["source_manifest_sha256"] != source_sha256
            or declaration["protocol_sha256"] != _sha(PROTOCOL)
            or declaration["frozen_before_CAL_sha256"] != frozen_sha256
            or declaration["ordered_cases_sha256"] != identity([case.declaration() for case in cases])):
        raise ValueError("Block did not execute the frozen source/population/phase/admission")
    with (directory / (phase + "_ROWS.jsonl")).open() as stream:
        rows = [json.loads(line) for line in stream]
    if [row["case_id"] for row in rows] != [case.case_id for case in cases]:
        raise ValueError("Block lost, duplicated or reordered a requested or failed cell")
    verification = verify_study_outputs(directory, cases, rows)
    if any(seal[key] != verification[value] for key, value in (
            ("actual_requests", "verified_requests"), ("actual_media_files", "actual_media_files"),
            ("failed_requests_retained", "failed_requests_retained"))):
        raise ValueError("Block summary differs from actual file/trajectory verification")
    features = {}
    if phase != "TRAIN_STATIC":
        import torch
        from .model import tensor_digest

        table = torch.load(directory / (phase + "_PUBLIC_FEATURES.pt"), weights_only=True, map_location="cpu")
        if table["schema"] != "hepta.sampled-innovation.public-feature-table.v3":
            raise ValueError("Unexpected public feature table schema")
        expected_keys = {case.prefix_key for case in cases if case.conditional}
        for row in table["rows"]:
            key = tuple(row["prefix_key"])
            if key not in expected_keys or key in features:
                raise ValueError("Public features have an invalid or duplicate prefix")
            for view in ("innovation", "input_history"):
                values = row[view]
                if (values.dtype != torch.float64 or values.ndim != 1 or len(values) != row["feature_width"]
                        or not torch.isfinite(values).all() or tensor_digest(values) != row[view + "_sha256"]):
                    raise ValueError("Public feature array identity or finite layout changed")
            features[key] = row
    return rows, features, {"directory": str(directory), "seal_sha256": seal_sha256,
                           "block": block, "seal": seal, "verification": verification}


def _read_all(blocks, plan, source_sha256, phases, frozen=None, frozen_sha256=None):
    expected = {(item["phase"], item["index"]) for item in partitions(plan) if item["phase"] in phases}
    declared = [(item["phase"], item["index"]) for item in blocks]
    if len(declared) != len(set(declared)) or set(declared) != expected:
        raise ValueError("The complete phase/source-block population, including failures, is required")
    rows, features, receipts = [], {}, []
    order = {phase: index for index, phase in enumerate(("TRAIN", "TRAIN_STATIC", "CAL"))}
    for item in sorted(blocks, key=lambda value: (order[value["phase"]], value["index"])):
        current, public, receipt = inspect_block(item["directory"], item["seal_sha256"], plan, source_sha256,
            phase=item["phase"], index=item["index"], frozen=frozen, frozen_sha256=frozen_sha256)
        if set(features) & set(public):
            raise ValueError("A prefix appeared in multiple source blocks")
        rows.extend(current); features.update(public); receipts.append(receipt)
    return rows, features, receipts


def _finalize(output, source, started, started_cpu, receipts, scope):
    from .runtime import TARIFF

    files = {str(path.relative_to(output)): _sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
    _json(output / "ALL_FILES.json", {"files": files})
    cpu, wall = _cpu() - started_cpu, time.perf_counter() - started
    _json(output / "FINAL_SEAL.json", {"schema": "hepta.sampled-headroom.offline-coordinator.v3",
        "source": source, "all_files_sha256": _sha(output / "ALL_FILES.json"),
        "local_offline_cpu_seconds": cpu, "local_offline_wall_seconds": wall,
        "local_offline_physical_cost": TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall,
        "not_added_to_cloud_per_request_cost": True, "block_final_seals": [r["seal_sha256"] for r in receipts],
        "scope": scope + ";_through_inventory;_excludes_this_final_write"})


def freeze_train(blocks, source_manifest, source_sha256, output, *, plan=None):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256); plan = StudyPlan() if plan is None else plan
    rows, features, receipts = _read_all(blocks, plan, source_sha256, {"TRAIN", "TRAIN_STATIC"})
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    train_rows = [row for row in rows if row["case"]["phase"] == "TRAIN_BRANCH"]
    static_rows = [row for row in rows if row["case"]["phase"] == "TRAIN_STATIC"]
    predictors = fit_train_predictors(train_rows, features, plan, output / "predictors")
    static = select_global_static(static_rows, plan)
    predictor_files = {str(path.relative_to(output)): _sha(path) for path in sorted((output / "predictors").rglob("*")) if path.is_file()}
    frozen = {"schema": "hepta.sampled-innovation.partitioned-frozen-before-CAL.v3",
        "source_manifest_sha256": source_sha256, "protocol_sha256": _sha(PROTOCOL),
        "population_identity": identity(plan.declaration()), "population": plan.declaration(),
        "predictors": predictors, "predictor_files": predictor_files, "global_static": static,
        "TRAIN_requests": len(train_rows), "TRAIN_STATIC_requests": len(static_rows),
        "complete_TRAIN_block_receipts": receipts, "all_failed_requests_retained": True,
        "CAL_data_constructed": False, "CAL_request_count_at_freeze": 0,
        "deployed_predictor_query_cost_measured": False}
    _json(output / "FROZEN_BEFORE_CAL.json", frozen)
    read_frozen(output / "FROZEN_BEFORE_CAL.json", _sha(output / "FROZEN_BEFORE_CAL.json"), source_sha256, plan)
    verify_source(source_manifest, source_sha256)
    _finalize(output, source, started, started_cpu, receipts, "all_TRAIN_readback_public_fit_and_freeze")
    return frozen


def analyze_blocks(blocks, frozen_path, frozen_sha256, source_manifest, source_sha256, output, *, plan=None):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256); plan = StudyPlan() if plan is None else plan
    frozen_path = Path(frozen_path)
    frozen = read_frozen(frozen_path, frozen_sha256, source_sha256, plan)
    for relative, pin in frozen["predictor_files"].items():
        path = frozen_path.parent / relative
        if (not path.resolve().is_relative_to(frozen_path.parent.resolve()) or path.is_symlink() or _sha(path) != pin):
            raise ValueError("A sealed TRAIN predictor or CV result changed after CAL admission")
    rows, features, receipts = _read_all(blocks, plan, source_sha256, {"CAL"}, frozen, frozen_sha256)
    result = analyze_calibration(rows, features, plan, frozen, frozen_path.parent / "predictors",
                                 bootstrap=32 if plan.integration else 2000)
    result.update(population=plan.declaration(), integration_only=plan.integration,
                  source_manifest_sha256=source_sha256, frozen_before_CAL_sha256=frozen_sha256,
                  complete_CAL_block_receipts=receipts,
                  CAL_requests=len(rows), CAL_actual_media_files=sum(len(row["artifact_sha256"]) for row in rows),
                  CAL_failed_requests_retained=sum(row["failure"] is not None for row in rows),
                  total_study_requests=frozen["TRAIN_requests"] + frozen["TRAIN_STATIC_requests"] + len(rows))
    if result["total_study_requests"] != plan.declaration()["total_episodes"]:
        raise ValueError("Scientific population changed across distributed phases")
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    _json(output / "RESULTS.json", result)
    verify_source(source_manifest, source_sha256)
    _finalize(output, source, started, started_cpu, receipts, "all_CAL_readback_frozen_prediction_and_analysis")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("fit", "analyze"), required=True)
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frozen", type=Path)
    parser.add_argument("--frozen-sha256")
    args = parser.parse_args(); blocks = json.loads(args.blocks.read_text())["blocks"]
    if args.stage == "fit":
        freeze_train(blocks, args.source_manifest, args.source_sha256, args.output)
    else:
        analyze_blocks(blocks, args.frozen, args.frozen_sha256, args.source_manifest, args.source_sha256, args.output)


if __name__ == "__main__":
    main()
