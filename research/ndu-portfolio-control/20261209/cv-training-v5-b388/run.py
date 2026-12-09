"""One predeclared block; no seed retry, endpoint selection, or implicit resume."""

import argparse
import platform
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

import numpy as np
import torch

from experiment import Experiment, qualification_admission, read, require, sha, verify_source, write
from plan import case, identity, jobs, read_protocol, runs


class Prefix:
    def __init__(self, operations, value):
        self.operations, self.value = operations, value

    def record(self, operation, event, address=()):
        self.operations.record(operation, event, (self.value, *address))


def inventory(root):
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "Aliased scientific output")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(root/"ALL_FILES.json", {"files": files, "file_count": len(files),
                                "raw_bytes_excluding_this_inventory": sum(v["bytes"] for v in files.values())})


def predecessor(directory, job, pins):
    require(directory is not None, "This block requires its complete original predecessor")
    result = read(directory/"RESULTS.json")
    require(result["status"] == "complete_training_block" and result["job_id"] == job["previous"]
            and result["source_pins"] == pins and result["actual_optimizer_updates"] == 15,
            "Predecessor job is incomplete, failed, replaced or from another study")
    checkpoint = directory/"FINAL.pt"
    receipt = read(directory/"FINAL.json")
    require(sha(directory/"FINAL.json") == result["final_receipt_sha256"]
            and sha(checkpoint) == result["final_checkpoint_sha256"] == receipt["sha256"],
            "Predecessor complete checkpoint differs")
    return checkpoint, receipt, result


def original_prefix(run, count):
    return [case("TRAIN", run["training_replicate"], i)["case_id"] for i in range(count)]


