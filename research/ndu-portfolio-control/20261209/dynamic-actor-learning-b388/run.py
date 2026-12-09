"""One registered, bounded, all-evidence FIT/training/confirmation shard."""

import argparse
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

import torch

from actor_experiment import experiment_class
from admission import dependencies, environment, preceding_dynamic, study_qualification, verify_barrier
from common import inventory, read, require, sha, write
from fixed_family import words
from plan import case, cases_for, jobs, protocol, runs


class Prefix:
    def __init__(self, operations, value):
        self.operations, self.value = operations, value

    def record(self, operation, event, address=()):
        self.operations.record(operation, event, (self.value, *address))


def original_prefix(run, count):
    return [case("TRAIN", i, run["training_replicate"])["case_id"] for i in range(count)]


def predecessor(directory, job, pins):
    require(directory is not None, "A complete original predecessor is required")
    result, final = read(directory / "RESULTS.json"), read(directory / "FINAL.json")
    require(result["status"] == "complete_training_block" and result["job_id"] == job["previous"]
            and result["source_pins"] == pins and result["actual_optimizer_updates"] == 15,
            "The registered predecessor is failed, replaced or incomplete")
    require(sha(directory / "FINAL.json") == result["final_receipt_sha256"]
            and sha(directory / "FINAL.pt") == result["final_checkpoint_sha256"] == final["sha256"],
            "The complete predecessor model/Adam artifact changed")
    return result, final


