"""Validation-only selection of all registered cold/warm and no-update routes."""
import argparse
import json
from pathlib import Path
import shutil
import time
import numpy as np
from PIL import __version__ as pillow_version

import all_boundary_study as study
import all_boundary_validation as validation
from base_dependencies import adam, data
from train_all_boundary_study import ensure_threads


def admitted_model(entry, parent, seed):
    panel, arm = entry["panel"], entry["arm"]
    identity = study.run_identity(panel, arm, seed)
    path = parent/entry["path"]
    state, mean, _, _, seconds, provenance = study.load_checkpoint(path, identity, entry["sha256"])
    if state.step != 240 or len(entry["segment_summaries"]) != 2:
        raise ValueError("all8 validation requires final step 240 and both segment summaries")
    records = []
    for segment, reference in enumerate(entry["segment_summaries"], 1):
        summary_path = parent/reference["path"]
        if adam.sha(summary_path) != reference["sha256"]:
            raise ValueError("training summary byte identity differs")
        summary = json.loads(summary_path.read_text())
        if (any(summary.get(k) != v for k, v in identity.items())
                or summary.get("status") != "completed" or summary.get("segment") != segment
                or summary.get("start_step") != 120*(segment-1) or summary.get("stop_step") != 120*segment
                or summary.get("confirmation_metrics_computed") or summary.get("validation_forward_examples") != 0):
            raise ValueError("summary does not identify the frozen training-only segment")
        records.append(summary)
    if (records[1]["checkpoint_sha256"] != entry["sha256"]
            or records[1]["previous_checkpoint_sha256"] != records[0]["checkpoint_sha256"]
            or provenance["previous_checkpoint_sha256"] != records[0]["checkpoint_sha256"]
            or seconds != records[1]["cumulative_optimizer_seconds"]):
        raise ValueError("all8 optimizer lineage differs")
    cost = {"optimizer_seconds": seconds,
            "segment_wall_seconds_before_summary": sum(r["wall_seconds_before_summary"] for r in records),
            "training_contexts": sum(r["segment_training_contexts"] for r in records),
            "training_qvi_tick_examples": sum(r["segment_qvi_tick_examples"] for r in records)}
    return path, state, mean, cost


