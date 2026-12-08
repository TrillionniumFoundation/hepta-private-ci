"""Complete temporal proper-score updates with actual unused-gradient semantics.

The inherited numerical objective, architecture and optimizer definition are
used directly. This module owns the new case population and never calls the
old train_update that replaced absent gradients with zero tensors.
"""

import copy
import math
from pathlib import Path
import time

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity, source, tensor_task
from .contract import digest
from .model import tensor_digest
from .proper_fitting_worker_v4 import (
    HEAD_PREFIXES,
    checkpoint,
    completed_history,
    objective,
    restore,
    sha,
    validate_history,
    validate_model,
    validate_optimizer,
    write_json,
)
from .temporal_fitting_plan_v1 import (
    ARM,
    CORE_STEP_DT,
    PARTICLES,
    identity,
    training_cases,
)


SCHEMA = "hepta.temporal-complete-generator-update.log-complement.v2"
TEMPORAL_SUFFIXES = (
    "raw_recovery",
    "raw_regeneration",
    "raw_adaptation",
    "raw_adaptation_decay",
)
POSITIVE_SUFFIXES = (
    *TEMPORAL_SUFFIXES,
    "raw_diffusion",
    "raw_boundary",
    "raw_content_rate",
)


def gradient_statistics(value, elements):
    if value is None:
        return {
            "autograd_status": "unused",
            "elements": elements,
            "finite": True,
            "exact_zero": True,
            "nonzero_elements": 0,
            "l2": 0.0,
            "max_abs": 0.0,
        }
    value = value.detach()
    finite = bool(torch.isfinite(value).all())
    largest = (
        float(value.abs().max())
        if finite and value.numel()
        else 0.0
        if finite
        else None
    )
    norm = (
        0.0
        if largest == 0.0
        else largest * float((value / largest).norm())
        if finite
        else None
    )
    finite = finite and math.isfinite(norm)
    return {
        "autograd_status": "tensor",
        "elements": elements,
        "finite": finite,
        "exact_zero": finite and int(torch.count_nonzero(value)) == 0,
        "nonzero_elements": int(torch.count_nonzero(value)) if finite else None,
        "l2": norm if finite else None,
        "max_abs": largest if finite else None,
    }


def parameter_family(name):
    if not name.startswith("core."):
        return "generator_outside_core"
    suffix = name.rsplit(".", 1)[-1]
    if suffix in POSITIVE_SUFFIXES:
        return suffix.removeprefix("raw_")
    if ".channel_gates." in name:
        return "recovery_regeneration_gates"
    if ".drift_input." in name or suffix == "drift_bias":
        return "drift"
    return "other_core_content"


def gradient_summary(named):
    parameters = {
        name: {
            "family": parameter_family(name),
            **gradient_statistics(parameter.grad, parameter.numel()),
        }
        for name, parameter in named
    }
    families = {}
    for row in parameters.values():
        item = families.setdefault(
            row["family"],
            {
                "parameters": 0,
                "scalar_elements": 0,
                "unused_tensors": 0,
                "exact_zero_tensors": 0,
                "nonzero_tensors": 0,
                "finite": True,
                "preclip_l2": 0.0,
            },
        )
        item["parameters"] += 1
        item["scalar_elements"] += row["elements"]
        item["unused_tensors"] += int(row["autograd_status"] == "unused")
        item["exact_zero_tensors"] += int(
            row["autograd_status"] == "tensor" and row["exact_zero"]
        )
        item["nonzero_tensors"] += int(row["finite"] and not row["exact_zero"])
        item["finite"] = item["finite"] and row["finite"]
        if item["finite"]:
            item["preclip_l2"] = math.hypot(item["preclip_l2"], row["l2"])
        else:
            item["preclip_l2"] = None
    return {
        "parameters": parameters,
        "families": families,
        "unused_names": [
            name
            for name, row in parameters.items()
            if row["autograd_status"] == "unused"
        ],
        "nonfinite_names": [
            name for name, row in parameters.items() if not row["finite"]
        ],
        "scalar_elements": sum(parameter.numel() for _, parameter in named),
    }


