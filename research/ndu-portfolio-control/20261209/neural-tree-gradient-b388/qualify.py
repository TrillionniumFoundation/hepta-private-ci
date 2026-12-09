"""Complete real neural whole-tree gradient qualification, without updates."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True

from admission import inventory, preceding_qualification, read, require, sha, verify_source, write
from plan import cases, identity, read_protocol


class ScopedLog:
    def __init__(self, log, prefix):
        self.log, self.prefix = log, prefix

    def record(self, operation, event, address=()):
        self.log.record(operation, event, (self.prefix, *address))


def execute(args, out, root, protocol, registered, pins):
    import numpy as np
    import torch
    from components import exact
    from gradients import differentiate
    from live_tree import LiveTree
    from moments import PairedMoments
    from numerical import root_interval
    from objective import build
    from original import admit, compare_tree
    from valuation import attach_values
    from subtree_eb import qualify_forest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, validate_model
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import OperationLog, global_random_identity, save_tensors
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_learning_v1.data import LearningTargetTable

    started, cpu = time.perf_counter(), time.process_time()
    operations = OperationLog(out)
    stage, adapter, model, completed = "exact_components_and_prior_admission", None, None, []
    try:
        exact(root, out / "COMPONENTS.json")
        environment = {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
                       "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}
        pins["prior_numerical_qualification"] = preceding_qualification(args.qualification, protocol, environment)
        original = admit(args.prefix_result, protocol)
        require(read(args.prefix_result / "RESULTS.json")["environment"] == environment,
                "The complete live/detached parity must use the same original environment")
        write(out / "ORIGINAL_PREFIX_ADMISSION.json", original)
        before_rng = global_random_identity()
        stage = "original_model_and_full_data_admission"
        table = LearningTargetTable(args.data)
        entry = next(row for row in read(args.ancestors / "CHECKPOINTS.json")["checkpoints"]
                     if row["label"] == protocol["ancestor"])
        require(entry["file_sha256"] == protocol["ancestor_file_sha256"]
                and entry["model_sha256"] == protocol["ancestor_model_sha256"], "Wrong original ancestor")
        model, imported = load_sampled_ancestor(args.ancestors, entry)
        configure(model)
        execution = validate_model(model)
        before = tensor_digest(model.state_dict())
        before_buffers = tensor_digest(dict(model.named_buffers()))
        require(before == protocol["imported_model_sha256"] and model.config["core_profile"] == protocol["core_profile"],
                "Wrong fixed model or sampled numerical profile")
        names = [name for name, p in model.named_parameters() if p.requires_grad]
        require(len(names) == 55 and sum(p.numel() for p in model.parameters() if p.requires_grad) == 589968,
                "Wrong complete generator parameter population")
        write(out / "ADMISSION.json", {"source_pins": pins, "environment": environment,
              "ancestor": imported, "model_sha256": before, "execution": execution, "parameter_order": names,
              "original_prefix_inventory_sha256": original["inventory_sha256"]})
        inputs, specifications = {}, {}
        forests = {mask: [] for mask in protocol["masks"]}
        forest_cases = {mask: [] for mask in protocol["masks"]}
        pairs = (("raw", "subtree_baseline"), ("raw", "whole_tree_gaussian_cv"),
                 ("subtree_baseline", "whole_tree_gaussian_cv"))
        moments = {(mask, left, right): PairedMoments(names) for mask in protocol["masks"] for left, right in pairs}
        for mask in protocol["masks"]:
            declared = next(row for row in registered if row["mask"] == mask)
            arrays, provenance = table.public(mask, declared["input_seed"])
            require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                    "Only the original seven immutable public fields enter the encoder")
            spec = read(args.prefix_result / f"mask-{mask:02d}" / "SPECIFICATION.json")
            require(array_sha(arrays) == spec["bindings"]["input"] and spec["bindings"]["model"] == before,
                    "The registered fixed input or original complete model changed")
            public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
            inputs[mask], specifications[mask] = (arrays, public), spec
            folder = out / f"input-{mask:02d}"
            folder.mkdir()
            write(folder / "INPUT.json", provenance)
            write(folder / "SPECIFICATION.json", spec)
            np.savez_compressed(folder / "PUBLIC.npz", **arrays)
        for declared in registered:
            mask = declared["mask"]
            here = out / (declared["role"].lower() + f"-mask-{mask:02d}-rep-{declared['replicate']:02d}")
            here.mkdir()
            write(here / "CASE.json", declared)
            arrays, public = inputs[mask]
            spec = specifications[mask]
            log = ScopedLog(operations, declared["case_id"])
            local = {**protocol, "schema": declared["namespace"]}
            adapter = LiveTree(model, local, log)
            stage = {"case_id": declared["case_id"], "phase": "complete_live_state_tree"}
            tree, leaves = adapter.build(public, mask, here / "tree", spec["bindings"])
            require(len(adapter.edge_scores) == 168 and [list(leaf["address"]) for leaf in leaves]
                    == [row["address"] for row in declared["emission"]], "Incomplete registered factor/leaf population")
            if declared["role"] == "LIVE_PARITY":
                stage = {"case_id": declared["case_id"], "phase": "entire_original_detached_tree_comparison"}
                parity = compare_tree(args.prefix_result / f"mask-{mask:02d}" / "tree", here / "tree", here / "PARITY.json")
                row = {"case_id": declared["case_id"], "role": declared["role"], "mask": mask,
                       "replicate": declared["replicate"], "status": "complete_live_parity_tree",
                       "parity_sha256": sha(here / "PARITY.json"), "comparison_counts": parity["comparison_counts"],
                       "new_complete_outputs": 128, "new_core_transitions": 168, "autograd_calls": 0}
            else:
                stage = {"case_id": declared["case_id"], "phase": "post_delivery_target_decode"}
                selected = [next(leaf for leaf in leaves if leaf["address"] == (i, 0, 0)) for i in range(4)]
                receipts = [{"particle": i, "status": leaf["receipt"]["status"],
                             "path_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                             "observation_sha256": leaf["receipt"]["observation_sha256"]}
                            for i, leaf in enumerate(selected)]
                log.record("target_readback", "attempt", ())
                targets, weights, sampled, target_receipt = table.full_targets(arrays, mask, declared["target_seeds"], receipts)
                log.record("target_readback", "returned", ())
                write(here / "TARGETS.json", target_receipt)
                valuation = attach_values(leaves, targets, weights, protocol["terminal_dyadic_bits"])
                write(here / "TREE.json", tree)
                stage = {"case_id": declared["case_id"], "phase": "whole_tree_native_and_proxy_objectives"}
                forms, objective, functional_tree, baselines = build(protocol, leaves, adapter.edge_scores, targets, weights)
                enclosure = root_interval(tree, protocol)
                raw_value = F.from_float(float(forms["raw"].detach()))
                numerical_error = max(abs(raw_value - endpoint) for endpoint in enclosure)
                require(numerical_error <= F(1, 10**12), "Observed tree primal failed the registered outward comparison")
                objective.update(native_nested_outward_interval=list(map(str, enclosure)),
                                 observed_binary64_primal_abs_error_upper=str(numerical_error))
                write(here / "OBJECTIVE.json", objective)
                stage = {"case_id": declared["case_id"], "phase": "three_complete_first_order_vectors"}
                gradients, gradient_receipt = differentiate(forms, model, leaves, baselines, here, log, declared["case_id"])
                pair_receipts = {}
                for left, right in pairs:
                    receipt, vectors = moments[mask, left, right].add(gradients[left], gradients[right])
                    pair_receipts[left + "__" + right] = receipt
                    del vectors
                write(here / "PAIRED_MOMENTS_INCREMENT.json", pair_receipts)
                row = {"case_id": declared["case_id"], "role": declared["role"], "mask": mask,
                       "replicate": declared["replicate"], "status": "complete_gradient_tree",
                       "objective_sha256": sha(here / "OBJECTIVE.json"), "gradient_sha256": sha(here / "GRADIENTS.json"),
                       "tree_sha256": sha(here / "TREE.json"), "valuation": valuation,
                       "root_inverse": float(forms["raw"].detach()), "new_complete_outputs": 128,
                       "new_core_transitions": 168, "autograd_calls": 3}
                forests[mask].append(tree)
                forest_cases[mask].append(declared["case_id"])
                del forms, functional_tree, baselines, targets, weights, sampled, gradients, gradient_receipt, selected
            require(tensor_digest(model.state_dict()) == before and tensor_digest(dict(model.named_buffers())) == before_buffers
                    and validate_model(model) == execution and all(p.grad is None for p in model.parameters()),
                    "A qualification tree changed the fixed model, buffers, execution profile or gradients")
            write(here / "RESULTS.json", row)
            completed.append(row)
            adapter.leaves.clear()
            adapter.edge_scores.clear()
            adapter = None
            del leaves, tree
        stage = "complete_fixed_population_and_EB_value_reading"
        expected = {"encode": 27, "shared": 4536, "stop": 3456, "decoder": 3456, "emission": 3456,
                    "delivery": 3456, "target_readback": 24, "autograd": 72, "optimizer_step": 0}
        for operation, count in expected.items():
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == count, "Wrong actual operation count: " + operation)
        summaries, value_certificates = [], []
        for mask in protocol["masks"]:
            directory = out / f"summary-mask-{mask:02d}"
            directory.mkdir()
            for left, right in pairs:
                summary = moments[mask, left, right].save(directory / (left + "__" + right + ".npz"))
                require(summary["independent_replicates"] == 8, "Covariance used an incomplete new tree population")
                summaries.append({"mask": mask, "left": left, "right": right, "statistics": summary})
            wanted = [c["case_id"] for c in registered if c["mask"] == mask and c["role"] == "GRADIENT"]
            require(forest_cases[mask] == wanted and len(wanted) == 8, "Old/parity trees entered the new EB population")
            certificate = qualify_forest(forests[mask], specifications[mask], read(root / "eb" / "PLAN_N64.json"), f"mask-{mask:02d}")
            write(directory / "EB_VALUE_CERTIFICATE.json", certificate)
            value_certificates.append({"mask": mask, "new_tree_case_ids": wanted,
                "certificate_sha256": sha(directory / "EB_VALUE_CERTIFICATE.json"),
                "independent_first_level_subtrees": 64, "root_inverse_interval": certificate["root_inverse_interval"],
                "root_utility_interval": certificate["root_utility_interval"],
                "source_gradient_target_remains_J_8_4_4": True})
        require(global_random_identity() == before_rng and [r["case_id"] for r in completed] == [c["case_id"] for c in registered],
                "Unowned RNG or frozen complete case population changed")
        verify_source(args.source, protocol["parent_manifest_file"], pins["parent_source_manifest_sha256"])
        verify_source(args.cv_source, "SOURCE_MANIFEST.json", pins["cv_source_manifest_sha256"])
        verify_source(args.prefix_source, "SOURCE_MANIFEST.json", pins["prefix_source_manifest_sha256"])
        verify_source(root, "SOURCE_MANIFEST.json", pins["source_manifest_sha256"])
        write(out / "RESULTS.json", {"schema": protocol["schema"] + ".result", "status": "complete_registered_tree_gradient_qualification",
            "source_pins": pins, "environment": environment, "completed": completed, "summaries": summaries,
            "conditional_EB_value_certificates": value_certificates, "actual_operations": operations.counts,
            "new_live_parity_outputs": 384, "new_gradient_outputs": 3072, "all_complete_outputs": 3456,
            "actual_core_transitions": 4536, "actual_media_files": 13824, "actual_encoder_executions": 27,
            "complete_generator_gradient_vectors": 72, "optimizer_updates": 0, "clipping_calls": 0,
            "actual_tariff_credits": 371790, "model_unchanged_sha256": before,
            "finite_tree_training_objective": "J_(8,4,4)=E[nested-root-inverse-plug-in]",
            "population_NDU_gradient_or_training_improvement_claimed": False,
            "total_law_and_independent_base_innovations_remain_assumptions": True,
            "all_primary_replicates_retained_without_favorable_variance_threshold": True,
            "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu})
        inventory(out)
    except BaseException as error:
        if model is not None:
            save_tensors(out / "FAILED_MODEL.pt", {"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                         "gradients": {name: p.grad for name, p in model.named_parameters()}})
        write(out / "FAILED.json", {"stage": stage, "source_pins": pins, "completed_case_ids": [r["case_id"] for r in completed],
              "last_native_operation": None if adapter is None else adapter.last, "actual_operations": operations.counts,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_or_replacement": False, "partial_population_is_not_a_complete_qualification": True})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "prefix-source", "prefix-result", "ancestors", "data", "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name in vars(args):
        setattr(args, name, getattr(args, name).resolve())
    root = Path(__file__).resolve().parent
    protocol = read_protocol()
    registered = cases(protocol)
    own = verify_source(root, "SOURCE_MANIFEST.json")
    parent = verify_source(args.source, protocol["parent_manifest_file"], protocol["parent_source_manifest_sha256"])
    cv = verify_source(args.cv_source, "SOURCE_MANIFEST.json", protocol["cv_source_manifest_sha256"])
    prefix = verify_source(args.prefix_source, "SOURCE_MANIFEST.json", protocol["prefix_source_manifest_sha256"])
    require(sha(root / "theory" / "MANIFEST.json") == protocol["tree_theory_manifest_sha256"]
            and sha(root / "eb" / "MANIFEST.json") == protocol["EB_manifest_sha256"]
            and sha(root / "eb" / "PLAN_N64.json") == protocol["EB_plan_sha256"],
            "The registered whole-tree identities or single-look EB plan changed")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and registration["population_sha256"] == identity(registered), "Frozen population/protocol changed")
    for immutable in (root, args.source, args.cv_source, args.prefix_source, args.prefix_result, args.ancestors, args.data, args.qualification):
        require(not args.output.is_relative_to(immutable) and not immutable.is_relative_to(args.output), "Output overlaps immutable evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    pins = {"source_manifest_sha256": own, "parent_source_manifest_sha256": parent, "cv_source_manifest_sha256": cv,
            "prefix_source_manifest_sha256": prefix, "protocol_sha256": sha(root / "PROTOCOL.json"),
            "population_sha256": identity(registered), "tree_theory_manifest_sha256": sha(root / "theory" / "MANIFEST.json"),
            "EB_manifest_sha256": sha(root / "eb" / "MANIFEST.json"), "EB_plan_sha256": sha(root / "eb" / "PLAN_N64.json")}
    write(args.output / "PLAN.json", {"cases": registered, "source_pins": pins})
    for directory in (args.cv_source, args.source, root / "eb"):
        sys.path.insert(0, str(directory))
    # Both sealed reader packages contain components.py. The executable study
    # module must win; the EB directory is present only for its original imports.
    sys.path.insert(0, str(root))
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    execute(args, args.output, root, protocol, registered, pins)


if __name__ == "__main__":
    main()