def selection_summary(candidates, panels):
    selected = validation.selected_index(candidates, panels=panels)
    baseline = validation.selected_index(candidates, panels=panels, static_only=True)
    return {"candidate_count": sum(c["panel"] in panels for c in candidates),
            "selected_candidate_id": candidates[selected]["candidate_id"],
            "selected_static_baseline_id": candidates[baseline]["candidate_id"],
            "validation_gain_vs_best_static": candidates[selected]["validation"]["root_ce_eta4"]
                                                 -candidates[baseline]["validation"]["root_ce_eta4"],
            "empirical_baseline_inclusion_only": True}


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoints", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--warm-checkpoint", type=Path, required=True)
    parser.add_argument("--direct-pretraining-summary", type=Path, required=True)
    parser.add_argument("--seed", choices=(17, 71), type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.checkpoints.read_text())
    expected = [(panel, arm) for panel in study.PANELS for arm in study.ARMS]
    if (manifest.get("schema") != "hepta.all-boundary-qvi.checkpoint-set.v1" or manifest.get("seed") != args.seed
            or [(e["panel"], e["arm"]) for e in manifest["models"]] != expected):
        raise ValueError("manifest must contain 16 complete models in cold/warm and frozen arm order")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"models").mkdir()
    started = time.perf_counter()
    batch, body = data.load_split(args.inputs, "validation"), data.teacher_body(args.teacher)
    pretraining = study.pretraining_cost(args.seed, args.direct_pretraining_summary)
    baseline_state = study.initialize("warm", args.seed, body, batch["mean"], args.warm_checkpoint)
    candidates, models = [], {}
    for entry in manifest["models"]:
        panel, arm = entry["panel"], entry["arm"]
        identifier = panel+"__"+arm
        path, state, mean, cost = admitted_model(entry, args.checkpoints.parent, args.seed)
        if not np.array_equal(mean, batch["mean"]):
            raise ValueError("model-fit normalizer differs during all8 validation")
        shutil.copyfile(path, args.output/"models"/(identifier+".npz"))
        current, execution = validation.evaluate_model(panel, arm, state, mean, batch,
                                                       args.output/identifier, args.seed, len(candidates))
        for candidate in current:
            candidate.update(model_checkpoint_path=f"models/{identifier}.npz",
                             model_checkpoint_sha256=entry["sha256"],
                             model_checkpoint_format="all8-profile-bound-adam-v1")
        candidates.extend(current)
        models[identifier] = {"model_checkpoint_sha256": entry["sha256"], "panel": panel,
                              "training_cost": cost, "validation_execution": execution}
        print(json.dumps({"evaluated_model": identifier, "candidate_count": len(current), "execution": execution}), flush=True)
    identifier = "warm__no_update"
    shutil.copyfile(args.warm_checkpoint, args.output/"models"/(identifier+".npz"))
    current, execution = validation.evaluate_model("warm", "no_update", baseline_state, batch["mean"], batch,
                                                   args.output/identifier, args.seed, len(candidates), baseline_only=True)
    for candidate in current:
        candidate.update(model_checkpoint_path=f"models/{identifier}.npz",
                         model_checkpoint_sha256=study.WARM[args.seed]["mapped_sha256"],
                         model_checkpoint_format=study.MAPPED_PROFILE, initialization_seed=args.seed,
                         additional_optimizer_updates=0)
    candidates.extend(current)
    if (len(candidates) != 117 or len({c["candidate_id"] for c in candidates}) != 117
            or sum(c["kind"] == "static" for c in candidates) != 113):
        raise AssertionError("incomplete all8 registered union")
    totals = {k: sum(m["training_cost"][k] for m in models.values())
              for k in ("optimizer_seconds", "segment_wall_seconds_before_summary", "training_contexts", "training_qvi_tick_examples")}
    groups = {"cold": selection_summary(candidates, ("cold",)),
              "warm": selection_summary(candidates, ("warm",)),
              "combined": selection_summary(candidates, study.PANELS)}
    search_ticks = 0
    for record in [m["validation_execution"] for m in models.values()]+[execution]:
        search_ticks += record["static_and_greedy_execution"]["tick_examples"]+record["exact_tree_tick_examples"]
        search_ticks += record.get("sampled_execution_check", {}).get("qvi_tick_examples", 0)
    summary = {"schema": "hepta.all-boundary-qvi.validation-selection.v1", "seed": args.seed,
               "candidates": candidates, **groups["combined"], "panel_selections": groups,
               "models": models, "source_sha256": study.source_identity(),
               "numpy_version": np.__version__, "pillow_version": pillow_version,
               "new_training_cost_all_16_models": totals,
               "shared_direct_pretraining_cost_once_per_seed": pretraining,
               "aggregate_optimizer_seconds_including_shared_pretraining": totals["optimizer_seconds"]+pretraining["optimizer_seconds"],
               "no_update_baseline_execution": execution,
               "validation_physical_tick_examples_including_parity": search_ticks,
               "validation_selection_wall_seconds": time.perf_counter()-started,
               "validation_rows": len(batch["indices"]), "confirmation_forward_examples": 0,
               "confirmation_metrics_computed": False, "validation_is_empirical_selection_only": True,
               "selection_metric": "physical PNG plus realized-token global root CE with actual pathwise controller/tick/decoder tariff",
               "cost_scope": "all 16 new optimizers, shared direct pretraining and complete candidate search; cloud queue/lease/transfer in separate receipts",
               "checkpoints_manifest_sha256": adam.sha(args.checkpoints),
               "no_update_baseline_additional_optimizer_updates": 0}
    (args.output/"selection.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("candidates", "models", "source_sha256")}), flush=True)


if __name__ == "__main__":
    main()