def core_parameter_deltas(before, model):
    rows = {}
    for name, parameter in model.named_parameters():
        if name not in before:
            continue
        previous, current = before[name], parameter.detach()
        delta = current - previous
        row = {
            "family": parameter_family(name),
            "before_sha256": tensor_digest(previous),
            "after_sha256": tensor_digest(current),
            "changed": not torch.equal(previous, current),
            "raw_delta": gradient_statistics(delta, delta.numel()),
        }
        if name.rsplit(".", 1)[-1] in POSITIVE_SUFFIXES:
            offset = 1e-4 if name.endswith(("raw_diffusion", "raw_boundary")) else 0.0
            old_positive = torch.nn.functional.softplus(previous) + offset
            new_positive = torch.nn.functional.softplus(current) + offset
            row.update(
                raw_before=previous.tolist(),
                raw_after=current.tolist(),
                positive_before=old_positive.tolist(),
                positive_after=new_positive.tolist(),
                positive_delta=gradient_statistics(
                    new_positive - old_positive, delta.numel()
                ),
                positive_interpretation="ungated_coefficient; diffusion_and_direct_boundary_include_1e-4",
            )
        rows[name] = row
    return rows


def validate_particle_receipt(case, receipt):
    particles = receipt["particles"]
    if receipt["schedule"] != case["schedule"] or len(particles) != PARTICLES:
        raise ValueError("The complete four-particle fixed schedule changed")
    for particle, core_seed, emission_seed in zip(
        particles, case["seeds"], case["emission_seeds"], strict=True
    ):
        steps = particle["transitions"]
        if (
            particle["core_seed"] != core_seed
            or particle["emission_seed"] != emission_seed
            or len(steps) != len(case["schedule"])
        ):
            raise ValueError("A declared latent path or owned stream changed")
        for step, transition in enumerate(steps, 1):
            if (
                transition["action"] != "shared"
                or transition["sampled_core_executed"] is not True
                or transition["core_transition_count"] != step
                or transition["content_revision"] != step
            ):
                raise ValueError(
                    "Actual core-transition receipts differ from the registered H1/H3 schedule"
                )
    return sum(len(particle["transitions"]) for particle in particles)