def execute(args, root, job, p, pins):
    out = args.output
    experiment = model = optimizer = operations = None
    rows, completed = [], []
    stage = "full_original_data_and_ancestor_admission"
    started, cpu = time.perf_counter(), time.process_time()
    try:
        selection = barrier = None
        if job["role"] == "CONFIRMATION":
            require(args.freeze is not None, "Confirmation must follow the complete global freeze barrier")
            barrier, selection = verify_barrier(args.freeze, pins)
            write(out / "CONFIRMATION_BARRIER.json", {"freeze_sha256": sha(args.freeze / "FROZEN.json"),
                  "selection_sha256": sha(args.freeze / "FIT_SELECTION.json")})
        else:
            require(args.freeze is None, "No confirmation selection may enter FIT or actor training")
        run = job.get("run")
        if job["role"] == "FIT":
            profile, fixed = "fixed_word", words(190, 3)[job["word_indices"][0]]["actions"]
        elif job["role"] == "TRAIN":
            profile, fixed = run["information_profile"], None
        else:
            profile = job["information_profile"]
            fixed = selection["selected_actions"] if profile == "fixed_word" else None
        Experiment = experiment_class(args.training_source)
        experiment = Experiment(args.source, args.cv_source, args.ancestors, args.data, p, profile, fixed)
        operations = experiment.log_class(out)
        before_rng = experiment.random_identity()
        if job["previous"] is None:
            require(args.predecessor is None, "An unexpected predecessor changes the fixed ancestry")
            model, imported = experiment.fresh()
            write(out / "ANCESTOR_IMPORT.json", imported)
            if job["role"] == "TRAIN":
                optimizer = experiment.optimizer(model, run["learning_rate"])
        else:
            stage = "complete_predecessor_restore"
            previous, final = predecessor(args.predecessor, job, pins)
            count = 15 * job["block"] if job["role"] == "TRAIN" else 120
            if job["role"] == "CONFIRMATION":
                frozen = next(row for row in barrier["trained_endpoints"] if row["run_id"] == run["run_id"])
                require(final["sha256"] == frozen["final_checkpoint_sha256"], "Confirmation did not use its frozen endpoint")
            operations.record("restore", "attempt", (count,))
            model, optimizer, completed = experiment.restore(args.predecessor / "FINAL.pt", final["sha256"], run, count, pins)
            operations.record("restore", "returned", (count,))
            require(completed == original_prefix(run, count)
                    and experiment.frozen_identity(model) == experiment.ancestor_frozen_identity,
                    "The exact training prefix or frozen generator changed on restore")
            write(out / "PREDECESSOR.json", {"job_id": previous["job_id"], "result_sha256": sha(args.predecessor / "RESULTS.json"),
                  "checkpoint_sha256": final["sha256"], "receipt_sha256": sha(args.predecessor / "FINAL.json")})
        write(out / "ADMISSION.json", {"job": job, "source_pins": pins, "environment": environment(),
              "initial_model_sha256": experiment.digest(model.state_dict()),
              "ancestor_frozen_generator_sha256": experiment.ancestor_frozen_identity,
              "updated_parameter_order": [n for n, _ in experiment.parameters(model)],
              "gradient_enabled_parameter_blocks": 59, "updated_parameter_blocks": 4,
              "actual_information_profile": profile})
        if job["role"] == "TRAIN":
            initial = experiment.checkpoint(out / "INITIAL.pt", model, optimizer, run, len(completed), completed, pins)
            for declared in cases_for(job):
                require(declared["index"] == len(completed), "The next actual update is not the original contiguous case")
                stage = f"actor_update_{declared['index']}"
                row = experiment.step(model, optimizer, declared, run, out / f"update-{declared['index']:03d}",
                                      Prefix(operations, declared["index"]))
                require(experiment.frozen_identity(model) == experiment.ancestor_frozen_identity,
                        "An actual update changed any non-actor value")
                rows.append(row)
                completed.append(declared["case_id"])
            count = 15 * (job["block"] + 1)
            require(completed == original_prefix(run, count), "The complete registered actor prefix is missing")
            final = experiment.checkpoint(out / "FINAL.pt", model, optimizer, run, count, completed, pins)
            operations.record("restore", "attempt", (count,))
            restored, restored_optimizer, restored_ids = experiment.restore(out / "FINAL.pt", final["sha256"], run, count, pins)
            operations.record("restore", "returned", (count,))
            require(restored_ids == completed and experiment.validate(restored) == experiment.validate(model)
                    and experiment.digest(restored_optimizer.state_dict()) == experiment.digest(optimizer.state_dict())
                    and set(experiment.optimizer_step_counts(model, optimizer).values()) == {count},
                    "Actual second-instance complete model/Adam restoration differs")
            write(out / "RESTORED.json", {"same_actual_state": True, "completed_case_ids": restored_ids,
                  "model_sha256": experiment.digest(restored.state_dict()),
                  "optimizer_sha256": experiment.digest(restored_optimizer.state_dict()),
                  "optimizer_step_counts": experiment.optimizer_step_counts(restored, restored_optimizer)})
            result = {"status": "complete_training_block", "run": run, "completed_updates": count,
                      "actual_optimizer_updates": 15, "actual_autograd_calls": 15,
                      "initial_checkpoint_sha256": initial["sha256"], "final_checkpoint_sha256": final["sha256"],
                      "initial_receipt_sha256": sha(out / "INITIAL.json"), "final_receipt_sha256": sha(out / "FINAL.json"),
                      "restored_receipt_sha256": sha(out / "RESTORED.json"),
                      "updates": [{"case_id": row["case_id"], "index": row["index"], "preclip_norm": row["preclip_norm"],
                                   "whole_squared_displacement": row["whole_squared_displacement"],
                                   "receipt_sha256": sha(out / f"update-{row['index']:03d}" / "UPDATE.json")} for row in rows]}
            tasks = [row["task"] for row in rows]
        else:
            before = experiment.validate(model)
            optimizer_before = None if optimizer is None else experiment.digest(optimizer.state_dict())
            word_indices = job["word_indices"] if job["role"] == "FIT" else [None]
            for word_index in word_indices:
                parent = out
                if word_index is not None:
                    parent = out / f"word-{word_index:03d}"
                    parent.mkdir()
                    experiment.fixed_actions = words(190, 3)[word_index]["actions"]
                for declared in cases_for(job):
                    stage = {"word_index": word_index, "case_index": declared["index"], "role": job["role"]}
                    _, row = experiment.task(model, declared, "actor_score_leave_other_complete_path",
                                             parent / f"case-{declared['index']:03d}",
                                             Prefix(operations, (word_index, declared["index"])), False)
                    rows.append({**row, "word_index": word_index})
            require(experiment.validate(model) == before
                    and experiment.frozen_identity(model) == experiment.ancestor_frozen_identity
                    and (None if optimizer is None else experiment.digest(optimizer.state_dict())) == optimizer_before,
                    "Read-only FIT or confirmation changed its complete model/Adam state")
            tasks = rows
            result = {"status": "complete_fixed_FIT_block" if job["role"] == "FIT" else "complete_confirmation_block",
                      "cases": rows, "actual_optimizer_updates": 0, "actual_autograd_calls": 0,
                      "model_sha256": experiment.digest(model.state_dict()), "no_parameter_or_optimizer_change": True,
                      "endpoint": job.get("endpoint"), "word_indices": job.get("word_indices")}
        stage = "complete_original_operation_and_source_invariants"
        expected_tasks = 15 if job["role"] == "TRAIN" else (30 * len(job["word_indices"]) if job["role"] == "FIT" else 60)
        require(len(tasks) == expected_tasks and experiment.random_identity() == before_rng,
                "A task denominator or unowned RNG changed")
        for operation, count in {"encode": 4 * len(tasks), "stop": 4 * len(tasks), "delivery": 4 * len(tasks),
                                 "decoder": 4 * len(tasks), "emission": 4 * len(tasks), "target_readback": len(tasks),
                                 "kernel_loss": len(tasks), "autograd": result["actual_autograd_calls"],
                                 "optimizer_step": result["actual_optimizer_updates"],
                                 "gradient_clip": result["actual_optimizer_updates"],
                                 "actor": sum(row["stochastic_actor_draws"] for row in tasks),
                                 "verify": sum(row["verification_decoder_calls"] for row in tasks)}.items():
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == count, "Operation population differs: " + operation)
        actual_core = sum(row["core_transitions"] for row in tasks)
        require(sum(operations.counts.get(a + "_attempt", 0) for a in ("shared", "image", "audio", "video", "text"))
                == sum(operations.counts.get(a + "_returned", 0) for a in ("shared", "image", "audio", "video", "text"))
                == actual_core, "An actual selected core transition is missing")
        current = dependencies(args, root)
        require(all(pins[key] == value for key, value in current.items()), "An executing source changed")
        result.update(schema=p["schema"] + ".block", job_id=job["job_id"], source_pins=pins,
                      complete_student_paths=4 * len(tasks), media_files=16 * len(tasks), core_transitions=actual_core,
                      stochastic_actor_draws=sum(row["stochastic_actor_draws"] for row in tasks),
                      verification_decoder_calls=sum(row["verification_decoder_calls"] for row in tasks),
                      actual_service_credits=sum(sum(row["service_credits_each_path"]) for row in tasks),
                      ancestor_frozen_generator_sha256=experiment.ancestor_frozen_identity,
                      actual_operations=operations.counts, operation_log_sha256=sha(out / "OPERATIONS.jsonl"),
                      wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu,
                      broad_natural_generalization_or_recursive_NDU_optimality_claimed=False)
        write(out / "RESULTS.json", result)
        inventory(out)
    except BaseException as error:
        failure_state = None
        if model is not None:
            path = out / "FAILED_STATE.pt"
            with path.open("xb") as handle:
                torch.save({"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                            "parameter_gradients": {n: p.grad for n, p in model.named_parameters()},
                            "optimizer": None if optimizer is None else optimizer.state_dict(),
                            "completed_case_ids": completed, "source_pins": pins}, handle)
            failure_state = sha(path)
        write(out / "FAILED.json", {"job": job, "source_pins": pins, "stage": stage,
              "completed_case_ids": completed, "completed_rows": rows, "failed_state_sha256": failure_state,
              "operations": None if operations is None else operations.counts,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry": False, "planned_main_paths_remain": 34920,
              "partial_actor_prefix_is_not_a_120_update_endpoint": True})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "dynamic-source", "training-source", "ancestors", "data",
                 "dynamic-qualification", "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--predecessor", type=Path)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, key, value.resolve())
    return args


def main():
    args = arguments()
    root, p = Path(__file__).resolve().parent, protocol()
    job = next((j for j in jobs() if j["job_id"] == args.job_id), None)
    require(job is not None, "Unknown complete scientific shard")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    pins = dependencies(args, root)
    pins["preceding_dynamic_qualification"] = preceding_dynamic(args.dynamic_qualification, p)
    pins["actor_information_qualification"] = study_qualification(args.qualification, pins)
    for immutable in (root, args.source, args.cv_source, args.dynamic_source, args.training_source, args.ancestors,
                      args.data, args.dynamic_qualification, args.qualification,
                      *([] if args.predecessor is None else [args.predecessor]), *([] if args.freeze is None else [args.freeze])):
        require(not args.output.is_relative_to(immutable) and not immutable.is_relative_to(args.output),
                "New output may not alter any existing source or evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "PLAN.json", {"job": job, "source_pins": pins})
    execute(args, root, job, p, pins)


if __name__ == "__main__":
    main()
