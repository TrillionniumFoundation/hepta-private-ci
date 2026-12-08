"""TRAIN-only Q41 fitting and exact Q5 imports before any fresh online DEV."""

import argparse
import json
from pathlib import Path
import time

import numpy as np

from .online_portfolio_policy_v4 import ARMS, OnlinePortfolioPolicyV4
from .portfolio_ridge_v4 import fit_portfolio_ridge, import_q5_head, portfolio_source_cross_validation, save_portfolio_head
from .sampled_branch_coordinator_v3 import _read_all
from .sampled_branch_dataset_v3 import ANCESTOR_MANIFEST_SHA256
from .sampled_branch_partition_v3 import read_frozen
from .sampled_branch_study_v3 import StudyPlan, static_schedules
from .sampled_branch_worker_v3 import _cpu, _json, _sha, load_sampled_ancestor, verify_source


PROTOCOL = Path(__file__).parent / "closure_v3/ONLINE_PORTFOLIO_PROTOCOL_V4.json"
PARENT_SOURCE_SHA256 = "402481c3366de9316e5ca488012d990bba2350726a049fe2c1c036ff78a61530"
PARENT_TRAIN_SHA256 = "1d3bfe9c7a60ed5a2f46eb7aa8eef90718f3f51f79b403455774683b6ef3e46e"


def static_training_labels(rows, ancestor, *, sources=32, draws=4):
    """One complete 41-action target per source; all failed draws stay in N."""
    count = len(static_schedules())
    values = np.empty((sources, draws, count), dtype=np.float64)
    failures = np.empty(values.shape, dtype=np.bool_)
    cells = set()
    for row in rows:
        case = row["case"]
        if case["ancestor"] != ancestor:
            continue
        if case["phase"] != "TRAIN_STATIC" or case["data_role"] != "TRAIN_STATIC":
            raise ValueError("Only the independent complete TRAIN_STATIC population may fit Q41")
        key = (case["source_id"], case["prefix_draw"], case["choice"])
        if (key in cells or any(type(index) is not int or not 0 <= index < bound
                for index, bound in zip(key, values.shape)) or case["future_draw"] != case["prefix_draw"]
                or tuple(case["actions"]) != static_schedules()[key[2]]):
            raise ValueError("Q41 labels contain a duplicate, invalid or substituted source/draw/schedule")
        value = row["full_invocation_return"]
        if not np.isfinite(value):
            raise ValueError("A nonfinite requested outcome cannot be silently omitted")
        values[key] = value
        failures[key] = row["failure"] is not None
        cells.add(key)
    if len(cells) != values.size:
        raise ValueError("Every requested TRAIN_STATIC draw, including failures, is required")
    risk = np.exp(-2. * values)
    if not np.isfinite(risk).all() or not (risk > 0).all():
        raise ValueError("The complete risk target is outside finite numeric range")
    return risk.mean(axis=1), {"requested_cells": len(cells), "failed_requests_retained": int(failures.sum()),
        "failures_by_source_schedule": failures.sum(axis=1).tolist(),
        "target_rule": "mean_exp_minus2_full_invocation_return_over_all_four_draws",
        "new_online_query_cost_in_historical_labels": False}