def train_update(
    model,
    optimizer,
    history,
    condition,
    replicate,
    update,
    directory,
    *,
    bindings,
    qualification=False,
):
    started, cpu = time.perf_counter(), time.process_time()
    cases = training_cases(update, condition, replicate, qualification=qualification)
    means = validate_history(history, update)
    before = validate_model(model)
    validate_optimizer(model, optimizer)
    if type(bindings) is not dict or not bindings:
        raise ValueError("A source/runtime/run binding is required")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    write_json(
        root / "PLAN.json",
        {
            "schema": SCHEMA + ".plan",
            "bindings": bindings,
            "condition": condition,
            "replicate": replicate,
            "update": update,
            "qualification": qualification,
            "cases": list(cases),
            "history_before": history,
            "model_before": before,
            "optimizer_before_sha256": tensor_digest(optimizer.state_dict()),
            "core_step_dt": CORE_STEP_DT,
        },
    )
    observation, source_receipt = source(cases[0]["source_id"], cases[0]["namespace"])
    write_json(root / "SOURCE.json", source_receipt)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **observation)
    frozen_heads = tensor_digest(
        {
            name: parameter
            for name, parameter in model.named_parameters()
            if name.startswith(HEAD_PREFIXES)
        }
    )
    core_before = {
        name: parameter.detach().clone()
        for name, parameter in model.named_parameters()
        if name.startswith("core.")
    }
    optimizer.zero_grad(set_to_none=True)
    rows = []
    for position, case in enumerate(cases):
        write_json(
            root / f"STARTED-{position:02d}.json",
            {
                "case": case,
                "case_id": identity(case),
                "position": position,
                "model_before_sha256": digest(before),
            },
        )
        public, target = tensor_task(observation, case["subset"])
        estimate = objective(
            model, public, observation, target, case, means[case["subset"]]
        )
        score, surrogate = estimate["objective"], estimate["surrogate"]
        if any(
            value.ndim or not bool(torch.isfinite(value))
            for value in (score, surrogate)
        ):
            raise ArithmeticError(
                "Nonfinite canonical objective or full derivative surrogate"
            )
        core_steps = validate_particle_receipt(case, estimate["receipt"])
        if len(estimate["observations"]) != PARTICLES:
            raise ValueError(
                "Every proper-kernel particle must retain its canonical observation"
            )
        arrays = {
            f"p{i}_{name}": value
            for i, obs in enumerate(estimate["observations"])
            for name, value in obs.items()
        }
        path = root / f"PARTICLES-{position:02d}.npz"
        with path.open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        row = {
            "case": case,
            "case_id": identity(case),
            "objective": float(score.detach()),
            "baseline_history_mean": means[case["subset"]],
            "kernel_baseline_is_own_particle_excluded_not_history_mean": True,
            "public_sha256": tensor_digest(public),
            "target_sha256": array_identity(observation),
            "particle_file": {
                "path": path.name,
                "sha256": sha(path),
                "bytes": path.stat().st_size,
                "canonical_bundles": PARTICLES,
            },
            "objective_receipt": estimate["receipt"],
            "actual_latent_particle_paths": PARTICLES,
            "actual_core_transitions": core_steps,
        }
        write_json(root / f"FORWARD-{position:02d}.json", row)
        # Minimize the negative proper score. Every mask uses this same theta.
        (-surrogate / len(cases)).backward()
        write_json(
            root / f"CASE-{position:02d}.json", {**row, "full_backward_completed": True}
        )
        rows.append(row)
    candidate_history = completed_history(history, update, rows)
    if validate_model(model) != before:
        raise ValueError("Parameters or flags changed before the complete batch step")
    named = [
        (name, parameter)
        for name, parameter in model.named_parameters()
        if parameter.requires_grad
    ]
    raw = {
        name: None if parameter.grad is None else parameter.grad.detach().clone()
        for name, parameter in named
        if name.startswith("core.")
    }
    with (root / "RAW_CORE_GRADIENTS.pt").open("xb") as stream:
        torch.save(
            {
                "schema": SCHEMA + ".raw-core-gradients",
                "bindings": bindings,
                "update": update,
                "gradients": raw,
            },
            stream,
        )
    # Save raw core evidence before finite checks. An unusable gradient remains
    # visible in the failed attempt and is never silently converted to zero.
    summary = gradient_summary(named)
    write_json(
        root / "GRADIENTS.json",
        {
            **summary,
            "raw_core_file_sha256": sha(root / "RAW_CORE_GRADIENTS.pt"),
            "raw_core_tensor_sha256": tensor_digest(raw),
            "actual_None_preserved": True,
        },
    )
    if summary["nonfinite_names"]:
        raise ArithmeticError(
            "Nonfinite complete-batch gradient; no clipping or optimizer step"
        )
    if len(cases[0]["schedule"]) == 1:
        violations = [
            name
            for name, row in summary["parameters"].items()
            if name.startswith("core.")
            and (name.endswith(TEMPORAL_SUFFIXES) or ".channel_gates." in name)
            and not row["exact_zero"]
        ]
        if violations:
            raise ArithmeticError(
                "An H1 analytically absent temporal-credit path became nonzero: "
                + repr(violations)
            )
    raw_digest = tensor_digest({name: parameter.grad for name, parameter in named})
    raw_norm = torch.nn.utils.clip_grad_norm_(
        [parameter for _, parameter in named], 5.0, error_if_nonfinite=True
    )
    if not math.isfinite(float(raw_norm)):
        raise ArithmeticError(
            "The numerical clipping norm is outside the qualified finite domain"
        )
    clipped_digest = tensor_digest({name: parameter.grad for name, parameter in named})
    if [name for name, parameter in named if parameter.grad is None] != summary[
        "unused_names"
    ]:
        raise AssertionError("Clipping changed actual absent-gradient membership")
    optimizer.step()
    after = validate_model(model)
    if frozen_heads != tensor_digest(
        {
            name: parameter
            for name, parameter in model.named_parameters()
            if name.startswith(HEAD_PREFIXES)
        }
    ):
        raise ArithmeticError("A frozen actor or critic changed")
    for state in optimizer.state.values():
        if any(
            torch.is_tensor(value) and not bool(torch.isfinite(value).all())
            for value in state.values()
        ):
            raise ArithmeticError("Nonfinite Adam state after the attempted step")
    deltas = core_parameter_deltas(core_before, model)
    history.clear()
    history.update(candidate_history)
    result = {
        "schema": SCHEMA,
        "bindings": bindings,
        "condition": condition,
        "replicate": replicate,
        "update": update,
        "completed_masks": len(rows),
        "actual_latent_particle_paths": PARTICLES * len(rows),
        "actual_core_transitions": sum(row["actual_core_transitions"] for row in rows),
        "core_step_dt": CORE_STEP_DT,
        "canonical_particle_bundles_retained": PARTICLES * len(rows),
        "mean_objective": math.fsum(row["objective"] for row in rows) / len(rows),
        "gradient_before_clip_sha256": raw_digest,
        "gradient_after_clip_sha256": clipped_digest,
        "gradient_preclip_l2": float(raw_norm),
        "torch_clip_scale": min(1.0, 5.0 / (float(raw_norm) + 1e-6)),
        "gradient_summary": summary,
        "raw_core_file_sha256": sha(root / "RAW_CORE_GRADIENTS.pt"),
        "core_parameter_deltas": deltas,
        "None_gradients_written_as_zero": False,
        "Adam_skips_actual_unused_parameters": True,
        "zero_tensor_gradient_is_not_None": True,
        "clipping_bias_explicit": True,
        "clip_scale_is_not_Adam_parameter_update_scale": True,
        "model_after_sha256": digest(after),
        "optimizer_after_sha256": tensor_digest(optimizer.state_dict()),
        "history_after": copy.deepcopy(history),
        "history_commit_after_complete_batch_and_step": True,
        "actor_and_critics_unchanged": True,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "deployed_NDU_or_natural_semantics_claimed": False,
    }
    write_json(root / "UPDATE.json", result)
    return result


