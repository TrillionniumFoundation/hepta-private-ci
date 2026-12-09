"""Retained original four-path cases and explicit raw/CV training objectives."""

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for data in iter(lambda: handle.read(1024*1024), b""):
            state.update(data)
    return state.hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def read(path):
    return json.loads(Path(path).read_bytes())


def verify_source(root, name, expected=None):
    actual = sha(root/name)
    require(expected is None or actual == expected, "Wrong source manifest")
    declared = read(root/name)["files"]
    physical = set()
    for path in root.rglob("*"):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "Aliased source object")
        if path.is_file():
            physical.add(path.relative_to(root).as_posix())
    require(physical == set(declared)|{name}, "Missing or additional source member")
    for path, digest in declared.items():
        require(sha(root/path) == digest, "Source member changed: " + path)
    return actual


def qualification_admission(directory, protocol):
    result, admission, components = (read(directory/name) for name in ("RESULTS.json", "ADMISSION.json", "COMPONENTS.json"))
    kernel = read(directory/"KERNEL_V5_QUALIFICATION.json")
    require(result["status"] == "complete_fixed_parameter_qualification" and result["complete_student_paths"] == 195
            and result["core_transitions"] == 585 and result["media_files"] == 780 and result["gradient_vectors"] == 96
            and result["optimizer_updates"] == 0 and result["clipping_calls"] == 0,
            "The entire numerical-v5 CV path qualification is required")
    require(admission["source_manifest_sha256"] == protocol["cv_source_manifest_sha256"]
            and admission["parent_source_manifest_sha256"] == protocol["parent_source_manifest_sha256"]
            and components["status"] == "passed" and len(result["completed"]) == 48,
            "Qualification belongs to a different source or incomplete population")
    require(result["model_unchanged_sha256"] == admission["model_sha256"]
            and result["primary_paired_paths"] == 192 and result["additional_original_path_parity_paths"] == 3,
            "Qualification did not retain the unchanged ancestor and original-path parity")
    require([s["mask"] for s in result["summaries"]] == [1,8,15]
            and all(s["independent_replicates"] == 16 and len(s["blocks"]) == 55 for s in result["summaries"]),
            "Qualification covariance population is incomplete")
    require(result["kernel_profile"] == admission["kernel_profile"] == kernel["kernel_profile"] == protocol["kernel_profile"]
            and result["core_profile"] == admission["core_profile"] == protocol["core_profile"]
            and admission["original_151_manifest_sha256"] == protocol["original_151_manifest_sha256"]
            and result["kernel_unit_qualification_sha256"] == admission["kernel_qualification_sha256"]
            == sha(directory/"KERNEL_V5_QUALIFICATION.json"), "Qualification numerical profile or evidence binding differs")
    require(kernel["status"] == "passed" and kernel["preserved_coordinates"] == 31
            and kernel["preserved_forward_scalar_bits"] == 434 and kernel["preserved_gradient_scalar_bits"] == 372
            and kernel["kernel_api_attempts"] == 4 and kernel["autograd_calls"] == 6
            and kernel["neural_model_instantiations"] == kernel["random_draws"] == kernel["optimizer_updates"] == 0
            and kernel["new_region_uniform_floating_error_certificate_claimed"] is False,
            "The fixed numerical-v5 extension gate is incomplete")
    return {name: sha(directory/name) for name in ("RESULTS.json", "ADMISSION.json", "COMPONENTS.json", "KERNEL_V5_QUALIFICATION.json")}


