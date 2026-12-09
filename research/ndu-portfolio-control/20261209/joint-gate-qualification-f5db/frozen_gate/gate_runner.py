"""One actual frozen FIT proposal, one alpha slot, one fresh joint gate."""

import argparse
from dataclasses import asdict
import os
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

from gate_admission import admit, completed_study, paths, proposal, restore_pair
from gate_io import inventory, read, require, sha, write


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "rr-source", "training-source", "study-source", "gate-math-source",
                 "ancestors", "data", "rr-qualification", "study-root", "family-directory", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        setattr(args, key, value.resolve())
    return args


def resources(args, protocol):
    fields = {line.split(":", 1)[0]: line.split(":", 1)[1].strip()
              for line in Path("/proc/meminfo").read_text().splitlines()}
    disk = os.statvfs(args.output)
    available = int(fields["MemAvailable"].split()[0]) * 1024
    free_bytes = disk.f_bavail * disk.f_frsize
    require(available >= protocol["minimum_start_available_memory_bytes"]
            and free_bytes >= protocol["minimum_start_free_bytes"]
            and disk.f_favail >= protocol["minimum_start_free_inodes"], "Actual original gate resources are insufficient")
    return {"available_memory_bytes": available, "free_bytes": free_bytes,
            "free_inodes": disk.f_favail, "logical_cpus": os.cpu_count()}