def save_checkpoint(model, optimizer, history, completed, path, *, bindings):
    return checkpoint(
        model, optimizer, history, ARM, completed, path, bindings=bindings
    )


def restore_checkpoint(path, receipt, *, bindings):
    if receipt.get("arm") != ARM or receipt.get("bindings") != bindings:
        raise ValueError(
            "Wrong objective, temporal condition, runtime or source binding"
        )
    return restore(path, receipt, bindings=bindings)


def roundtrip(model, optimizer, history, path, receipt, *, bindings):
    restored, restored_optimizer, restored_history = restore_checkpoint(
        path, receipt, bindings=bindings
    )
    actual = {
        "model": validate_model(restored) == validate_model(model),
        "optimizer": tensor_digest(restored_optimizer.state_dict())
        == tensor_digest(optimizer.state_dict()),
        "history": restored_history == history,
        "buffers": tensor_digest(dict(restored.named_buffers()))
        == tensor_digest(dict(model.named_buffers())),
    }
    if not all(actual.values()):
        raise ValueError("Full temporal checkpoint failed its strict round trip")
    return (
        restored,
        restored_optimizer,
        restored_history,
        {
            "all_equal": True,
            "comparisons": actual,
            "checkpoint_file_sha256": receipt["file_sha256"],
            "source_runtime_binding": bindings,
            "global_rng_not_part_of_training_state": "all_scientific_streams_owned_by_case; constructor_rng_fork_restored",
        },
    )
