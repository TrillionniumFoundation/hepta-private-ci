"""One bounded sequential family shard; up to four real block workers."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from copy import deepcopy
import multiprocessing
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

from capital import advance, initial, restore_capital, verify_frozen
from common import disjoint_output, identity, inventory, read, require, sha, verify_inventory, write
from evaluate import evaluate_issued_block, initialize_worker
from plan import hypotheses, issue_fresh_case, jobs, objective_definition, population_definition, protocol
from source_admission import checkpoint_map, dependencies, detailed_environment


def predecessor(directory, job, frozen_sha):
    if job["previous"] is None:
        require(directory is None, "The first shard cannot import a previous capital")
        return initial(frozen_sha), None
    require(directory is not None and not (directory / "FAILED.json").exists(), "A complete original predecessor is required")
    inventory_sha = verify_inventory(directory)
    result, state = read(directory / "RESULTS.json"), read(directory / "CAPITAL_FINAL.json")
    require(result["status"] == "complete_registered_confirmation_shard"
            and result["job_id"] == job["previous"] and result["freeze_sha256"] == frozen_sha
            and result["capital_final_sha256"] == sha(directory / "CAPITAL_FINAL.json")
            and result["completed_total_blocks"] == state["completed_blocks"] == job["block_indices"][0] - 1
            and not result["stop_further_shards"] and not state["all_four_hypotheses_crossed"],
            "The exact original sequential prefix changed or the registered family already stopped")
    for h in hypotheses():
        require(restore_capital(state["hypotheses"][h["hypothesis_id"]]["capital"]).count == state["completed_blocks"],
                "One hypothesis imported a different prefix length")
    return state, {"job_id": result["job_id"], "result_sha256": sha(directory / "RESULTS.json"),
                   "capital_final_sha256": sha(directory / "CAPITAL_FINAL.json"), "inventory_sha256": inventory_sha}


def execute(args, out, job, frozen, state, previous):
    p = protocol()
    frozen_sha = sha(args.freeze / "FROZEN.json")
    stage, issued, results, failures = "new_fresh_OS_issuance_after_complete_freeze", [], {}, []
    started, cpu = time.perf_counter(), time.process_time()
    try:
        write(out / "PLAN.json", {"job": job, "freeze_sha256": frozen_sha, "source_pins": frozen["source_pins"],
                                 "maximum_registered_blocks": 2048, "all_five_models_kept_in_every_issued_block": True})
        write(out / "CAPITAL_INITIAL.json", state)
        write(out / "PREDECESSOR.json", previous)
        # This is the only fresh scientific random source. Exact source/runtime,
        # all five complete payloads, four alpha claims and the previous full
        # shard have already been checked before any call to this function.
        for index in job["block_indices"]:
            folder = out / f"block-{index:04d}"
            folder.mkdir()
            declared = issue_fresh_case(frozen_sha, index)
            write(folder / "ISSUED.json", declared)
            issued.append(declared)
        write(out / "ISSUANCE.json", {"freeze_sha256": frozen_sha,
              "case_ids_in_original_order": [row["case_id"] for row in issued],
              "issued_block_indices": job["block_indices"], "new_OS_mask_draws": len(issued),
              "new_OS_63bit_primitive_seed_draws": 19 * len(issued),
              "all_model_and_hypothesis_freezes_preceded_every_new_draw": True,
              "seed_collision_count": sum(row["primitive_seed_collision_count"] for row in issued),
              "colliding_or_unfavorable_draws_replaced": False})
        stage = "bounded_workers_all_five_actual_models_per_block"
        worker_root = out / "workers"
        worker_root.mkdir()
        remaining = iter(issued)
        with ProcessPoolExecutor(max_workers=p["workers_per_shard"], mp_context=multiprocessing.get_context("spawn"),
                initializer=initialize_worker,
                initargs=(frozen["configuration"], str(args.freeze), str(worker_root))) as executor:
            pending = {}
            for _ in range(min(p["workers_per_shard"], len(issued))):
                row = next(remaining)
                future = executor.submit(evaluate_issued_block, str(out / f"block-{row['block_index']:04d}"))
                pending[future] = row
            while pending:
                done, _ = wait(tuple(pending), return_when=FIRST_COMPLETED)
                for future in done:
                    row = pending.pop(future)
                    try:
                        result = future.result()
                        require(result["block_index"] == row["block_index"] and result["case_id"] == row["case_id"],
                                "A worker returned a different original block")
                        results[row["block_index"]] = result
                    except BaseException as error:
                        failures.append({"block_index": row["block_index"], "case_id": row["case_id"],
                                         "exception": type(error).__name__, "message": str(error)})
                # Once any block fails, issue no additional scientific work.
                # Already running work finishes and remains part of the failed
                # population. Issued-but-unstarted seeds are also retained.
                if not failures:
                    for _ in range(len(done)):
                        row = next(remaining, None)
                        if row is None:
                            break
                        future = executor.submit(evaluate_issued_block, str(out / f"block-{row['block_index']:04d}"))
                        pending[future] = row
        stage = "original_block_order_exact_interval_and_Q64_capital"
        before = deepcopy(state)
        advances = []
        for row in issued:
            index = row["block_index"]
            if index not in results:
                break
            directory = out / f"block-{index:04d}"
            receipt = results[index]
            require(sha(directory / "OBSERVATION.json") == receipt["observation_sha256"]
                    and sha(directory / "ALL_FILES.json") == receipt["inventory_sha256"],
                    "The original completed block or inventory changed before capital advancement")
            observation = read(directory / "OBSERVATION.json")
            require(observation["status"] == "complete_twenty_path_native_risk_block"
                    and observation["case_id"] == row["case_id"]
                    and observation["source_pins"] == frozen["source_pins"]
                    and observation["population_sha256"] == frozen["population_sha256"]
                    and observation["objective_sha256"] == frozen["objective_sha256"]
                    and observation["model_sha256"] == {n: v["model_sha256"] for n, v in frozen["models"].items()},
                    "The original block source, all models, population or objective changed")
            state = advance(state, observation)
            write(out / f"CAPITAL-AFTER-{index:04d}.json", state)
            advances.append({**receipt, "capital_sha256": sha(out / f"CAPITAL-AFTER-{index:04d}.json")})
        if failures:
            write(out / "CAPITAL_COMPLETE_PREFIX.json", state)
            raise RuntimeError("One or more original blocks failed; no seed, block or hypothesis may be replaced")
        require(len(results) == len(issued) == len(advances)
                and state["completed_blocks"] == job["block_indices"][-1], "The full issued shard is incomplete")
        require(dependencies(frozen["configuration"]) == frozen["source_pins"]
                and detailed_environment() == frozen["detailed_environment"], "Source or backend changed during the shard")
        write(out / "CAPITAL_FINAL.json", state)
        write(out / "RESULTS.json", {"status": "complete_registered_confirmation_shard", "job_id": job["job_id"],
            "freeze_sha256": frozen_sha, "source_pins": frozen["source_pins"], "issued_blocks": len(issued),
            "all_five_models_per_block": True, "completed_total_blocks": state["completed_blocks"],
            "capital_initial_sha256": sha(out / "CAPITAL_INITIAL.json"), "capital_final_sha256": sha(out / "CAPITAL_FINAL.json"),
            "before_prefix_blocks": before["completed_blocks"], "complete_block_receipts_in_original_order": advances,
            "stop_further_shards": state["all_four_hypotheses_crossed"] or state["completed_blocks"] == 2048,
            "stop_reason": "all_four_ever_crossed_at_a_complete_shard_boundary" if state["all_four_hypotheses_crossed"]
                           else "maximum_2048_blocks_reached" if state["completed_blocks"] == 2048 else None,
            "complete_paths": 20 * len(issued), "core_transitions": 60 * len(issued), "media_files": 80 * len(issued),
            "actual_service_credits": 3700 * len(issued), "optimizer_updates": 0, "autograd_calls": 0,
            "cpu_seconds_of_parent_only": time.process_time() - cpu, "wall_seconds": time.perf_counter() - started,
            "complete_raw_artifacts_retained": True, "all_look_decisions_use_original_interval_upper_and_downward_Q64": True})
        inventory(out)
    except BaseException as error:
        write(out / "FAILED.json", {"job": job, "stage": stage, "freeze_sha256": frozen_sha,
            "issued_case_ids": [row["case_id"] for row in issued], "completed_worker_receipts": list(results.values()),
            "worker_failures": failures, "capital_complete_prefix": state,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "automatic_retry_or_replacement": False, "complete_confirmatory_family_claimed": False,
            "maximum_registered_blocks_not_reduced_to_a_successful_subset": 2048})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--predecessor", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.freeze, args.output = args.freeze.resolve(), args.output.resolve()
    if args.predecessor is not None:
        args.predecessor = args.predecessor.resolve()
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    frozen = verify_frozen(args.freeze)
    verify_inventory(args.freeze)
    require(dependencies(frozen["configuration"]) == frozen["source_pins"]
            and detailed_environment() == frozen["detailed_environment"]
            and checkpoint_map(Path(frozen["configuration"]["checkpoints"])) == frozen["checkpoint_files"]
            and frozen["population"] == {**population_definition(), "execution_environment": detailed_environment()}
            and frozen["objective"] == objective_definition(), "The complete original frozen family changed before seed issue")
    job = next((value for value in jobs() if value["job_id"] == args.job_id), None)
    require(job is not None, "Unknown registered maximum-population shard")
    state, previous = predecessor(args.predecessor, job, sha(args.freeze / "FROZEN.json"))
    require(state["freeze_sha256"] == sha(args.freeze / "FROZEN.json"), "Predecessor belongs to another frozen family")
    disjoint_output(args.output, [Path(__file__).resolve().parent, args.freeze,
        *map(Path, frozen["configuration"].values()), *map(Path, frozen["checkpoint_files"].values()),
        *([] if args.predecessor is None else [args.predecessor])])
    args.output.mkdir(parents=True, exist_ok=False)
    execute(args, args.output, job, frozen, state, previous)


if __name__ == "__main__":
    main()