def main():
    args = arguments()
    root = Path(__file__).resolve().parent
    require(not args.output.is_relative_to(root) and not root.is_relative_to(args.output), "Output overlaps scientific source")
    for name, value in vars(args).items():
        if name != "output":
            require(not args.output.is_relative_to(value) and not value.is_relative_to(args.output),
                    "Output overlaps immutable source, original evidence or persistent alpha family")
    args.output.mkdir(parents=True, exist_ok=False)
    context = {"phase": "source_and_same_runtime_admission", "adapter": None}
    experiment = callback = operations = optimizer = None
    models, pins, result = {}, None, None
    start, cpu = time.perf_counter(), time.process_time()
    try:
        protocol = read(root / "PROTOCOL.json")
        require(args.family_directory.name == protocol["family_directory_basename"],
                "Do not replace the persistent one-use alpha family with a fresh directory")
        paths(args)
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        require(torch.is_grad_enabled(), "The unchanged qualified execution contract is gradient enabled")
        original, pins = admit(args, root, protocol)
        admitted_resources = resources(args, protocol)
        frozen, chosen, history = completed_study(args, original, pins)
        write(args.output / "ADMISSION.json", {"source_pins": pins, "actual_resources": admitted_resources,
              "fixed_candidate_from_complete_original_FIT": chosen, "original_study_history": history,
              "scientific_primary_draws": 0, "new_forward_paths": 0, "new_optimizer_updates": 0})
        context["phase"] = "actual_original_model_and_complete_candidate_checkpoint_restore"
        experiment, models, optimizer, restored, rng_before = restore_pair(
            args, original, pins, frozen, chosen, args.output)
        operations = experiment.log_class(args.output)
        from gate_parity import verify
        parity = verify(experiment, models["incumbent"], original, protocol,
                        args.output / "seed-map-parity", operations, context)
        require(parity["status"] == "complete_actual_seed_map_fork_parity"
                and parity["actual_counts"]["encode"] == 6 and parity["actual_counts"]["shared"] == 36
                and parity["actual_counts"]["delivery"] == 12 and len(parity["controls"]) == 3,
                "The actual original-path seed-map qualification is incomplete")
        proposed, complete_history = proposal(protocol, pins, restored, history,
                                              sha(args.output / "seed-map-parity/RESULTS.json"))
        from gate_controller import default_plan, run_joint_gate
        from gate_callback import NativeCallback
        from gate_readback import analyze
        from joint_gate import selected_model_if_current
        from proper_kernel import parent_native_kernel
        plan = default_plan(protocol["maximum_input_blocks"])
        require(plan.json() == protocol["joint_plan"], "The originally frozen statistical plan changed")
        write(args.output / "PROPOSAL.json", {"proposal": asdict(proposed), "history": complete_history,
              "qualification_finished_before_every_primary_draw": True, "primary_gate_blocks_so_far": 0})
        callback = NativeCallback(experiment, models, proposed, protocol, original, operations)
        context["phase"] = "single_alpha_slot_then_fresh_joint_gate"
        decision = run_joint_gate(plan, proposed, callback, parent_native_kernel,
                                  args.output / "gate", args.family_directory)
        context["phase"] = "complete_original_native_readback_before_model_choice"
        readback = analyze(args.output / "gate", plan, proposed, experiment.table)
        require(readback["complete_input_blocks"] == callback.actual_counts["input_blocks"]
                and readback["totals"]["outputs"] == callback.actual_counts["delivery"]
                and readback["totals"]["core"] == callback.actual_counts["shared"],
                "Native evidence readback differs from the actual complete model population")
        write(args.output / "READBACK.json", readback)
        actual = {"input_blocks": callback.actual_counts["input_blocks"],
                  "candidate_and_incumbent_primary_roots": callback.actual_counts["roots"],
                  "parity_roots": 6, "encode": 6 + callback.actual_counts["encode"],
                  "shared": 36 + callback.actual_counts["shared"],
                  "delivery": 12 + callback.actual_counts["delivery"],
                  "media_files": 48 + callback.actual_counts["media_files"], "autograd": 0, "optimizer_step": 0}
        for operation in ("encode", "shared", "delivery", "autograd", "optimizer_step"):
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == actual[operation],
                    "The complete original gate operation population differs")
        for arm, model in models.items():
            require(experiment.digest(model.state_dict()) == getattr(proposed.bindings, arm + "_model_sha256")
                    and experiment.frozen_identity(model) == restored["frozen_identity"]
                    and all(parameter.grad is None for parameter in model.parameters()),
                    "A qualified model changed after its frozen gate")
        require(experiment.digest(optimizer.state_dict()) == restored["candidate_optimizer_sha256"]
                and experiment.random_identity() == rng_before and admit(args, root, protocol)[1] == pins,
                "Optimizer, unowned RNG, source or actual numerical environment changed")
        selected = selected_model_if_current(decision, proposed.bindings)
        result = {"status": "complete_actual_registered_joint_NDU_and_proper_risk_gate",
                  "source_pins": pins, "proposal": asdict(proposed), "decision": decision,
                  "readback_sha256": sha(args.output / "READBACK.json"),
                  "actual_restore_sha256": sha(args.output / "ACTUAL_RESTORE.json"),
                  "actual_seed_map_parity_sha256": sha(args.output / "seed-map-parity/RESULTS.json"),
                  "actual_counts": actual, "actual_service_credits": 10*actual["encode"] + 40*actual["shared"] + 55*actual["delivery"],
                  "actual_operations": dict(operations.counts), "selected_immutable_model_sha256": selected,
                  "parameters_mutated_or_deployed": False, "original_incumbent_feasibility_not_previously_certified": True,
                  "claimed_guarantee_conditional_on_OS_independence_and_total_declared_numerical_law": True,
                  "numerical_forward_totality_proved": False, "natural_generalization_claimed": False,
                  "global_neural_optimum_or_KKT_claimed": False,
                  "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu}
        write(args.output / "RESULTS.json", result)
    except BaseException as error:
        adapter = context.pop("adapter", None)
        callback_context = None
        if callback is not None:
            callback_context = dict(callback.context)
            adapter = callback_context.pop("adapter", None) or adapter
        write(args.output / "FAILED.json", {"source_pins": pins, "stage": context,
              "callback_stage": callback_context, "last_actual_operation": None if adapter is None else adapter.last,
              "completed_native_blocks": [] if callback is None else callback.completed,
              "actual_operations": None if operations is None else dict(operations.counts),
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_seed_replacement_or_alpha_refund": False,
              "no_model_choice_admitted_without_complete_native_readback": True})
        raise
    finally:
        inventory(args.output)
    return result


if __name__ == "__main__":
    main()