def freeze_online(checkpoint_manifest, parent_frozen, parent_native, parent_native_sha256,
                  train_blocks, source_manifest, source_sha256, output):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    plan = StudyPlan()
    parent_frozen = Path(parent_frozen)
    parent = read_frozen(parent_frozen, PARENT_TRAIN_SHA256, PARENT_SOURCE_SHA256, plan)
    parent_native = Path(parent_native)
    if _sha(parent_native) != parent_native_sha256:
        raise ValueError("The independently pinned parent completion receipt changed")
    completed = json.loads(parent_native.read_text())
    if (completed.get("source_manifest_sha256") != PARENT_SOURCE_SHA256
            or completed.get("frozen_before_CAL_sha256") != PARENT_TRAIN_SHA256
            or completed.get("verified_complete_blocks") != 20 or completed.get("actual_requests") != 38400
            or completed.get("all_failed_requests_retained") is not True):
        raise ValueError("The complete original parent study must finish before this new fitting stage")
    for relative, pin in parent["predictor_files"].items():
        path = parent_frozen.parent / relative
        if (path.is_symlink() or not path.resolve().is_relative_to(parent_frozen.parent.resolve())
                or any(ancestor.is_symlink() for ancestor in path.parents if ancestor.is_relative_to(parent_frozen.parent))
                or _sha(path) != pin):
            raise ValueError("A parent TRAIN head or source-CV receipt changed")
    declared = json.loads(Path(train_blocks).read_text())["blocks"]
    static_blocks = [block for block in declared if block["phase"] == "TRAIN_STATIC"]
    expected = {(row["block"]["phase"], row["block"]["index"]): row["seal_sha256"]
                for row in parent["complete_TRAIN_block_receipts"] if row["block"]["phase"] == "TRAIN_STATIC"}
    if {(block["phase"], block["index"]): block["seal_sha256"] for block in static_blocks} != expected:
        raise ValueError("Q41 cannot substitute a different TRAIN_STATIC realization")
    rows, _, verified_blocks = _read_all(static_blocks, plan, PARENT_SOURCE_SHA256, {"TRAIN_STATIC"})
    manifest = Path(checkpoint_manifest)
    if _sha(manifest) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("The four original ancestor pins changed")
    entries = {row["label"]: row for row in json.loads(manifest.read_text())["checkpoints"]}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    expected_seals = [row["seal_sha256"] for row in verified_blocks]
    _json(output / "PLAN.json", {"source": source, "protocol_sha256": _sha(PROTOCOL),
        "parent_TRAIN_sha256": PARENT_TRAIN_SHA256, "parent_source_sha256": PARENT_SOURCE_SHA256,
        "parent_completion_sha256": parent_native_sha256,
        "TRAIN_STATIC_seals": expected_seals,
        "parent_CAL_opened": False, "fresh_DEV_constructed": False,
        "optimizer_updates": 0, "fixed_ridge": .001, "source_folds": 4})
    import torch
    from .budget_v3 import UNIT
    from .mechanism_data import batch
    from .model import tensor_digest
    from .model_v3 import ControlContext
    from .runtime import TARIFF
    from .sampled_execution_contract_v3 import model_execution_snapshot
    from .sampled_portfolio_runtime_v4 import make_portfolio_profile

    torch.set_num_threads(1)
    model_receipts, diagnostics = {}, {}
    for ancestor, _ in plan.ancestors:
        model, imported = load_sampled_ancestor(manifest.parent, entries[ancestor])
        model_before = tensor_digest(model.state_dict())
        selected_rows = [row for row in rows if row["case"]["ancestor"] == ancestor]
        labels, label_receipt = static_training_labels(selected_rows, ancestor)
        feature_rows, feature_receipts = [], []
        for source_id in range(32):
            public, _ = batch([source_id], plan.namespace + "/train_static")
            public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
            with torch.no_grad():
                state = model.encode(public)
                feature = model.features(state, ControlContext(remaining=130 * UNIT, initial=140 * UNIT, horizon=2))[0]
            public_sha, initial_sha = tensor_digest(public), tensor_digest(state.tensors())
            for row in selected_rows:
                if row["case"]["source_id"] != source_id:
                    continue
                if row["public_sha256"] != public_sha or row["parameter_snapshot_sha256"] != model_before:
                    raise ValueError("Initial public reconstruction does not belong to the original TRAIN execution")
                # inspect_block has already verified this actual trajectory and all its bytes.
                block = next(item for item in verified_blocks
                             if item["block"]["source_start"] <= source_id < item["block"]["source_stop"])
                trajectory = json.loads((Path(block["directory"]) / "episodes" / row["case_id"] / "TRAJECTORY.json").read_text())
                if trajectory["actions"] and trajectory["actions"][0]["before_state_sha256"] != initial_sha:
                    raise ValueError("Initial state differs from an actual historical decision boundary")
            feature_rows.append(feature.numpy().copy())
            feature_receipts.append({"source_id_grouping_only": source_id, "public_sha256": public_sha,
                "initial_state_sha256": initial_sha, "feature_sha256": tensor_digest(feature)})
        features = np.stack(feature_rows)
        heads = {"initial_public_q41": fit_portfolio_ridge(features, labels)}
        cv = portfolio_source_cross_validation(features, labels, np.arange(32, dtype=np.int64))
        diagnostics[ancestor] = {**{key: value.tolist() if isinstance(value, np.ndarray) else value for key, value in cv.items()},
            "label_population": label_receipt, "feature_receipts": feature_receipts}
        for view, arm in (("innovation", "paid_prefix_innovation_q5"), ("input_history", "paid_prefix_input_history_q5")):
            heads[arm] = import_q5_head(parent_frozen.parent / "predictors" / ancestor / view,
                parent["predictors"]["heads"][ancestor][view], parent_train_freeze_sha256=PARENT_TRAIN_SHA256)
        head_receipts = {arm: save_portfolio_head(output / "heads" / ancestor / arm, head) for arm, head in heads.items()}
        np.savez(output / "heads" / ancestor / "Q41_TRAIN_ARRAYS.npz", public_features=features,
                 terminal_risk_targets=labels, source_ids_for_grouping=np.arange(32, dtype=np.int64))
        choice = parent["global_static"]["choices"][ancestor]
        policies = {arm: OnlinePortfolioPolicyV4(arm, model_before, PARENT_TRAIN_SHA256, heads.get(arm),
                     static_schedules()[choice] if arm == "global_fixed" else None).snapshot() for arm in ARMS}
        if tensor_digest(model.state_dict()) != model_before:
            raise ValueError("TRAIN feature extraction changed the frozen generator")
        model_receipts[ancestor] = {"ancestor_import": imported, "model_sha256": model_before,
            "model_config": model.config, "execution_snapshot": model_execution_snapshot(model),
            "heads": head_receipts, "policies": policies, "global_static_choice": choice}
    _json(output / "SOURCE_CV.json", diagnostics)
    head_files = {str(path.relative_to(output)): _sha(path) for path in sorted((output / "heads").rglob("*")) if path.is_file()}
    frozen = {"schema": "hepta.online-portfolio.all-policies-frozen-before-DEV.v4", "source": source,
        "protocol_sha256": _sha(PROTOCOL), "parent_source_sha256": PARENT_SOURCE_SHA256,
        "parent_TRAIN_sha256": PARENT_TRAIN_SHA256, "parent_checkpoint_manifest_sha256": _sha(manifest),
        "parent_completion_sha256": parent_native_sha256,
        "verified_TRAIN_STATIC_seals": expected_seals, "models": model_receipts, "head_files": head_files,
        "source_cv_sha256": _sha(output / "SOURCE_CV.json"), "runtime_profile": make_portfolio_profile(),
        "parent_CAL_opened": False, "fresh_DEV_constructed": False, "fresh_DEV_requests_at_freeze": 0,
        "label_queries_exclude_new_Q_cost": True, "optimizer_updates": 0,
        "failure_population_preserved": True, "private_target_in_predictor_input": False}
    _json(output / "FROZEN_BEFORE_DEV.json", frozen)
    verify_source(source_manifest, source_sha256)
    files = {str(path.relative_to(output)): _sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
    _json(output / "ALL_FILES.json", {"files": files})
    cpu, wall = _cpu() - started_cpu, time.perf_counter() - started
    _json(output / "FINAL_SEAL.json", {"schema": "hepta.online-portfolio.TRAIN-only-fit-seal.v4",
        "source_manifest_sha256": source_sha256, "FROZEN_BEFORE_DEV_sha256": _sha(output / "FROZEN_BEFORE_DEV.json"),
        "all_files_sha256": _sha(output / "ALL_FILES.json"), "offline_cpu_seconds": cpu, "offline_wall_seconds": wall,
        "offline_physical_cost": TARIFF["cpu_second"] * cpu + TARIFF["wall_second"] * wall,
        "scope": "all_original_TRAIN_STATIC_readback_public_feature_extraction_ridge_and_freeze_through_inventory",
        "excluded_from_deployed_per_request_cost": True, "parent_CAL_opened": False, "fresh_DEV_requests": 0})
    return frozen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkpoint-manifest", "parent-frozen", "parent-native", "train-blocks", "source-manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--parent-native-sha256", required=True)
    args = parser.parse_args()
    freeze_online(args.checkpoint_manifest, args.parent_frozen, args.parent_native, args.parent_native_sha256, args.train_blocks,
                  args.source_manifest, args.source_sha256, args.output)
