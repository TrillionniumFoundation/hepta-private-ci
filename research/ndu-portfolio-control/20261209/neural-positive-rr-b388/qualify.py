"""Actual positive-RR neural NDU qualification; no training or seed replacement."""

import argparse
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True

from admission import inventory, preceding_qualification, read, require, sha, verify_source, write
from plan import cases, identity, innovation_admission, profile, read_protocol


def execute(args, out, root, protocol, registered, pins):
    import numpy as np
    import torch
    import PIL
    from case_runner import run
    from components import exact
    from geometry import predraw, realized_counts
    from moments import PairedMoments
    from values import certificate
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, validate_model
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import OperationLog, global_random_identity, save_tensors
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_learning_v1.data import LearningTargetTable

    started, cpu = time.perf_counter(), time.process_time()
    operations = OperationLog(out)
    model, completed = None, []
    context = {"stage": "exact_components_and_same_runtime_admission", "adapter": None}
    try:
        exact(root, protocol, out / "COMPONENTS.json")
        environment = {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
                       "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}
        pins["prior_numerical_qualification"] = preceding_qualification(args.qualification, protocol, environment)
        before_rng = global_random_identity()
        p = profile(protocol)
        context["stage"] = "all_auxiliary_shapes_before_any_neural_execution"
        shapes = predraw(p, registered)
        counts = realized_counts(shapes)
        require(counts["encode"] == 55 and counts["RR_candidate_roots"] == 196
                and counts["autograd"] == 147, "Actual presampled population differs")
        write(out / "ALL_PREDRAWN_SHAPES.json", {"cases": shapes, "actual_presampled_counts": counts,
              "no_encoder_or_generator_was_called_before_this_file": True})
        context["stage"] = "original_model_and_full_data_admission"
        require(sha(args.data / "RESULTS.json") == protocol["data_result_sha256"], "Original data result changed")
        table = LearningTargetTable(args.data)
        entry = next(row for row in read(args.ancestors / "CHECKPOINTS.json")["checkpoints"] if row["label"] == protocol["ancestor"])
        require(entry["file_sha256"] == protocol["ancestor_file_sha256"]
                and entry["model_sha256"] == protocol["ancestor_model_sha256"], "Wrong original ancestor")
        model, imported = load_sampled_ancestor(args.ancestors, entry)
        configure(model)
        execution = validate_model(model)
        before, buffers = tensor_digest(model.state_dict()), tensor_digest(dict(model.named_buffers()))
        require(before == protocol["imported_model_sha256"] and model.config["core_profile"] == protocol["core_profile"],
                "Wrong fixed model or sampled numerical profile")
        names = [name for name, param in model.named_parameters() if param.requires_grad]
        require(len(names) == 55 and sum(param.numel() for param in model.parameters() if param.requires_grad) == 589968,
                "Wrong complete generator derivative population")
        write(out / "ADMISSION.json", {"source_pins": pins, "environment": environment, "pillow": PIL.__version__,
              "ancestor": imported, "model_sha256": before, "execution": execution, "parameter_order": names,
              "all_predrawn_shapes_sha256": sha(out / "ALL_PREDRAWN_SHAPES.json")})
        inputs = {}
        pairs = (("raw", "subtree_baseline"), ("raw", "whole_tree_gaussian_cv"),
                 ("subtree_baseline", "whole_tree_gaussian_cv"))
        moments = {(mask, left, right): PairedMoments(names) for mask in protocol["masks"] for left, right in pairs}
        intervals, primary_ids = ({mask: [] for mask in protocol["masks"]} for _ in range(2))
        for mask in protocol["masks"]:
            declared = next(row for row in registered if row["mask"] == mask)
            arrays, provenance = table.public(mask, declared["input_seed"])
            require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                    "Only the original seven immutable public fields enter the encoder")
            public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
            spec = {"bindings": {"input": array_sha(arrays), "model": before,
                    "profile": identity(p.specification()), "policy": protocol["schedule"],
                    "generation_source": pins["parent_source_manifest_sha256"],
                    "full_target_data": protocol["data_result_sha256"]}, "preference": p.specification()}
            inputs[mask] = arrays, public, spec
            folder = out / f"input-{mask:02d}"
            folder.mkdir()
            write(folder / "INPUT.json", provenance)
            write(folder / "SPECIFICATION.json", spec)
            with (folder / "PUBLIC.npz").open("xb") as handle:
                np.savez_compressed(handle, **arrays)
        for declared, geometry in zip(registered, shapes, strict=True):
            require(declared["case_id"] == geometry["case_id"], "Predrawn geometry order changed")
            row, values = run(model, declared, geometry, protocol, p, inputs, table, out, operations,
                              moments, pairs, before, buffers, execution, context)
            completed.append(row)
            if declared["role"] == "PRIMARY":
                intervals[declared["mask"]].extend(values)
                primary_ids[declared["mask"]].append(declared["case_id"])
        context["stage"] = "complete_population_reading"
        for operation in ("encode", "shared", "stop", "decoder", "emission", "delivery", "target_readback", "autograd", "optimizer_step"):
            require(operations.counts.get(operation + "_attempt", 0) == operations.counts.get(operation + "_returned", 0)
                    == counts[operation], "Actual native operation population differs: " + operation)
        summaries, certificates = [], []
        for mask in protocol["masks"]:
            directory = out / f"summary-mask-{mask:02d}"
            directory.mkdir()
            for left, right in pairs:
                summary = moments[mask, left, right].save(directory / (left + "__" + right + ".npz"))
                require(summary["independent_replicates"] == 16, "Incomplete primary paired-vector population")
                summaries.append({"mask": mask, "left": left, "right": right, "statistics": summary})
            wanted = [row["case_id"] for row in registered if row["role"] == "PRIMARY" and row["mask"] == mask]
            require(primary_ids[mask] == wanted and len(wanted) == 16, "Control/old/partial case entered the primary population")
            reading = certificate(intervals[mask], p)
            write(directory / "HOEFFDING_VALUE_CERTIFICATE.json", reading)
            certificates.append({"mask": mask, "primary_case_ids": wanted, "value_certificate": reading,
                "certificate_sha256": sha(directory / "HOEFFDING_VALUE_CERTIFICATE.json")})
        require(global_random_identity() == before_rng and [row["case_id"] for row in completed]
                == [row["case_id"] for row in registered], "Global RNG or complete registered population changed")
        verify_source(args.source, protocol["parent_manifest_file"], pins["parent_source_manifest_sha256"])
        verify_source(args.cv_source, "SOURCE_MANIFEST.json", pins["cv_source_manifest_sha256"])
        verify_source(root, "SOURCE_MANIFEST.json", pins["source_manifest_sha256"])
        write(out / "RESULTS.json", {"schema": protocol["schema"] + ".result",
            "status": "complete_registered_positive_RR_neural_qualification", "source_pins": pins,
            "environment": environment, "pillow": PIL.__version__, "completed": completed,
            "summaries": summaries, "conditional_population_NDU_certificates": certificates,
            "actual_operations": operations.counts, "presampled_population_counts": counts,
            "actual_complete_outputs": counts["delivery"], "actual_core_transitions": counts["shared"],
            "actual_media_files": counts["media_files"], "actual_encoder_executions": counts["encode"],
            "actual_tariff_credits": counts["actual_tariff_credits"], "complete_generator_gradient_vectors": 147,
            "optimizer_updates": 0, "gradient_clipping_calls": 0, "model_unchanged_sha256": before,
            "profile": p.specification(), "analytic_cost_and_bias_bounds": {"cost": p.expected_cost(), "bounds": p.bounds()},
            "finite_training_target": "J_L=E[positive capped RR inverse value], L=4",
            "population_gradient_or_training_improvement_claimed": False,
            "total_law_and_IID_base_innovations_remain_assumptions": True,
            "all_primary_replicates_retained_without_variance_threshold": True,
            "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu})
        inventory(out)
    except BaseException as error:
        if model is not None:
            save_tensors(out / "FAILED_MODEL.pt", {"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                         "gradients": {name: param.grad for name, param in model.named_parameters()}})
        adapter = context["adapter"]
        write(out / "FAILED.json", {"stage": context["stage"], "source_pins": pins,
              "completed_case_ids": [row["case_id"] for row in completed], "actual_operations": operations.counts,
              "last_native_operation": None if adapter is None else adapter.last,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_or_replacement": False, "partial_population_is_not_complete": True})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "ancestors", "data", "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name in vars(args):
        setattr(args, name, getattr(args, name).resolve())
    root = Path(__file__).resolve().parent
    protocol, registered = read_protocol(), cases(read_protocol())
    own = verify_source(root, "SOURCE_MANIFEST.json")
    parent = verify_source(args.source, protocol["parent_manifest_file"], protocol["parent_source_manifest_sha256"])
    cv = verify_source(args.cv_source, "SOURCE_MANIFEST.json", protocol["cv_source_manifest_sha256"])
    require(sha(root / "rr" / "MANIFEST.json") == protocol["positive_rr_manifest_sha256"], "RR theory manifest changed")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and registration["population_sha256"] == identity(registered)
            and registration["innovation_admission"] == innovation_admission(protocol, registered), "Frozen study plan changed")
    for immutable in (root, args.source, args.cv_source, args.ancestors, args.data, args.qualification):
        require(not args.output.is_relative_to(immutable) and not immutable.is_relative_to(args.output), "Output overlaps immutable evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    pins = {"source_manifest_sha256": own, "parent_source_manifest_sha256": parent, "cv_source_manifest_sha256": cv,
            "protocol_sha256": sha(root / "PROTOCOL.json"), "population_sha256": identity(registered),
            "positive_rr_manifest_sha256": sha(root / "rr" / "MANIFEST.json")}
    write(args.output / "PLAN.json", {"cases": registered, "source_pins": pins,
          "innovation_admission": registration["innovation_admission"]})
    for directory in (args.cv_source, args.source, root / "numeric", root / "rr"):
        sys.path.insert(0, str(directory))
    sys.path.insert(0, str(root))
    try:
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        execute(args, args.output, root, protocol, registered, pins)
    except BaseException as error:
        if not (args.output / "FAILED.json").exists():
            write(args.output / "BOOTSTRAP_FAILURE.json", {"stage": "runtime_import_or_bootstrap", "exception": type(error).__name__,
                  "message": str(error), "traceback": traceback.format_exc(), "source_pins": pins,
                  "no_success_claim": True, "automatic_retry": False})
        if not (args.output / "ALL_FILES.json").exists():
            inventory(args.output)
        raise


if __name__ == "__main__":
    main()
