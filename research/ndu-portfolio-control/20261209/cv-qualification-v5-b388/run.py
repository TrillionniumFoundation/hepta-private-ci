"""Run the sealed three-input qualification on untouched original model/data."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True

import numpy as np
import torch

from cv import MEDIA, build, require
from moments import PairedMoments


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def seed(schema, *parts):
    data = json.dumps([schema, *parts], separators=(",", ":")).encode()
    return int(hashlib.sha256(data).hexdigest()[:16], 16) % 2**63


def verify_seal(root, seal_name):
    seal = json.loads((root/seal_name).read_bytes())
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(not any(p.is_symlink() for p in root.rglob("*"))
            and actual == set(seal["files"])|{seal_name}, "Extra, missing or aliased source member")
    for name, expected in seal["files"].items():
        require(sha(root/name) == expected, "Sealed source changed: " + name)
    return sha(root/seal_name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--ancestors", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root/"PROTOCOL.json").read_bytes())
    source = args.source.resolve()
    manifest = source/protocol["parent_source_manifest_file"]
    require(sha(manifest) == protocol["parent_source_manifest_sha256"], "Wrong original scientific source")
    parent_seal = verify_seal(source, manifest.name)
    own_seal = verify_seal(root, "SOURCE_MANIFEST.json")
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output.resolve()
    started, cpu = time.perf_counter(), time.process_time()
    current = {"stage": "components", "mask": None, "replicate": None}
    completed = []
    try:
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        from components import run as component_run
        component_run(out/"COMPONENTS.json")
        sys.path.insert(0, str(source))
        current["stage"] = "numeric_v5_kernel_qualification"
        from kernel_gate import run as kernel_gate
        kernel_gate(out/"KERNEL_V5_QUALIFICATION.json")
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, validate_model
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import OperationLog, global_random_identity
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
        from proper_joint_data_v1.contract import array_sha
        from proper_joint_learning_v1.data import LearningTargetTable
        from proper_joint_rb_v1.gradients import _logit_check
        from proper_joint_rb_v1.loss import build_forms
        from proper_joint_rb_v1.path import complete_path_with_factors
        from cv_path import complete_path_with_cv_factors

        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        before_rng = global_random_identity()
        checkpoints = json.loads((args.ancestors/"CHECKPOINTS.json").read_bytes())["checkpoints"]
        entry = next(row for row in checkpoints if row["label"] == protocol["ancestor"])
        require(entry["file_sha256"] == protocol["ancestor_file_sha256"] and entry["model_sha256"] == protocol["ancestor_model_sha256"],
                "The frozen ancestor changed")
        model, imported = load_sampled_ancestor(args.ancestors, entry)
        configure(model)
        before = tensor_digest(model.state_dict())
        before_execution = validate_model(model)
        require(all(p.grad is None for p in model.parameters()), "Ancestor has accumulated gradients")
        named = [(n,p) for n,p in model.named_parameters() if p.requires_grad]
        require(len(named) == 55 and sum(p.numel() for _,p in named) == 589968, "Generator parameter population changed")
        table = LearningTargetTable(args.data.resolve())
        write(out/"ADMISSION.json", {"protocol_sha256": sha(root/"PROTOCOL.json"), "source_manifest_sha256": own_seal,
              "parent_source_manifest_sha256": parent_seal, "ancestor": imported,
              "original_151_manifest_sha256": protocol["original_151_manifest_sha256"],
              "kernel_qualification_sha256": sha(out/"KERNEL_V5_QUALIFICATION.json"),
              "kernel_profile": protocol["kernel_profile"], "core_profile": protocol["core_profile"],
              "environment": {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
                              "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()},
              "model_sha256": before, "parameter_order": [n for n,_ in named]})
        operations = OperationLog(out)
        summaries = []
        for mask in protocol["masks"]:
            destination = out/f"mask-{mask:02d}"
            destination.mkdir()
            arrays, provenance = table.public(mask, seed(protocol["schema"], mask, "input"))
            write(destination/"INPUT.json", provenance)
            np.savez_compressed(destination/"PUBLIC.npz", **arrays)
            public = {n: torch.from_numpy(v.copy()).unsqueeze(0) for n,v in arrays.items()}
            moments = PairedMoments([n for n,_ in named])
            for rep in range(protocol["replicates_per_fixed_input"]):
                current = {"stage": "actual_paths", "mask": mask, "replicate": rep}
                run = destination/f"rep-{rep:02d}"
                run.mkdir()
                observations, factors, means, latents, receipts = [], [], [], [], []
                case = {"mask": mask, "replicate": rep, "public_sha256": array_sha(arrays), "particles": []}
                for i in range(4):
                    particle = {"index": i, "core_seeds": [seed(protocol["schema"], mask, rep, "core", i, t) for t in range(3)],
                                "emission_seed": seed(protocol["schema"], mask, rep, "emission", i, 0)}
                    case["particles"].append(particle)
                    path = run/f"particle-{i:02d}"
                    observed, factor, receipt, live_means, raw = complete_path_with_cv_factors(
                        model, public, particle, path, operations, mask)
                    decoder = torch.load(path/"RAW_DECODER.pt", map_location="cpu", weights_only=True)["decoder_raw"]
                    raw_packet = torch.load(path/"RAW_EMISSION.pt", map_location="cpu", weights_only=True)["raw_latents"]
                    require(set(live_means) == set(MEDIA) and all(torch.equal(live_means[n].detach(), decoder[n]) for n in MEDIA)
                            and tensor_digest(raw) == tensor_digest(raw_packet),
                            "Returned raw means/latents differ from the original retained packet")
                    if rep == 0 and i == 0:
                        reference_path = destination/"original-parity-path"
                        ref_observed, ref_factor, ref_receipt = complete_path_with_factors(
                            model, public, particle, reference_path, operations, mask)
                        for field in ("kernel_score_hex", "emission_score_hex", "observation_sha256", "stop_receipt",
                                      "service_account", "media_sha256"):
                            require(receipt[field] == ref_receipt[field], "Original/fork primal differs: " + field)
                        for field in ("initial_state", "stopped_state", "decoder", "emission"):
                            require(receipt[field]["tensor_tree_sha256"] == ref_receipt[field]["tensor_tree_sha256"],
                                    "Original/fork full tensor packet differs: " + field)
                        for own, ref in zip(receipt["core_transitions"], ref_receipt["core_transitions"], strict=True):
                            require(own["raw"]["tensor_tree_sha256"] == ref["raw"]["tensor_tree_sha256"]
                                    and own["score_hex"] == ref["score_hex"], "Original/fork core trace differs")
                        write(reference_path/"PARITY.json", {"same_seed_raw_tensor_and_media_identity": True,
                              "candidate_path": str(path.relative_to(out)), "reference_path": str(reference_path.relative_to(out)),
                              "extra_physical_paths": 1, "extra_core_transitions": 3, "extra_media_files": 4})
                        del ref_observed, ref_factor, ref_receipt
                    observations.append(observed)
                    factors.append(factor)
                    means.append(live_means)
                    latents.append(raw)
                    receipts.append({"particle": i, "status": receipt["status"], "path_sha256": sha(path/"PATH.json"),
                                     "observation_sha256": receipt["observation_sha256"]})
                write(run/"CASE.json", case)
                current["stage"] = "targets_and_original_objective"
                targets, weights, sampled, target_receipt = table.full_targets(
                    arrays, mask, [seed(protocol["schema"], mask, rep, "target", j, 0) for j in range(2)], receipts)
                write(run/"TARGETS.json", target_receipt)
                forms, loss_receipt = build_forms(observations, factors, targets, weights, sampled)
                form = forms["joint", "target_text_rb"]
                write(run/"ORIGINAL_LOSS.json", loss_receipt)
                cv, cv_receipt = build(form, factors, means, latents, targets, weights)
                current["stage"] = "paired_gradients"
                heads = tuple(head for row in factors for head in row["head_logits"])
                parameters = tuple(p for _,p in named)
                raw_values = torch.autograd.grad(form.objective, (*parameters, *heads), allow_unused=True, retain_graph=True)
                cv_values = torch.autograd.grad(cv, (*parameters, *heads), allow_unused=True)
                raw_gradient = dict(zip((n for n,_ in named), raw_values[:len(named)], strict=True))
                cv_gradient = dict(zip((n for n,_ in named), cv_values[:len(named)], strict=True))
                head_check = _logit_check(raw_values[len(named):], form.logit_reference)
                # The media correction has no direct terminal-text contribution;
                # both proxy forms have exactly the same live categorical heads.
                head_error = max(float((a-b).abs().max()) for a,b in zip(raw_values[len(named):], cv_values[len(named):], strict=True))
                require(head_error < 2e-9, "Media CV changed the direct terminal-text gradient")
                statistics, vectors = moments.add(raw_gradient, cv_gradient)
                if rep == 0:
                    with (destination/"FIRST_COMPLETE_GRADIENTS.npz").open("xb") as handle:
                        np.savez_compressed(handle, **{f"{label}_{j:02d}": v[n] for label,v in zip(("raw","cv"),vectors,strict=True)
                                                       for j,(n,_) in enumerate(named)})
                write(run/"GRADIENTS.json", {"statistics": statistics, "cv": cv_receipt,
                      "parent_head_check": head_check, "raw_cv_direct_head_max_difference": head_error})
                require(tensor_digest(model.state_dict()) == before and validate_model(model) == before_execution
                        and all(p.grad is None for p in model.parameters()),
                        "A paired diagnostic mutated parameters, buffers or .grad")
                completed.append({"mask": mask, "replicate": rep, "risk": form.risk,
                                  "gradient_statistics_sha256": sha(run/"GRADIENTS.json")})
                write(run/"COMPLETE.json", completed[-1])
                del forms, factors, means, latents, raw_values, cv_values, raw_gradient, cv_gradient, vectors, cv
            summary = moments.save(destination/"FULL_PARAMETER_MOMENTS.npz")
            summary["mask"] = mask
            write(destination/"SUMMARY.json", summary)
            summaries.append(summary)
        require(global_random_identity() == before_rng and tensor_digest(model.state_dict()) == before,
                "Original global RNG or model identity changed")
        require(len(completed) == 48, "Incomplete predeclared population")
        verify_seal(source, manifest.name)
        verify_seal(root, "SOURCE_MANIFEST.json")
        write(out/"RESULTS.json", {"status": "complete_fixed_parameter_qualification", "summaries": summaries,
              "completed": completed, "complete_student_paths": 195, "primary_paired_paths": 192,
              "additional_original_path_parity_paths": 3, "core_transitions": 585, "media_files": 780,
              "gradient_vectors": 96, "optimizer_updates": 0, "clipping_calls": 0, "model_unchanged_sha256": before,
              "kernel_profile": protocol["kernel_profile"], "core_profile": protocol["core_profile"],
              "kernel_unit_qualification_sha256": sha(out/"KERNEL_V5_QUALIFICATION.json"),
              "separate_unit_kernel_api_attempts": 4, "separate_unit_kernel_autograd_calls": 6,
              "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu,
              "actual_original_operations": dict(operations.counts), "new_neural_quality_improvement_claimed": False})
    except Exception as error:
        write(out/"FAILED.json", {"stage": current, "completed_prefix": completed, "exception": type(error).__name__,
              "message": str(error), "traceback": traceback.format_exc(), "automatic_retry": False,
              "wall_seconds": time.perf_counter()-started})
        raise


if __name__ == "__main__":
    main()
