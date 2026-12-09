"""One qualified original-law candidate, one persistent alpha slot, one primary gate."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import signal
import sys
import time
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
QUALIFIED = HERE / "qualified_source"
sys.path.insert(0, str(QUALIFIED))
from manifest_validation import read, require, sha, verify_manifest


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "rr-source", "training-source", "study-source",
                 "ancestors", "data", "rr-qualification", "study-root", "qualification-output",
                 "family-directory", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    return args


def main(args):
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    protocol = read(HERE / "PROTOCOL.json")
    require(protocol["status"] == "frozen_before_primary_gate", "The complete primary protocol must be frozen first")
    own = verify_manifest(HERE, "SOURCE_MANIFEST.json", args.source_manifest_sha256, schema="hash_map")
    qualified_protocol = read(QUALIFIED / "PROTOCOL.json")
    qargs = SimpleNamespace(**vars(args))
    qargs.source_manifest_sha256 = protocol["qualification"]["source_manifest_sha256"]
    qargs.gate_math_source = QUALIFIED / "frozen_math"
    from qualify import admit, install_paths
    install_paths(qargs)
    from gate_io import inventory, write
    from main_lifecycle import canonical_paths, check_ledger, expected_ledger, publish
    canonical_paths(args, protocol, HERE)
    args.output.mkdir(parents=True, exist_ok=False)
    phase, pins, callback, operations, fence = "qualification_admission", None, None, None, None
    try:
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        require(torch.is_grad_enabled(), "Keep the exact qualified gradient-enabled numerical law")
        study, pins = admit(qargs, qualified_protocol)
        from admit_qualification import admit_completed_qualification
        qualification = protocol["qualification"]
        admitted = admit_completed_qualification(
            args.qualification_output, QUALIFIED,
            expected_source_manifest_sha256=qualification["source_manifest_sha256"],
            expected_result_sha256=qualification["result_sha256"],
            expected_inventory_sha256=qualification["inventory_sha256"],
            expected_bindings=protocol["qualified_bindings"],
            expected_environment=protocol["expected_environment"])
        from gate_resources_f5db import ResourceFence, admit_start
        admitted_resources = admit_start(args.output, protocol["physical_resources"])
        from gate_admission import completed_study, restore_pair
        frozen, chosen, history = completed_study(qargs, study, pins)
        require(chosen == protocol["candidate_run_id"] == qualified_protocol["candidate"]["run_id"]
                and frozen["endpoints"][chosen]["checkpoint_sha256"]
                == qualified_protocol["candidate"]["checkpoint_sha256"],
                "The prior fixed FIT-only proposal changed")
        for name, expected in qualified_protocol["completed_study_artifacts"].items():
            require(sha(args.study_root / name) == expected, "A fixed complete study artifact changed: " + name)
        write(args.output / "ADMISSION.json", {
            "qualification": admitted, "source_pins": pins, "source_manifest_sha256": own["manifest_sha256"],
            "resources": admitted_resources, "fixed_FIT_candidate": chosen,
            "new_primary_issues": 0, "new_neural_forwards": 0, "alpha_reserved": False})
        phase = "restore_original_pair_without_new_qualification_forwards"
        experiment, models, optimizer, restored, rng_before = restore_pair(
            qargs, study, pins, frozen, chosen, args.output)
        from gate_controller import default_plan, run_joint_gate
        from gate_callback import NativeCallback
        from gate_streams import specification
        from joint_gate import Bindings, Proposal, digest, selected_model_if_current
        from native_readback_fork import analyze
        from proper_kernel import parent_native_kernel
        from qualification_readback import target_order
        plan = default_plan(protocol["maximum_input_blocks"])
        require(plan.json() == protocol["joint_plan"] == qualified_protocol["primary_gate_reference_plan"],
                "The old fixed statistical plan changed")
        bindings = Bindings(**protocol["qualified_bindings"])
        for arm in models:
            require(restored[arm + "_model_sha256"] == getattr(bindings, arm + "_model_sha256"),
                    "Actual restored model differs from the eight-root qualification")
        complete_history = {**history, "actual_restore": restored, "complete_qualification_admission": admitted,
                            "primary_source_manifest_sha256": own["manifest_sha256"],
                            "primary_protocol_sha256": sha(HERE / "PROTOCOL.json"),
                            "qualified_source_pins": pins, "confirmation_or_qualification_reselection": False}
        proposed = Proposal(protocol["candidate_index"], bindings, digest(complete_history))
        write(args.output / "PROPOSAL.json", {
            "proposal": asdict(proposed), "history": complete_history,
            "qualification_finished_before_any_alpha_reservation": True,
            "new_primary_issues_before_freeze": 0, "new_qualification_neural_forwards": 0})
        operations = experiment.log_class(args.output)
        callback = NativeCallback(experiment, models, proposed, qualified_protocol, study, operations)
        fence = ResourceFence(callback, protocol["physical_resources"], started_wall, started_cpu)
        ledger_expected, ledger_hashes = expected_ledger(plan, proposed, specification()), {}

        def actual_callback(case, directory):
            nonlocal ledger_hashes
            ledger_hashes = check_ledger(args.family_directory, ledger_expected, ledger_hashes)
            offset = operations.path.stat().st_size if operations.path.exists() else 0
            block = fence(case, directory)
            with operations.path.open("rb") as stream:
                stream.seek(offset)
                rows = [json.loads(line) for line in stream]
            timing = target_order(rows, case)
            write(directory / "TARGET_ORDER_READBACK.json", timing)
            return block

        phase = "single_persistent_alpha_slot_and_fresh_primary_blocks"
        canonical_paths(args, protocol, HERE)
        fence.require_deadlines()
        decision = run_joint_gate(plan, proposed, actual_callback, parent_native_kernel,
                                  args.output / "gate", args.family_directory)
        require(decision["status"] in ("admitted_both_conditions", "retained_budget_exhausted"),
                "The fixed Q64/13-bet/2048 plan cannot normally stop at zero capital")
        require(decision["status"] != "retained_budget_exhausted"
                or decision["completed_input_blocks"] == plan.maximum_blocks,
                "Early nonacceptance must be a failure, not normal exhaustion")
        phase = "complete_native_readback_before_any_usable_model_choice"
        readback = analyze(args.output / "gate", plan, proposed, experiment.table)
        require(readback["complete_input_blocks"] == callback.actual_counts["input_blocks"] == len(fence.rows)
                and readback["totals"]["outputs"] == callback.actual_counts["delivery"]
                and readback["totals"]["core"] == callback.actual_counts["shared"],
                "Native readback differs from the actual complete neural population")
        write(args.output / "READBACK.json", readback)
        counts = callback.actual_counts
        expected_operations = {"encode": counts["encode"], "shared": counts["shared"],
            **{name: counts["delivery"] for name in ("stop", "decoder", "emission", "delivery")},
            "target_readback": counts["input_blocks"], "autograd": 0, "optimizer_step": 0}
        for operation, count in expected_operations.items():
            require([operations.counts.get(operation + "_" + event, 0) for event in ("attempt", "returned")]
                    == [count, count], "Incomplete original primary operation population: " + operation)
        phase = "final_model_optimizer_rng_source_and_persistent_alpha_identity"
        def final_identity():
            for arm, model in models.items():
                require(experiment.digest(model.state_dict()) == getattr(bindings, arm + "_model_sha256")
                        and experiment.frozen_identity(model) == restored["frozen_identity"]
                        and all(parameter.grad is None for parameter in model.parameters()), "Frozen model changed")
            require(experiment.digest(optimizer.state_dict()) == restored["candidate_optimizer_sha256"]
                    and experiment.random_identity() == rng_before and admit(qargs, qualified_protocol)[1] == pins,
                    "Optimizer, global RNG, numerical backend, or exact original sources changed")
            verify_manifest(HERE, "SOURCE_MANIFEST.json", own["manifest_sha256"], schema="hash_map")
            check_ledger(args.family_directory, ledger_expected, ledger_hashes)
            return fence.require_deadlines()

        elapsed = final_identity()
        selected = selected_model_if_current(decision, bindings)
        write(args.output / "RESOURCES.json", {
            "admitted": admitted_resources, "policy": protocol["physical_resources"], "completed_blocks": fence.rows,
            "accounted_native_bytes_exclude_later_observations_and_outer_receipts": True,
            "logical_service_credits_are_not_physical_upper_bounds": True})
        result = {"schema": protocol["schema"], "status": "complete_outer_verified_primary_gate",
            "source_manifest_sha256": own["manifest_sha256"], "source_pins": pins, "proposal": asdict(proposed),
            "qualification_admission": admitted, "decision": decision,
            "readback_sha256": sha(args.output / "READBACK.json"),
            "actual_restore_sha256": sha(args.output / "ACTUAL_RESTORE.json"),
            "resource_receipt_sha256": sha(args.output / "RESOURCES.json"),
            "absolute_persistent_alpha_family": str(args.family_directory), "alpha_ledger_sha256": ledger_hashes,
            "actual_counts": counts, "actual_operations": expected_operations,
            "actual_logged_operations": dict(operations.counts),
            "new_qualification_forwards": 0, "new_autograd_calls": 0, "optimizer_updates": 0,
            "selected_immutable_model_sha256": selected, "parameters_mutated_or_deployed": False,
            "conditional_on_OS_independence_and_total_declared_numerical_law": True,
            "numerical_totality_or_natural_generalization_or_global_optimum_proved": False,
            "usable_result_requires_final_marker_and_successful_platform_exit": True,
            "elapsed_before_final_inventory": elapsed}
        phase = "durable_raw_inventory_then_final_completion_marker"
        publish(args.output, own["manifest_sha256"], result, final_identity)
    except BaseException as error:
        context = None if callback is None else dict(callback.context)
        adapter = None if context is None else context.pop("adapter", None)
        failure = {"phase": phase, "source_pins": pins, "callback_context": context,
                   "last_operation": None if adapter is None else adapter.last,
                   "actual_operations": None if operations is None else dict(operations.counts),
                   "completed_callbacks": [] if callback is None else callback.completed,
                   "complete_callback_blocks_may_exceed_committed_capital_prefix": True,
                   "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
                   "candidate_accepted_or_usable": False, "alpha_slot_not_refunded_if_already_claimed": True,
                   "automatic_retry_seed_replacement_or_new_family": False}
        try:
            write(args.output / "FAILED.json", failure)
            if not (args.output / "ALL_FILES.json").exists():
                inventory(args.output)
        except OSError as retention_error:
            error.add_note("Failure-prefix receipt retention also failed: " + repr(retention_error))
        raise


if __name__ == "__main__":
    def interrupted(_signal, _frame):
        raise TimeoutError("The fixed primary execution was interrupted; its alpha and raw prefix are final")

    signal.signal(signal.SIGTERM, interrupted)
    main(arguments())
