"""Registered real Hepta prefix trees and conditional harmonic-NDU valuation."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True

from admission import inventory, preceding_qualification, read, require, sha, verify_source, write
from plan import identity, population, read_protocol


def execute(args, out, root, protocol, registered, pins):
    import numpy as np
    import torch
    from native_tree import NativeTree
    from nested_value import qualify
    from parity import verify as verify_parity
    from valuation import attach_values
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import FEES
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, validate_model
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import OperationLog, global_random_identity, save_tensors
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_learning_v1.data import LearningTargetTable
    from proper_joint_training_v1.plan import DATA_RESULT_SHA

    started, cpu = time.perf_counter(), time.process_time()
    operations = OperationLog(out)
    stage, model, adapter, completed = "preceding_numerical_qualification", None, None, []
    try:
        environment = {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
                       "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}
        pins["preceding_qualification"] = preceding_qualification(args.qualification, protocol, environment)
        require(DATA_RESULT_SHA == protocol["data_result_sha256"], "Original target qualification differs")
        require({name: FEES[name] for name in ("encode", "shared", "stop", "delivery")}
                == protocol["service_tariff"], "The original service tariff changed")
        before_rng = global_random_identity()
        stage = "complete_original_data_and_model_admission"
        table = LearningTargetTable(args.data)
        entry = next(row for row in read(args.ancestors / "CHECKPOINTS.json")["checkpoints"]
                     if row["label"] == protocol["ancestor"])
        require(entry["file_sha256"] == protocol["ancestor_file_sha256"]
                and entry["model_sha256"] == protocol["ancestor_model_sha256"], "Frozen ancestor differs")
        model, imported = load_sampled_ancestor(args.ancestors, entry)
        configure(model)
        execution = validate_model(model)
        before = tensor_digest(model.state_dict())
        require(before == read(args.qualification / "ADMISSION.json")["model_sha256"]
                and model.config["core_profile"] == protocol["core_profile"], "Qualified model/profile changed")
        named = [(name, p) for name, p in model.named_parameters() if p.requires_grad]
        require(len(named) == 55 and sum(p.numel() for _, p in named) == 589968
                and torch.is_grad_enabled() and all(p.grad is None for p in model.parameters()),
                "Original score-retaining forward profile required, with no accumulated derivatives")
        before_buffers = tensor_digest(dict(model.named_buffers()))
        write(out / "ADMISSION.json", {"source_pins": pins, "environment": environment, "ancestor": imported,
              "model_sha256": before, "complete_execution_snapshot": execution,
              "parameter_order": [name for name, _ in named], "backward_and_optimizer_calls": 0,
              "data_admission_hashes_all_original_bytes_before_case_execution": True,
              "case_target_decode_and_evaluation_only_after_complete_student_tree": True})
        adapter = NativeTree(model, protocol, operations)
        for declared in registered["cases"]:
            mask = declared["mask"]
            here = out / f"mask-{mask:02d}"
            here.mkdir()
            stage = {"mask": mask, "phase": "public_input_and_frozen_bindings"}
            arrays, provenance = table.public(mask, declared["input_seed"])
            require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                    "Only the seven immutable visible fields enter the generator")
            public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
            write(here / "INPUT.json", provenance)
            np.savez_compressed(here / "PUBLIC.npz", **arrays)
            bindings = {"model": before,
                "encoder": identity({"parent": pins["parent_source_manifest_sha256"], "method": "encode", "model": before}),
                "input": array_sha(arrays),
                "target": identity({"data_result": DATA_RESULT_SHA, "mask": mask, "public": array_sha(arrays),
                                    "rule": "original-full-visible-public-conditional-law"}),
                "preference": identity(protocol["preference"]),
                "kernel": identity({"parent": pins["parent_source_manifest_sha256"], "profile": protocol["core_profile"]}),
                "policy": identity({"schedule": protocol["schedule"], "branching": protocol["branching"],
                                    "service_credits": protocol["initial_service_credits"]})}
            specification = {"schema": "hepta.harmonic-prefix-tree.v1", "role": "QUALIFICATION",
                "branching": protocol["branching"], "income": protocol["preference"]["income"],
                "beta": protocol["preference"]["beta"], "terminal_inverse_bounds": ["1/2", "1"],
                "alpha": protocol["per_tree_alpha"], "last_step_includes_complete_emission": True,
                "total_bounded_kernel_is_an_assumption": True, "bindings": bindings}
            write(here / "SPECIFICATION.json", specification)
            stage = {"mask": mask, "phase": "all_real_complete_prefix_edges_and_deliveries"}
            tree, leaves = adapter.build(public, mask, here / "tree", bindings)
            require([leaf["address"] for leaf in leaves]
                    == [tuple(row["address"]) for row in declared["emissions"]], "Registered leaf population differs")
            stage = {"mask": mask, "phase": "unchanged_original_path_parity_replay"}
            parity = verify_parity(model, public, declared["intentional_original_path_parity_reuse"],
                                   here / "tree", here / "original-parity", operations, mask, leaves[0])
            stage = {"mask": mask, "phase": "full_conditional_target_decode_after_all_128_deliveries"}
            guard_leaves = [next(leaf for leaf in leaves if leaf["address"] == (i, 0, 0)) for i in range(4)]
            guards = [{"particle": i, "status": leaf["receipt"]["status"],
                       "path_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                       "observation_sha256": leaf["receipt"]["observation_sha256"]}
                      for i, leaf in enumerate(guard_leaves)]
            require(len({leaf["address"][0] for leaf in guard_leaves}) == 4,
                    "The unchanged four-delivery guard requires four different independent root branches")
            operations.record("target_readback", "attempt", (mask,))
            targets, weights, sampled, target_receipt = table.full_targets(arrays, mask, declared["target_seeds"], guards)
            operations.record("target_readback", "returned", (mask,))
            write(here / "TARGETS.json", target_receipt)
            write(here / "TARGET_TIMING.json", {"all_128_students_and_parity_delivered_before_case_target_decode": True,
                  "unchanged_parent_target_reader_used": True, "guard_leaf_addresses": [[i, 0, 0] for i in range(4)],
                  "all_other_shared_prefix_leaves_are_not_claimed_IID": True,
                  "posterior_or_target_passed_to_model_or_innovation_address": False,
                  "original_data_admission_is_a_full_byte_hash_check_not_an_OS_access_boundary": True})
            stage = {"mask": mask, "phase": "directed_real_media_terminal_intervals"}
            valuation = attach_values(leaves, targets, weights, protocol["terminal_dyadic_bits"])
            write(here / "TREE.json", tree)
            stage = {"mask": mask, "phase": "registered_conditional_nested_value_reader"}
            certificate = qualify(tree, specification)
            write(here / "CERTIFICATE.json", certificate)
            point = certificate["nested_estimator_numerical_interval"]
            result = {"mask": mask, "bindings": bindings, "status": "complete_conditional_tree_qualification",
                "complete_outputs": 128, "core_transitions": 168, "additional_original_parity_paths": 1,
                "certificate_sha256": sha(here / "CERTIFICATE.json"), "tree_sha256": sha(here / "TREE.json"),
                "target_receipt_sha256": sha(here / "TARGETS.json"), "valuation": valuation,
                "parity_sha256": sha(here / "original-parity" / "PARITY.json"),
                "nested_estimator_inverse_interval": point,
                "nested_estimator_utility_interval": [str(1 / F(point[1])), str(1 / F(point[0]))],
                "conditional_confidence_inverse_interval": certificate["root_inverse_interval"],
                "conditional_confidence_utility_interval": certificate["root_utility_interval"],
                "confidence_alpha": protocol["per_tree_alpha"],
                "point_estimator_is_unbiased_for_the_nested_population_value": False,
                "total_bounded_kernel_is_an_assumption": True}
            write(here / "RESULTS.json", result)
            completed.append(result)
            del public, arrays, tree, leaves, targets, weights, parity, sampled
        stage = "complete_population_invariants"
        require(tensor_digest(model.state_dict()) == before
                and tensor_digest(dict(model.named_buffers())) == before_buffers
                and validate_model(model) == execution and all(p.grad is None for p in model.parameters()),
                "Zero-update evaluation changed model, buffers, execution profile, or gradients")
        require(global_random_identity() == before_rng, "An unowned global RNG changed")
        expected = {"encode": 6, "shared": 513, "stop": 387, "decoder": 387, "emission": 387,
                    "delivery": 387, "target_readback": 3, "autograd": 0, "optimizer_step": 0}
        for operation, count in expected.items():
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == count,
                    "Incomplete or undeclared actual operation: " + operation)
        tariff = sum(FEES[name] * expected[name] for name in ("encode", "shared", "stop", "delivery"))
        require(tariff == protocol["actual_tariff_credits"], "Actual prefix-work service accounting differs")
        verify_source(args.source, protocol["parent_manifest_file"], pins["parent_source_manifest_sha256"])
        verify_source(root, "SOURCE_MANIFEST.json", pins["source_manifest_sha256"])
        require([row["mask"] for row in completed] == protocol["masks"], "Registered population changed")
        write(out / "RESULTS.json", {"schema": protocol["schema"] + ".result",
            "status": "complete_registered_conditional_qualification", "source_pins": pins,
            "environment": environment, "cases": completed, "actual_operations": operations.counts,
            "complete_tree_outputs": 384, "additional_original_path_parity_outputs": 3,
            "all_complete_outputs": 387, "actual_core_transitions": 513, "actual_media_files": 1548,
            "actual_encoder_executions": 6, "optimizer_updates": 0, "backward_calls": 0,
            "model_unchanged_sha256": before, "actual_tariff_credits": tariff,
            "hypothetical_separate_path_tariff_credits": 387 * 185,
            "physical_time_not_replaced_by_service_credits": True,
            "family_confidence_error_budget": protocol["family_alpha"],
            "confidence_is_conditional_on_total_bounded_law_and_independent_base_innovations": True,
            "completed_finite_run_does_not_prove_numerical_totality": True,
            "global_neural_optimality_or_learning_claimed": False,
            "all_registered_failures_retained_and_no_resampling": True,
            "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu})
        inventory(out)
    except BaseException as error:
        if model is not None:
            save_tensors(out / "FAILED_MODEL.pt", {"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                         "gradients": {name: p.grad for name, p in model.named_parameters()}})
        write(out / "FAILED.json", {"schema": protocol["schema"] + ".failure", "stage": stage,
              "source_pins": pins, "completed_masks": [row["mask"] for row in completed],
              "last_native_operation": None if adapter is None else adapter.last,
              "operations": operations.counts, "exception": type(error).__name__, "message": str(error),
              "traceback": traceback.format_exc(), "automatic_retry_or_seed_replacement": False,
              "partial_tree_is_not_a_complete_value_certificate": True})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "ancestors", "data", "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name in vars(args):
        setattr(args, name, getattr(args, name).resolve())
    root = Path(__file__).resolve().parent
    protocol = read_protocol()
    declared = population(protocol)
    own = verify_source(root, "SOURCE_MANIFEST.json")
    parent = verify_source(args.source, protocol["parent_manifest_file"], protocol["parent_source_manifest_sha256"])
    require(sha(root / "nested_value.py") == protocol["reader_sha256"], "The independently reviewed reader changed")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and registration["population_sha256"] == identity(declared), "The frozen registration changed")
    for immutable in (root, args.source, args.ancestors, args.data, args.qualification):
        require(not args.output.is_relative_to(immutable) and not immutable.is_relative_to(args.output),
                "Output may not contain or alter original sources or inputs")
    args.output.mkdir(parents=True, exist_ok=False)
    pins = {"source_manifest_sha256": own, "parent_source_manifest_sha256": parent,
            "protocol_sha256": sha(root / "PROTOCOL.json"), "population_sha256": identity(declared),
            "reader_sha256": sha(root / "nested_value.py")}
    write(args.output / "PLAN.json", {"population": declared, "source_pins": pins})
    sys.path.insert(0, str(args.source))
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    execute(args, args.output, root, protocol, declared, pins)


if __name__ == "__main__":
    main()
