"""Exactly one frozen study job; strict prefixes and no scientific retry."""

import argparse
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

from admission import inventory, read, require, sha, write
from study_admission import admit, load_experiment, paths


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "rr-source", "training-source", "ancestors", "data", "rr-qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("predecessor", "bridge-qualification", "freeze", "selection"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--job-id", required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    return args


def bridge_admission(directory, pins):
    require(directory is not None and not (directory / "FAILED.json").exists(), "Actual bridge qualification is required")
    result = read(directory / "RESULTS.json")
    require(result["source_pins"] == pins and result["job_id"] == "PREFLIGHT"
            and result["status"] == "complete_registered_RR_proper_risk_bridge_qualification"
            and result["actual_autograd_calls"] == 15 and result["actual_optimizer_updates"] == 0
            and len(result["cases"]) == 3 and result["counts"]["delivery"] == 27,
            "Actual complete combined-gradient/path qualification differs")
    return sha(directory / "RESULTS.json")


def evaluation_binding(args, job, pins, model, experiment):
    from study_plan import protocol, runs
    require(args.freeze is not None, "All endpoints must be frozen before FIT or confirmation")
    frozen = read(args.freeze / "FROZEN.json")
    require(frozen["status"] == "all_nine_original_endpoints_frozen_before_FIT" and frozen["source_pins"] == pins
            and set(frozen["endpoints"]) == {"ancestor", *[run["run_id"] for run in runs(protocol())]}
            and frozen["bridge_qualification_sha256"] == bridge_admission(args.bridge_qualification, pins),
            "Wrong complete endpoint freeze")
    endpoint = frozen["endpoints"][job["endpoint"]]
    require(endpoint["model_sha256"] == experiment.digest(model.state_dict()), "Loaded endpoint differs from pre-FIT freeze")
    if job["endpoint"] != "ancestor":
        require(str(args.predecessor) == endpoint["predecessor_directory"] and sha(args.predecessor / "FINAL.pt") == endpoint["checkpoint_sha256"],
                "Endpoint predecessor differs from the complete freeze")
    if job["role"] == "CONFIRMATION":
        require(args.selection is not None, "Complete FIT selection must precede every confirmation case")
        selection = read(args.selection / "SELECTION.json")
        require(selection["status"] == "complete_registered_FIT_selection_before_confirmation"
                and selection["freeze_sha256"] == sha(args.freeze / "FROZEN.json")
                and selection["source_pins"] == pins and selection["all_nine_endpoints_retained"]
                and len(selection["FIT_blocks"]) == 18, "Wrong complete FIT selection freeze")
    else:
        require(args.selection is None, "FIT cannot import later selection or confirmation evidence")


