"""Re-derive all native intervals and replay every four-process capital step."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True

from capital import advance, initial, verify_frozen
from common import disjoint_output, identity, inventory, read, require, sha, verify_inventory, write
from evidence import observation
from plan import hypotheses, jobs, protocol
from source_admission import checkpoint_map, dependencies, detailed_environment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.freeze, args.blocks, args.output = args.freeze.resolve(), args.blocks.resolve(), args.output.resolve()
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    frozen = verify_frozen(args.freeze)
    verify_inventory(args.freeze)
    require(dependencies(frozen["configuration"]) == frozen["source_pins"]
            and detailed_environment() == frozen["detailed_environment"]
            and checkpoint_map(Path(frozen["configuration"]["checkpoints"])) == frozen["checkpoint_files"],
            "The complete original source, runtime or five-model frozen family changed")
    mapping = read(args.blocks)
    registered = jobs()
    require(set(mapping) <= {row["job_id"] for row in registered}, "Unknown confirmation shard")
    used = [row for row in registered if row["job_id"] in mapping]
    require([row["job_id"] for row in used] == [row["job_id"] for row in registered[:len(used)]],
            "The attempted scientific population must be a contiguous original shard prefix")
    disjoint_output(args.output, [Path(__file__).resolve().parent, args.freeze, args.blocks,
                                 *map(Path, mapping.values())])
    args.output.mkdir(parents=True, exist_ok=False)
    freeze_sha = sha(args.freeze / "FROZEN.json")
    state = initial(freeze_sha)
    complete, audits, failed, stage = [], [], [], "original_full_target_table"
    totals = {"complete_paths": 0, "core_transitions": 0, "media_files": 0, "actual_service_credits": 0,
              "native_interval_pairs_rederived": 0, "native_media_readbacks": 0}
    try:
        for name in ("cv_source", "source"):
            sys.path.insert(0, frozen["configuration"][name])
        from proper_joint_learning_v1.data import LearningTargetTable
        table = LearningTargetTable(Path(frozen["configuration"]["data"]))
        stopped = False
        for job in used:
            require(not stopped, "A new shard was executed after the registered family stopping boundary")
            directory = Path(mapping[job["job_id"]])
            if (directory / "FAILED.json").exists() or not (directory / "RESULTS.json").exists():
                failed.append({"job_id": job["job_id"], "failed_sha256": sha(directory / "FAILED.json")
                               if (directory / "FAILED.json").exists() else None})
                break
            stage = {"job_id": job["job_id"], "phase": "whole_original_shard_inventory"}
            inventory_sha = verify_inventory(directory)
            result, declared = read(directory / "RESULTS.json"), read(directory / "PLAN.json")
            require(declared["job"] == job and result["job_id"] == job["job_id"]
                    and result["status"] == "complete_registered_confirmation_shard"
                    and result["freeze_sha256"] == freeze_sha and result["source_pins"] == frozen["source_pins"]
                    and read(directory / "CAPITAL_INITIAL.json") == state
                    and sha(directory / "CAPITAL_INITIAL.json") == result["capital_initial_sha256"]
                    and result["before_prefix_blocks"] == state["completed_blocks"],
                    "The full original shard or exact capital predecessor changed")
            require(len(result["complete_block_receipts_in_original_order"]) == len(job["block_indices"])
                    == result["issued_blocks"], "A shard dropped an issued observation")
            issuance = read(directory / "ISSUANCE.json")
            require(issuance["issued_block_indices"] == job["block_indices"]
                    and issuance["new_OS_mask_draws"] == len(job["block_indices"])
                    and issuance["new_OS_63bit_primitive_seed_draws"] == 19 * len(job["block_indices"])
                    and issuance["all_model_and_hypothesis_freezes_preceded_every_new_draw"]
                    and not issuance["colliding_or_unfavorable_draws_replaced"], "The independent issuance population changed")
            actual_ids = []
            for index, receipt in zip(job["block_indices"], result["complete_block_receipts_in_original_order"], strict=True):
                stage = {"job_id": job["job_id"], "block": index, "phase": "all_native_media_and_outward_intervals"}
                block_root = directory / f"block-{index:04d}"
                value, audited = observation(block_root, frozen, table)
                require(value["block_index"] == receipt["block_index"] == index
                        and value["case_id"] == receipt["case_id"]
                        and value["freeze_sha256"] == freeze_sha
                        and sha(block_root / "OBSERVATION.json") == receipt["observation_sha256"]
                        and audited["inventory_sha256"] == receipt["inventory_sha256"],
                        "The actual native block differs from its complete original shard receipt")
                actual_ids.append(value["case_id"])
                state = advance(state, value)
                require(read(directory / f"CAPITAL-AFTER-{index:04d}.json") == state
                        and sha(directory / f"CAPITAL-AFTER-{index:04d}.json") == receipt["capital_sha256"],
                        "The original interval-upper/downward-dyadic capital step changed")
                totals["complete_paths"] += 20
                totals["core_transitions"] += 60
                totals["media_files"] += 80
                totals["actual_service_credits"] += 3700
                for key in ("native_interval_pairs_rederived", "native_media_readbacks"):
                    totals[key] += audited[key]
            require(actual_ids == issuance["case_ids_in_original_order"]
                    and read(directory / "CAPITAL_FINAL.json") == state
                    and sha(directory / "CAPITAL_FINAL.json") == result["capital_final_sha256"]
                    and result["completed_total_blocks"] == state["completed_blocks"],
                    "The original full shard endpoint or ordering differs")
            stopped = state["all_four_hypotheses_crossed"] or state["completed_blocks"] == 2048
            require(result["stop_further_shards"] == stopped, "An unregistered stopping rule was used")
            complete.append({"job_id": job["job_id"], "result_sha256": sha(directory / "RESULTS.json"),
                             "inventory_sha256": inventory_sha})
        finished = not failed and stopped and len(complete) == len(used)
        conclusions = []
        for h in hypotheses():
            row = state["hypotheses"][h["hypothesis_id"]]
            n = state["completed_blocks"]
            conclusions.append({**h, "null": "E[candidate-reference] >= 0", "alpha": "1/80", "threshold": "80",
                "first_crossing_block": row["first_crossing_block"], "capital": row["capital"],
                "maximum_capital_lower": row["maximum_capital_lower"],
                "observed_paired_mean_enclosure_not_a_confidence_interval": None if n == 0 else
                    {"lower": str(F(row["difference_sum_lower"]) / n), "upper": str(F(row["difference_sum_upper"]) / n)},
                "decision": ("rejected_no_improvement_null_under_declared_assumptions" if row["first_crossing_block"] is not None
                             else "inconclusive_not_a_proof_of_no_improvement") if finished else "incomplete_family_no_final_claim"})
        write(args.output / "CAPITAL_REDERIVED.json", state)
        write(args.output / "RESULTS.json", {"schema": protocol()["schema"] + ".complete-confirmation-analysis",
            "status": "complete_preregistered_fixed_model_family_confirmation" if finished else "incomplete_original_family",
            "freeze_sha256": freeze_sha, "source_pins": frozen["source_pins"], "models": frozen["models"],
            "population_sha256": frozen["population_sha256"], "objective_sha256": frozen["objective_sha256"],
            "original_maximum_blocks": 2048, "original_maximum_shards": 82,
            "actual_complete_blocks": state["completed_blocks"], "complete_shards": complete, "failed_shards": failed,
            "all_four_fixed_hypotheses": conclusions, "family_alpha": "1/20",
            "all_four_hypotheses_ever_crossed": state["all_four_hypotheses_crossed"],
            "stopping_rule_completed": finished, "retained_population_totals": totals,
            "every_complete_native_kernel_interval_rederived_from_retained_media": True,
            "every_capital_step_replayed_in_original_order": True,
            "new_neural_paths_or_gradients_by_analysis": 0, "optimizer_updates": 0,
            "raw_minus_ancestor_not_an_extra_familywise_claim": True,
            "old_exploratory_intervals_used_as_fresh_evidence": False,
            "conditional_on_total_execution_law_and_independent_OS_draws": True,
            "natural_generalization_retraining_distribution_or_global_optimum_claimed": False})
        inventory(args.output)
    except BaseException as error:
        write(args.output / "FAILED.json", {"stage": stage, "freeze_sha256": freeze_sha,
            "complete_validated_shards": complete, "validated_capital_prefix": state,
            "validated_totals": totals, "exception": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "automatic_retry_or_subset_acceptance": False})
        inventory(args.output)
        raise


if __name__ == "__main__":
    main()