class Experiment:
    def __init__(self, source, cv_source, ancestors, data, protocol):
        sys.path.insert(0, str(cv_source))
        sys.path.insert(0, str(source))
        from cv import build
        from cv_path import complete_path_with_cv_factors
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure, validate_model
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import OperationLog, global_random_identity
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
        from proper_joint_learning_v1.data import LearningTargetTable
        from proper_joint_rb_v1.gradients import _logit_check
        from proper_joint_rb_v1.loss import build_forms
        self.build_cv, self.path, self.digest = build, complete_path_with_cv_factors, tensor_digest
        self.configure, self.validate = configure, validate_model
        self.log_class, self.random_identity = OperationLog, global_random_identity
        self.load_ancestor, self.head_check, self.forms = load_sampled_ancestor, _logit_check, build_forms
        self.ancestors, self.protocol = ancestors, protocol
        self.table = LearningTargetTable(data)
        self.entry = next(r for r in read(ancestors/"CHECKPOINTS.json")["checkpoints"] if r["label"] == protocol["ancestor"])
        require(self.entry["file_sha256"] == protocol["ancestor_file_sha256"], "Training ancestor changed")

    def fresh(self):
        model, receipt = self.load_ancestor(self.ancestors, self.entry)
        self.configure(model)
        require(model.config["core_profile"] == self.protocol["core_profile"], "Actual model numerical profile differs")
        return model, receipt

    def parameters(self, model):
        named = [(n,p) for n,p in model.named_parameters() if p.requires_grad]
        require(len(named) == 55 and sum(p.numel() for _,p in named) == 589968, "Generator population differs")
        require(all(p.dtype == torch.float64 and p.device.type == "cpu" for _,p in named), "Wrong original CPU binary64 profile")
        return named

    def frozen_identity(self, model):
        return self.digest({"parameters": {n:p for n,p in model.named_parameters() if not p.requires_grad},
                            "buffers": dict(model.named_buffers())})

    def optimizer(self, model, rate):
        require(rate in self.protocol["learning_rates"], "Unregistered learning rate")
        return torch.optim.Adam([p for _,p in self.parameters(model)], lr=rate,
                                betas=(0.9,0.999), eps=1e-8, weight_decay=0.0)

    def validate_optimizer(self, model, optimizer, rate):
        require(type(optimizer) is torch.optim.Adam and len(optimizer.param_groups) == 1, "Wrong optimizer class or group count")
        group = optimizer.param_groups[0]
        expected = [p for _,p in self.parameters(model)]
        require(len(group["params"]) == len(expected) and all(a is b for a,b in zip(group["params"], expected, strict=True)),
                "Optimizer membership or registration order changed")
        require(group["lr"] == rate and tuple(group["betas"]) == (0.9,0.999) and group["eps"] == 1e-8
                and group["weight_decay"] == 0.0 and group.get("foreach") is None and group.get("fused") is None
                and all(group.get(k, False) is False for k in
                        ("amsgrad","maximize","capturable","differentiable","decoupled_weight_decay")),
                "Adam differs from the predeclared rate and original execution rule")
        for state in optimizer.state.values():
            require(all(not torch.is_tensor(value) or bool(torch.isfinite(value).all()) for value in state.values()),
                    "Nonfinite actual Adam state")
        self.optimizer_step_counts(model, optimizer)

    def optimizer_step_counts(self, model, optimizer):
        named = self.parameters(model)
        require(set(optimizer.state) <= {p for _,p in named}, "Adam has state for an unregistered parameter")
        counts = {}
        for name, parameter in named:
            state = optimizer.state.get(parameter)
            if not state:
                counts[name] = 0
                continue
            require(set(state) == {"step", "exp_avg", "exp_avg_sq"}, "Original Adam state fields differ")
            step = state["step"]
            require(torch.is_tensor(step) and step.numel() == 1 and bool(torch.isfinite(step).all()), "Invalid Adam step tensor")
            count = float(step)
            require(count.is_integer() and count > 0, "Adam step counter is not a positive integer")
            for key in ("exp_avg", "exp_avg_sq"):
                value = state[key]
                require(value.shape == parameter.shape and value.dtype == parameter.dtype and value.device == parameter.device
                        and bool(torch.isfinite(value).all()), "Original Adam moment layout or value differs")
            counts[name] = int(count)
        return counts

    def checkpoint(self, path, model, optimizer, run, completed, cases, source_pins):
        require(all(p.grad is None for p in model.parameters()), "Checkpoint boundaries require cleared gradients")
        self.validate_optimizer(model, optimizer, run["learning_rate"])
        payload = {"schema": self.protocol["schema"]+".checkpoint", "run": run,
                   "completed_updates": completed, "completed_case_ids": list(cases),
                   "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                   "buffers": dict(model.named_buffers()), "execution": self.validate(model),
                   "parameter_order": [n for n,_ in self.parameters(model)], "source_pins": source_pins,
                   "frozen_identity": self.frozen_identity(model),
                   "optimizer_step_counts": self.optimizer_step_counts(model, optimizer)}
        with path.open("xb") as handle:
            torch.save(payload, handle)
        receipt = {"sha256": sha(path), "tensor_tree_sha256": self.digest(payload), "bytes": path.stat().st_size,
                   "completed_updates": completed, "run_id": run["run_id"],
                   "optimizer_step_counts": payload["optimizer_step_counts"]}
        write(path.with_suffix(".json"), receipt)
        return receipt

    def restore(self, path, expected, run, completed, source_pins):
        require(sha(path) == expected, "Complete predecessor checkpoint hash differs")
        payload = torch.load(path, map_location="cpu", weights_only=True)
        require(payload["schema"] == self.protocol["schema"]+".checkpoint" and payload["run"] == run
                and payload["completed_updates"] == completed and len(payload["completed_case_ids"]) == completed
                and payload["source_pins"] == source_pins, "Predecessor identity, source or prefix differs")
        model, _ = self.fresh()
        model.load_state_dict(payload["model"], strict=True)
        buffers = dict(model.named_buffers())
        require(set(buffers) == set(payload["buffers"]), "Full persistent/nonpersistent buffer population differs")
        with torch.no_grad():
            for name, value in payload["buffers"].items():
                require(buffers[name].dtype == value.dtype and buffers[name].shape == value.shape, "Buffer layout differs")
                buffers[name].copy_(value)
        optimizer = self.optimizer(model, run["learning_rate"])
        optimizer.load_state_dict(payload["optimizer"])
        require(payload["parameter_order"] == [n for n,_ in self.parameters(model)]
                and self.digest(model.state_dict()) == self.digest(payload["model"])
                and self.digest(optimizer.state_dict()) == self.digest(payload["optimizer"])
                and self.validate(model) == payload["execution"]
                and self.frozen_identity(model) == payload["frozen_identity"]
                and self.optimizer_step_counts(model, optimizer) == payload["optimizer_step_counts"]
                and all(p.grad is None for p in model.parameters()), "Actual restored model or Adam differs")
        self.validate_optimizer(model, optimizer, run["learning_rate"])
        return model, optimizer, payload["completed_case_ids"]

    def task(self, model, case, estimator, directory, operations, differentiate):
        directory.mkdir()
        before = self.validate(model)
        require(torch.is_grad_enabled() and differentiate == (case["role"] == "TRAIN"),
                "Original score-retaining forward representation and correct scientific role are required")
        require(all(p.grad is None for p in model.parameters()), "Task entry has accumulated gradients")
        started, cpu = time.perf_counter(), time.process_time()
        write(directory/"CASE.json", case)
        arrays, provenance = self.table.public(case["mask"], case["input_seed"])
        write(directory/"INPUT.json", provenance)
        np.savez_compressed(directory/"PUBLIC.npz", **arrays)
        public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name,value in arrays.items()}
        require(set(public) == {"image","image_mask","audio","audio_mask","video","video_mask","tokens"},
                "Only the seven public input fields may enter the generator")
        observations, factors, means, latents, paths = [], [], [], [], []
        for particle in case["particles"]:
            destination = directory/f"particle-{particle['index']:02d}"
            observed, factor, receipt, live, raw = self.path(model, public, particle, destination, operations, case["mask"])
            observations.append(observed)
            factors.append(factor)
            means.append(live)
            latents.append(raw)
            paths.append({"particle": particle["index"], "status": receipt["status"],
                          "path_sha256": sha(destination/"PATH.json"), "observation_sha256": receipt["observation_sha256"]})
        operations.record("target_readback", "attempt", (case["mask"],))
        targets, weights, sampled, target_receipt = self.table.full_targets(arrays, case["mask"], case["target_seeds"], paths)
        operations.record("target_readback", "returned", (case["mask"],))
        write(directory/"TARGETS.json", target_receipt)
        operations.record("kernel_loss", "attempt", (case["mask"],))
        forms, loss_receipt = self.forms(observations, factors, targets, weights, sampled)
        operations.record("kernel_loss", "returned", (case["mask"],))
        with gzip.open(directory/"LOSS.json.gz", "xt") as handle:
            json.dump(loss_receipt, handle, sort_keys=True, allow_nan=False)
        selected = forms["joint", "target_text_rb"]
        objective, cv_receipt = selected.objective, None
        require(estimator in self.protocol["estimators"], "Unknown training estimator")
        if differentiate and estimator == "target_text_rb_media_cv":
            objective, cv_receipt = self.build_cv(selected, factors, means, latents, targets, weights)
        gradients, gradient_receipt = None, None
        if differentiate:
            named = self.parameters(model)
            heads = tuple(head for row in factors for head in row["head_logits"])
            operations.record("autograd", "attempt", (case["mask"],))
            values = torch.autograd.grad(objective, (*[p for _,p in named], *heads), allow_unused=True)
            operations.record("autograd", "returned", (case["mask"],))
            gradients = dict(zip((n for n,_ in named), values[:len(named)], strict=True))
            # Save the actual complete returned derivative before finite checks.
            with (directory/"RAW_GRADIENT.npz").open("xb") as handle:
                np.savez_compressed(handle, **{f"p{i:02d}": g.detach().numpy() for i,g in enumerate(gradients.values()) if g is not None})
            metadata = []
            for (name, parameter), gradient in zip(named, gradients.values(), strict=True):
                require(gradient is None or (gradient.shape == parameter.shape and gradient.dtype == torch.float64
                        and bool(torch.isfinite(gradient).all())), "Nonfinite or misshaped actual gradient")
                metadata.append({"parameter": name, "shape": list(parameter.shape), "unused": gradient is None,
                                 "squared_norm": None if gradient is None else float(gradient.square().sum())})
            gradient_receipt = {"parameter_order": [n for n,_ in named], "blocks": metadata,
                                "tensor_tree_sha256": self.digest(gradients), "raw_file_sha256": sha(directory/"RAW_GRADIENT.npz"),
                                "head_gradient_check": self.head_check(values[len(named):], selected.logit_reference), "cv": cv_receipt}
            write(directory/"GRADIENT.json", gradient_receipt)
        require(self.validate(model) == before and all(p.grad is None for p in model.parameters()),
                "Fixed-parameter case mutated model state or accumulated gradients")
        result = {"case_id": case["case_id"], "index": case["index"], "mask": case["mask"], "role": case["role"],
                  "joint": selected.risk, "marginal": forms["marginal", "target_text_rb"].risk,
                  "differentiate": differentiate, "estimator": estimator, "paths": paths,
                  "gradient_receipt_sha256": sha(directory/"GRADIENT.json") if differentiate else None,
                  "loss_receipt_sha256": sha(directory/"LOSS.json.gz"), "target_receipt_sha256": sha(directory/"TARGETS.json"),
                  "complete_paths": 4, "core_transitions": 12, "media_files": 16,
                  "service_credits_per_path": 185, "actual_autograd_calls": int(differentiate),
                  "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu}
        write(directory/"TASK.json", result)
        return gradients, result

    def step(self, model, optimizer, case, run, destination, operations):
        destination.mkdir()
        self.validate_optimizer(model, optimizer, run["learning_rate"])
        optimizer.zero_grad(set_to_none=True)
        frozen = self.frozen_identity(model)
        gradients, result = self.task(model, case, run["estimator"], destination/"task", operations, True)
        named = self.parameters(model)
        before = {n:p.detach().clone() for n,p in named}
        for name, parameter in named:
            parameter.grad = None if gradients[name] is None else gradients[name].detach().clone()
        require(self.digest({n:p.grad for n,p in named}) == self.digest(gradients), "Assigned gradients changed")
        operations.record("gradient_clip", "attempt", ())
        norm = torch.nn.utils.clip_grad_norm_([p for _,p in named], 5.0, foreach=False, error_if_nonfinite=True)
        operations.record("gradient_clip", "returned", ())
        optimizer_before = self.digest(optimizer.state_dict())
        counts_before = self.optimizer_step_counts(model, optimizer)
        clipped = self.digest({n:p.grad for n,p in named})
        operations.record("optimizer_step", "attempt", ())
        optimizer.step()
        operations.record("optimizer_step", "returned", ())
        actual_after = self.digest(model.state_dict())
        require(all(bool(torch.isfinite(p).all()) for _,p in named), "An Adam step produced a nonfinite parameter")
        require(self.frozen_identity(model) == frozen, "An Adam step changed frozen heads or buffers")
        self.validate_optimizer(model, optimizer, run["learning_rate"])
        counts_after = self.optimizer_step_counts(model, optimizer)
        require(all(counts_after[n] == counts_before[n] + int(gradients[n] is not None) for n,_ in named),
                "Actual Adam counters do not match exactly one update of each used parameter")
        moves = [{"parameter": n, "squared_displacement": float((p.detach()-before[n]).square().sum())} for n,p in named]
        summary = {"case_id": case["case_id"], "index": case["index"], "task": result,
                   "raw_gradient_tensor_tree_sha256": self.digest(gradients), "clipped_gradient_tensor_tree_sha256": clipped,
                   "preclip_norm": float(norm), "clip_limit": 5.0, "clip_scale": min(1.0,5.0/(float(norm)+1e-6)),
                   "optimizer_before_sha256": optimizer_before, "optimizer_after_sha256": self.digest(optimizer.state_dict()),
                   "optimizer_step_counts_before": counts_before, "optimizer_step_counts_after": counts_after,
                   "model_after_sha256": actual_after, "parameter_displacements": moves,
                   "whole_squared_displacement": math.fsum(r["squared_displacement"] for r in moves),
                   "actual_optimizer_updates": 1, "clipping_is_biased_explicitly": True}
        write(destination/"UPDATE.json", summary)
        optimizer.zero_grad(set_to_none=True)
        return summary