def execute(args, out, root, protocol, job, pins):
    experiment = None
    model = optimizer = None
    completed_ids, rows = [], []
    stage = "original_data_and_model_admission"
    started, cpu = time.perf_counter(), time.process_time()
    try:
        experiment = Experiment(args.source.resolve(), args.cv_source.resolve(), args.ancestors.resolve(), args.data.resolve(), protocol)
        operations = experiment.log_class(out)
        before_rng = experiment.random_identity()
        run = job.get("run") if job["role"] == "train" else next((r for r in runs() if r["run_id"] == job["endpoint"]), None)
        if job["previous"] is None:
            require(args.predecessor is None, "Unexpected predecessor would change the registered ancestry")
            model, imported = experiment.fresh()
            write(out/"ANCESTOR_IMPORT.json", imported)
            if job["role"] == "train":
                optimizer = experiment.optimizer(model, run["learning_rate"])
        else:
            stage = "strict_predecessor_restore"
            checkpoint, receipt, previous = predecessor(None if args.predecessor is None else args.predecessor.resolve(), job, pins)
            expected_completed = 15 if job["role"] == "train" else 30
            operations.record("restore", "attempt", (expected_completed,))
            model, optimizer, completed_ids = experiment.restore(checkpoint, receipt["sha256"], run, expected_completed, pins)
            operations.record("restore", "returned", (expected_completed,))
            require(completed_ids == original_prefix(run, expected_completed), "Restored complete case prefix differs")
            write(out/"PREDECESSOR.json", {"result_sha256": sha(args.predecessor/"RESULTS.json"),
                  "checkpoint_sha256": receipt["sha256"], "job_id": previous["job_id"]})

        write(out/"ADMISSION.json", {"job": job, "source_pins": pins,
              "environment": {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
                              "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()},
              "initial_model_sha256": experiment.digest(model.state_dict()),
              "initial_frozen_identity": experiment.frozen_identity(model),
              "parameter_order": [n for n,_ in experiment.parameters(model)]})
        if job["role"] == "train":
            initial = experiment.checkpoint(out/"INITIAL.pt", model, optimizer, run, len(completed_ids), completed_ids, pins)
            for declared in job["cases"]:
                require(declared["index"] == len(completed_ids), "The next original update is not contiguous")
                stage = "training_case_" + str(declared["index"])
                rows.append(experiment.step(model, optimizer, declared, run, out/f"update-{declared['index']:03d}",
                                            Prefix(operations, declared["index"])))
                completed_ids.append(declared["case_id"])
            require(completed_ids == original_prefix(run, 15*(job["block"]+1)), "The registered update prefix is incomplete")
            stage = "checkpoint_and_actual_second_instance_restore"
            operations.record("checkpoint", "attempt", (len(completed_ids),))
            final = experiment.checkpoint(out/"FINAL.pt", model, optimizer, run, len(completed_ids), completed_ids, pins)
            operations.record("checkpoint", "returned", (len(completed_ids),))
            operations.record("restore", "attempt", (len(completed_ids),))
            restored, restored_optimizer, restored_ids = experiment.restore(out/"FINAL.pt", final["sha256"], run, len(completed_ids), pins)
            operations.record("restore", "returned", (len(completed_ids),))
            require(restored_ids == completed_ids and experiment.validate(restored) == experiment.validate(model)
                    and experiment.digest(restored_optimizer.state_dict()) == experiment.digest(optimizer.state_dict()),
                    "Actual second model/Adam instance does not reproduce the full endpoint")
            write(out/"RESTORED.json", {"model_sha256": experiment.digest(restored.state_dict()),
                  "optimizer_sha256": experiment.digest(restored_optimizer.state_dict()),
                  "optimizer_step_counts": experiment.optimizer_step_counts(restored, restored_optimizer),
                  "completed_case_ids": restored_ids, "same_actual_state": True})
            result = {"status": "complete_training_block", "run": run, "completed_updates": len(completed_ids),
                      "actual_optimizer_updates": len(rows), "actual_autograd_calls": len(rows),
                      "initial_checkpoint_sha256": initial["sha256"], "final_checkpoint_sha256": final["sha256"],
                      "initial_receipt_sha256": sha(out/"INITIAL.json"), "restored_receipt_sha256": sha(out/"RESTORED.json"),
                      "final_receipt_sha256": sha(out/"FINAL.json"),
                      "updates": [{"case_id": r["case_id"], "index": r["index"], "preclip_norm": r["preclip_norm"],
                                   "whole_squared_displacement": r["whole_squared_displacement"],
                                   "receipt_sha256": sha(out/f"update-{r['index']:03d}"/"UPDATE.json")} for r in rows]}
        else:
            before = experiment.validate(model)
            optimizer_before = None if optimizer is None else experiment.digest(optimizer.state_dict())
            frozen = experiment.frozen_identity(model)
            # Keep the original gradient-enabled forward law, but make no backward call.
            for declared in job["cases"]:
                stage = "confirmation_case_" + str(declared["index"])
                _, row = experiment.task(model, declared, "parent_target_text_rb", out/f"case-{declared['index']:03d}",
                                          Prefix(operations, declared["index"]), False)
                rows.append(row)
            require(experiment.validate(model) == before and experiment.frozen_identity(model) == frozen
                    and (None if optimizer is None else experiment.digest(optimizer.state_dict())) == optimizer_before,
                    "Confirmation mutated its frozen endpoint or Adam state")
            result = {"status": "complete_confirmation_block", "endpoint": job["endpoint"], "cases": rows,
                      "model_sha256": experiment.digest(model.state_dict()), "actual_optimizer_updates": 0,
                      "actual_autograd_calls": 0, "no_parameter_or_optimizer_change": True}

        stage = "final_invariants"
        require(experiment.random_identity() == before_rng, "Global unowned RNG changed")
        require(len(rows) == (15 if job["role"] == "train" else 60), "Original scientific block incomplete")
        count = len(rows)
        for operation, expected in {"encode": 4*count, "shared": 12*count, "stop": 4*count,
                                    "delivery": 4*count, "target_readback": count, "kernel_loss": count,
                                    "autograd": result["actual_autograd_calls"],
                                    "optimizer_step": result["actual_optimizer_updates"]}.items():
            require(operations.counts.get(operation+"_attempt", 0) == operations.counts.get(operation+"_returned", 0) == expected,
                    "Actual operation count differs: " + operation)
        verify_source(args.source.resolve(), protocol["parent_source_manifest_file"], protocol["parent_source_manifest_sha256"])
        verify_source(args.cv_source.resolve(), "SOURCE_MANIFEST.json", protocol["cv_source_manifest_sha256"])
        verify_source(root, "SOURCE_MANIFEST.json", pins["training_source_manifest_sha256"])
        result.update(schema=protocol["schema"]+".block", job_id=job["job_id"], source_pins=pins,
                      complete_student_paths=4*count, core_transitions=12*count, media_files=16*count,
                      actual_operations=dict(operations.counts), operation_log_sha256=sha(out/"OPERATIONS.jsonl"),
                      wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu,
                      old_finite_population_new_innovations=True, new_latent_holdout_or_natural_generalization_claimed=False)
        write(out/"RESULTS.json", result)
        inventory(out)
    except BaseException as error:
        failed_state = None
        if model is not None:
            failed_state = out/"FAILED_STATE.pt"
            with failed_state.open("xb") as handle:
                torch.save({"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                            "parameter_gradients": {n:p.grad for n,p in model.named_parameters()},
                            "optimizer": None if optimizer is None else optimizer.state_dict(),
                            "completed_case_ids": completed_ids, "source_pins": pins}, handle)
        write(out/"FAILED.json", {"job": job, "source_pins": pins, "stage": stage,
              "completed_case_ids": completed_ids, "completed_rows": rows,
              "failed_state_sha256": None if failed_state is None else sha(failed_state),
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry": False, "partial_endpoint_is_not_30_updates": True,
              "registered_training_endpoints": 8, "registered_confirmation_cases": 1080})
        if not (out/"ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "ancestors", "data", "qualification", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--predecessor", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = read_protocol()
    job = next((j for j in jobs() if j["job_id"] == args.job_id), None)
    require(job is not None, "Unknown scientific job identity")
    own = verify_source(root, "SOURCE_MANIFEST.json")
    registration = read(root/"REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root/"PROTOCOL.json")
            and registration["population_sha256"] == identity(jobs()), "Frozen complete registration changed")
    parent = verify_source(args.source.resolve(), protocol["parent_source_manifest_file"], protocol["parent_source_manifest_sha256"])
    cv = verify_source(args.cv_source.resolve(), "SOURCE_MANIFEST.json", protocol["cv_source_manifest_sha256"])
    qualification = qualification_admission(args.qualification.resolve(), protocol)
    pins = {"training_source_manifest_sha256": own, "protocol_sha256": sha(root/"PROTOCOL.json"),
            "parent_source_manifest_sha256": parent, "cv_source_manifest_sha256": cv,
            "qualification": qualification, "ancestor_file_sha256": protocol["ancestor_file_sha256"],
            "kernel_profile": protocol["kernel_profile"], "core_profile": protocol["core_profile"],
            "population_sha256": identity(jobs())}
    proposed = args.output.resolve()
    for immutable in (root, args.source, args.cv_source, args.ancestors, args.data, args.qualification,
                      *([] if args.predecessor is None else [args.predecessor])):
        immutable = immutable.resolve()
        require(not proposed.is_relative_to(immutable) and not immutable.is_relative_to(proposed),
                "New output cannot contain or modify original input/source directories")
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output.resolve()
    write(out/"PLAN.json", {"job": job, "source_pins": pins})
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    execute(args, out, root, protocol, job, pins)


if __name__ == "__main__":
    main()
