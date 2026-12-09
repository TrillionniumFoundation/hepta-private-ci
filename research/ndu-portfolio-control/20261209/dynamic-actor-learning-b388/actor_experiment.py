"""Actor-only tasks using the unchanged qualified checkpoint/Adam primitives."""

import gzip
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch

from common import module_from, read, require, sha, write


def experiment_class(training_source):
    original = module_from(Path(training_source) / "experiment.py", "sealed_prior_cv_training_experiment")

    class ActorExperiment(original.Experiment):
        def __init__(self, source, cv_source, ancestors, data, protocol, information_profile, fixed_actions=None):
            sys.path.insert(0, str(cv_source))
            sys.path.insert(0, str(source))
            from actor_objective import build, parent_factors
            from policy_path import complete_path
            from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
            from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import (
                OperationLog, configure, global_random_identity, validate_model)
            from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
            from proper_joint_learning_v1.data import LearningTargetTable
            from proper_joint_rb_v1.loss import build_forms
            require(information_profile in ("input_history", "live_state", "fixed_word"), "Unknown information profile")
            require((information_profile == "fixed_word") == (fixed_actions is not None), "Fixed word/profile mismatch")
            self.build_actor, self.project_factors, self.path = build, parent_factors, complete_path
            self.digest, self.configure, self.validate = tensor_digest, configure, validate_model
            self.log_class, self.random_identity = OperationLog, global_random_identity
            self.load_ancestor, self.forms = load_sampled_ancestor, build_forms
            self.ancestors, self.protocol = ancestors, protocol
            self.profile, self.fixed_actions = information_profile, fixed_actions
            self.ancestor_frozen_identity = None
            self.table = LearningTargetTable(data)
            self.entry = next(row for row in read(ancestors / "CHECKPOINTS.json")["checkpoints"]
                              if row["label"] == protocol["ancestor"])
            require(self.entry["file_sha256"] == protocol["ancestor_file_sha256"]
                    and self.entry["model_sha256"] == protocol["ancestor_model_sha256"], "The common ancestor changed")

        def fresh(self):
            model, receipt = self.load_ancestor(self.ancestors, self.entry)
            self.configure(model)
            require(model.config["core_profile"] == self.protocol["core_profile"]
                    and self.digest(model.state_dict()) == self.protocol["ancestor_full_imported_state_sha256"],
                    "The exact common generator and actor initialization changed")
            self.parameters(model)
            frozen = self.frozen_identity(model)
            require(self.ancestor_frozen_identity in (None, frozen), "Fresh common generator values changed")
            self.ancestor_frozen_identity = frozen
            return model, receipt

        def parameters(self, model):
            enabled = [(name, value) for name, value in model.named_parameters() if value.requires_grad]
            require(len(enabled) == 59 and sum(p.numel() for _, p in enabled) == 978071,
                    "The original score-retaining 59-block forward profile changed")
            actor = [(name, value) for name, value in enabled if name.startswith("actor.")]
            require(len(actor) == 4 and sum(p.numel() for _, p in actor) == 388103
                    and all(p.dtype == torch.float64 and p.device.type == "cpu" for _, p in enabled),
                    "Only the same four original CPU binary64 actor blocks may be optimized")
            return actor

        def frozen_identity(self, model):
            return self.digest({"parameters": {n: p for n, p in model.named_parameters() if not n.startswith("actor.")},
                                "buffers": dict(model.named_buffers())})

        def task(self, model, case, estimator, directory, operations, differentiate):
            directory.mkdir()
            require(torch.is_grad_enabled() and differentiate == (case["role"] == "TRAIN")
                    and estimator == "actor_score_leave_other_complete_path", "Wrong original forward role or objective")
            require(all(p.grad is None for p in model.parameters()), "A task entered with accumulated gradients")
            before, frozen = self.validate(model), self.frozen_identity(model)
            require(frozen == self.ancestor_frozen_identity, "The generator or frozen critics differ from the original ancestor")
            started, cpu = time.perf_counter(), time.process_time()
            write(directory / "CASE.json", case)
            arrays, provenance = self.table.public(case["mask"], case["input_seed"])
            write(directory / "INPUT.json", provenance)
            np.savez_compressed(directory / "PUBLIC.npz", **arrays)
            public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
            require(set(public) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                    "Only the seven original visible input fields enter any policy")
            observations, factors, latents, paths = [], [], [], []
            core_count = actor_draws = verifies = 0
            credits = []
            actual_path_cpu, actual_path_wall = [], []
            for particle in case["particles"]:
                folder = directory / f"particle-{particle['index']:02d}"
                observed, factor, receipt, means, raw_latents = self.path(
                    model, public, particle, folder, operations, case["mask"],
                    initial_credits=self.protocol["initial_service_credits"], horizon=self.protocol["horizon"],
                    fixed_actions=self.fixed_actions,
                    information_profile="live_state" if self.profile == "fixed_word" else self.profile)
                observations.append(observed)
                factors.append(factor)
                latents.append(raw_latents)
                paths.append({"particle": particle["index"], "status": receipt["status"],
                              "path_sha256": sha(folder / "PATH.json"), "observation_sha256": receipt["observation_sha256"]})
                core_count += receipt["actual_core_transitions"]
                actor_draws += receipt["actual_actor_draws"]
                verifies += receipt["actual_verification_decoder_calls"]
                credits.append(receipt["service_account"]["spent_service_credits"])
                actual_path_cpu.append(receipt["cpu_seconds"])
                actual_path_wall.append(receipt["wall_seconds"])
            operations.record("target_readback", "attempt", (case["index"],))
            targets, weights, sampled, target_receipt = self.table.full_targets(arrays, case["mask"], case["target_seeds"], paths)
            operations.record("target_readback", "returned", (case["index"],))
            write(directory / "TARGETS.json", target_receipt)
            operations.record("kernel_loss", "attempt", (case["index"],))
            forms, loss = self.forms(observations, self.project_factors(factors), targets, weights, sampled)
            operations.record("kernel_loss", "returned", (case["index"],))
            with gzip.open(directory / "LOSS.json.gz", "xt") as handle:
                json.dump(loss, handle, sort_keys=True, allow_nan=False)
            selected = forms["joint", "target_text_rb"]
            gradients = gradient_receipt = None
            if differentiate:
                objective, objective_receipt = self.build_actor(selected, factors, latents, targets, weights)
                named = self.parameters(model)
                operations.record("autograd", "attempt", (case["index"],))
                values = torch.autograd.grad(objective, [p for _, p in named], allow_unused=True)
                operations.record("autograd", "returned", (case["index"],))
                gradients = dict(zip((n for n, _ in named), values, strict=True))
                with (directory / "RAW_GRADIENT.npz").open("xb") as handle:
                    np.savez_compressed(handle, **{f"p{i:02d}": g.detach().numpy() for i, g in enumerate(values) if g is not None})
                metadata = []
                for (name, parameter), gradient in zip(named, values, strict=True):
                    require(gradient is not None and gradient.shape == parameter.shape and gradient.dtype == torch.float64
                            and bool(torch.isfinite(gradient).all()), "The complete non-forced initial actor lost a gradient block")
                    metadata.append({"parameter": name, "shape": list(parameter.shape), "unused": False,
                                     "squared_norm": float(gradient.square().sum())})
                gradient_receipt = {"parameter_order": [n for n, _ in named], "blocks": metadata,
                                    "tensor_tree_sha256": self.digest(gradients),
                                    "raw_file_sha256": sha(directory / "RAW_GRADIENT.npz"),
                                    "objective": objective_receipt, "only_actor_derivatives_requested": True}
                write(directory / "GRADIENT.json", gradient_receipt)
            require(self.validate(model) == before and self.frozen_identity(model) == frozen
                    and all(p.grad is None for p in model.parameters()), "A fixed case mutated its model or gradients")
            result = {"case_id": case["case_id"], "index": case["index"], "mask": case["mask"], "role": case["role"],
                      "joint": selected.risk, "marginal": forms["marginal", "target_text_rb"].risk,
                      "information_profile": self.profile, "fixed_actions": self.fixed_actions,
                      "differentiate": differentiate, "estimator": estimator, "paths": paths,
                      "gradient_receipt_sha256": None if gradient_receipt is None else sha(directory / "GRADIENT.json"),
                      "loss_receipt_sha256": sha(directory / "LOSS.json.gz"),
                      "target_receipt_sha256": sha(directory / "TARGETS.json"),
                      "complete_paths": 4, "media_files": 16, "core_transitions": core_count,
                      "stochastic_actor_draws": actor_draws, "verification_decoder_calls": verifies,
                      "service_credits_each_path": credits, "mean_service_credits": math.fsum(credits) / 4,
                      "mean_path_cpu_seconds": math.fsum(actual_path_cpu) / 4,
                      "mean_path_wall_seconds": math.fsum(actual_path_wall) / 4,
                      "actual_autograd_calls": int(differentiate),
                      "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu}
            write(directory / "TASK.json", result)
            return gradients, result

    return ActorExperiment