def execute(args, root, p, job, pins):
    import torch
    from plan import profile
    from rr_training_case import Prefix, evaluate, generate, release
    from study_geometry import counts, predraw
    from study_plan import prefix, runs
    from study_preflight import run as preflight
    from train_state import checkpoint, initial_dual, predecessor, restore
    from training_step import step

    start, cpu = time.perf_counter(), time.process_time()
    experiment = model = optimizer = None
    dual, completed_ids, rows = None, [], []
    context = {"phase": "pre_model_geometry", "adapter": None}
    operations = None
    try:
        rr_profile = profile(p)
        geometry = predraw(rr_profile, job["cases"])
        expected = counts(job["cases"], geometry)
        write(args.output / "ALL_PREDRAWN_SHAPES.json", {"cases": geometry, "counts": expected,
              "all_this_job_auxiliary_shapes_precede_every_new_model_call": True})
        if job["role"] != "PREFLIGHT":
            bridge_admission(args.bridge_qualification, pins)
        else:
            require(args.bridge_qualification is args.predecessor is args.freeze is args.selection is None,
                    "Preflight cannot import a trained endpoint or later stage")
        experiment = load_experiment(args, p)
        operations = experiment.log_class(args.output)
        rng_before = experiment.random_identity()
        run = job.get("run") or next((row for row in runs(p) if row["run_id"] == job.get("endpoint")), None)
        context["phase"] = "full_original_ancestor_or_predecessor_restore"
        if job["previous"] is None:
            require(args.predecessor is None, "Unexpected predecessor changes the original ancestry")
            model, imported = experiment.fresh()
            require(experiment.digest(model.state_dict()) == p["imported_model_sha256"], "Wrong fixed ancestor")
            write(args.output / "ANCESTOR_IMPORT.json", imported)
            if job["role"] == "TRAIN":
                optimizer = experiment.optimizer(model, run["learning_rate"])
                dual = initial_dual(run, p)
        else:
            path, receipt = predecessor(args.predecessor, job, pins)
            completed = 15 * job["block"] if job["role"] == "TRAIN" else 120
            operations.record("restore", "attempt", (completed,))
            model, optimizer, completed_ids, dual = restore(experiment, path, receipt["sha256"], run, completed, pins, p)
            operations.record("restore", "returned", (completed,))
            write(args.output / "PREDECESSOR.json", {"directory": str(args.predecessor), "result_sha256": sha(args.predecessor / "RESULTS.json"),
                  "checkpoint_sha256": receipt["sha256"], "completed_updates": completed})
        if job["role"] in ("FIT", "CONFIRMATION"):
            evaluation_binding(args, job, pins, model, experiment)
        else:
            require(args.freeze is args.selection is None, "Training/preflight cannot read later evaluation files")
        before = experiment.digest(model.state_dict())
        frozen_before = experiment.frozen_identity(model)
        optimizer_before = None if optimizer is None else experiment.digest(optimizer.state_dict())
        write(args.output / "ADMISSION.json", {"source_pins": pins, "job_id": job["job_id"], "initial_model_sha256": before,
              "initial_frozen_identity": frozen_before, "parameter_order": [name for name, _ in experiment.parameters(model)],
              "shapes_sha256": sha(args.output / "ALL_PREDRAWN_SHAPES.json"),
              "bridge_qualification_sha256": None if args.bridge_qualification is None else sha(args.bridge_qualification / "RESULTS.json"),
              "freeze_sha256": None if args.freeze is None else sha(args.freeze / "FROZEN.json"),
              "selection_sha256": None if args.selection is None else sha(args.selection / "SELECTION.json")})
        initial = None
        if job["role"] == "TRAIN":
            initial = checkpoint(experiment, args.output / "INITIAL.pt", model, optimizer, run, completed_ids, pins, dual, p)
        for declared, shape in zip(job["cases"], geometry, strict=True):
            require(shape["case_id"] == declared["case_id"], "Geometry does not belong to this original case")
            context.update(case_id=declared["case_id"], index=declared["index"])
            directory = args.output / f"case-{declared['index']:03d}"
            log = Prefix(operations, declared["case_id"])
            if job["role"] == "PREFLIGHT":
                row = preflight(experiment, model, declared, shape, p, rr_profile, directory, log, context)
            elif job["role"] == "TRAIN":
                require(declared["index"] == len(completed_ids), "Skipped or repeated update in the original training prefix")
                row, dual = step(experiment, model, optimizer, declared, shape, run, dual, p, rr_profile, directory, log, context)
                completed_ids.append(declared["case_id"])
            else:
                bundle = generate(experiment, model, declared, shape, p, rr_profile, directory, log, context)
                evaluated = evaluate(experiment, bundle, declared, p, rr_profile, directory, log, context)
                row = {**evaluated["summary"], "actual_autograd_calls": 0, "actual_optimizer_updates": 0}
                write(directory / "RESULTS.json", row)
                release(evaluated, context)
                del bundle, evaluated
            rows.append(row)
        if job["role"] == "TRAIN":
            require(completed_ids == prefix(p, run, 15 * (job["block"] + 1)), "Full registered update prefix was not completed")
            context["phase"] = "full_model_Adam_dual_checkpoint_and_actual_second_instance_restore"
            final = checkpoint(experiment, args.output / "FINAL.pt", model, optimizer, run, completed_ids, pins, dual, p)
            operations.record("restore", "attempt", (len(completed_ids),))
            second, second_optimizer, second_ids, second_dual = restore(experiment, args.output / "FINAL.pt", final["sha256"], run, len(completed_ids), pins, p)
            operations.record("restore", "returned", (len(completed_ids),))
            require(second_ids == completed_ids and second_dual == dual and experiment.validate(second) == experiment.validate(model)
                    and experiment.digest(second_optimizer.state_dict()) == experiment.digest(optimizer.state_dict()),
                    "Actual second-instance model/Adam/dual restore differs")
            write(args.output / "RESTORED.json", {"model_sha256": experiment.digest(second.state_dict()),
                  "optimizer_sha256": experiment.digest(second_optimizer.state_dict()), "dual_state": second_dual,
                  "optimizer_step_counts": experiment.optimizer_step_counts(second, second_optimizer),
                  "completed_case_ids": second_ids, "actual_second_instance_restore": True})
            result = {"status": "complete_registered_NDU_training_block", "run": run,
                      "completed_updates": len(completed_ids), "initial_checkpoint_sha256": initial["sha256"],
                      "final_checkpoint_sha256": final["sha256"], "final_receipt_sha256": sha(args.output / "FINAL.json"),
                      "restored_receipt_sha256": sha(args.output / "RESTORED.json"), "final_dual_state": dual}
        else:
            require(experiment.digest(model.state_dict()) == before and experiment.frozen_identity(model) == frozen_before
                    and (None if optimizer is None else experiment.digest(optimizer.state_dict())) == optimizer_before,
                    "Fixed-endpoint qualification or evaluation changed state")
            result = {"status": "complete_registered_RR_proper_risk_bridge_qualification" if job["role"] == "PREFLIGHT"
                                else "complete_registered_NDU_" + job["role"] + "_block",
                      "endpoint": job.get("endpoint"), "model_sha256": before}
        for operation in ("encode", "shared", "stop", "decoder", "emission", "delivery", "target_readback", "kernel_loss", "autograd", "gradient_clip", "optimizer_step"):
            require(operations.counts.get(operation + "_attempt", 0) == operations.counts.get(operation + "_returned", 0) == expected[operation],
                    "Actual operation population differs: " + operation)
        require(experiment.random_identity() == rng_before and all(param.grad is None for param in model.parameters()),
                "Global unowned RNG or accumulated gradients changed")
        require(admit(args, root, p, pins["population_sha256"]) == pins, "Source or exact runtime changed during the job")
        result.update(schema=p["schema"] + ".block", job_id=job["job_id"], source_pins=pins, cases=rows, counts=expected,
                      actual_autograd_calls=expected["autograd"], actual_optimizer_updates=expected["optimizer_step"],
                      actual_operations=operations.counts, wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu,
                      no_natural_generalization_or_constraint_certificate=True)
        write(args.output / "RESULTS.json", result)
        inventory(args.output)
    except BaseException as error:
        if model is not None:
            with (args.output / "FAILED_STATE.pt").open("xb") as handle:
                torch.save({"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                            "gradients": {name: param.grad for name, param in model.named_parameters()},
                            "optimizer": None if optimizer is None else optimizer.state_dict(), "dual_state": dual,
                            "completed_case_ids": completed_ids, "source_pins": pins}, handle)
        adapter = context.pop("adapter", None)
        write(args.output / "FAILED.json", {"job": job, "source_pins": pins, "stage": context,
              "last_operation": None if adapter is None else adapter.last,
              "completed_cases": rows, "completed_training_case_ids": completed_ids,
              "actual_operations": None if operations is None else operations.counts,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_or_seed_replacement": False, "successful_subset_is_not_the_registered_study": True})
        if not (args.output / "ALL_FILES.json").exists():
            inventory(args.output)
        raise


def main():
    args = arguments()
    root = Path(__file__).resolve().parent
    for name, value in vars(args).items():
        if name != "output" and isinstance(value, Path):
            require(not args.output.is_relative_to(value) and not value.is_relative_to(args.output), "Output overlaps original immutable evidence")
    require(not args.output.is_relative_to(root) and not root.is_relative_to(args.output), "Output overlaps scientific source")
    paths(args)
    from plan import identity
    from study_plan import jobs, protocol
    p = protocol()
    population = jobs(p)
    job = next((row for row in population if row["job_id"] == args.job_id), None)
    require(job is not None, "Unknown registered job")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json") and registration["population_sha256"] == identity(population),
            "Complete sealed registration changed")
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        pins = admit(args, root, p, identity(population))
        write(args.output / "PLAN.json", {"job": job, "source_pins": pins})
        execute(args, root, p, job, pins)
    except BaseException as error:
        if not (args.output / "FAILED.json").exists():
            write(args.output / "BOOTSTRAP_FAILURE.json", {"job_id": args.job_id, "exception": type(error).__name__,
                  "message": str(error), "traceback": traceback.format_exc(), "automatic_retry": False})
            inventory(args.output)
        raise


if __name__ == "__main__":
    main()
