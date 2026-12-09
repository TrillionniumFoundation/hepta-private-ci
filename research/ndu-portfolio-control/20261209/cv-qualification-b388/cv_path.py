"""Explicit paired fork: unchanged path operations plus live terminal score factors."""

import math
from pathlib import Path
import time

import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import (
    ServiceBudget,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import (
    registered_emission_particle,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import (
    tensor_digest,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import (
    write_observation,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import (
    save_tensors,
)
from proper_joint_data_v1.contract import array_key, array_sha

from proper_joint_rb_v1.plan import INITIAL_CREDITS, SCHEMA, require


def write_json(path, value):
    import json

    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def complete_path_with_cv_factors(model, public, particle, directory, operations, mask):
    root = Path(directory)
    root.mkdir(exist_ok=False)
    address = (mask, particle["index"])
    started, cpu = time.perf_counter(), time.process_time()
    budget = ServiceBudget(INITIAL_CREDITS)
    public_before = tensor_digest(public)
    events = []

    def measured(name, function, step=-1):
        nonlocal budget
        before = budget.receipt()
        if name in ("encode", "shared", "stop", "delivery"):
            budget = budget.charge(name)
        begin, begin_cpu = time.perf_counter(), time.process_time()
        operations.record(name, "attempt", (*address, step))
        result = function()
        operations.record(name, "returned", (*address, step))
        events.append(
            {
                "operation": name,
                "step": step,
                "service_before": before,
                "service_after": budget.receipt(),
                "wall_seconds": time.perf_counter() - begin,
                "cpu_seconds": time.process_time() - begin_cpu,
            }
        )
        write_json(root / f"EVENT-{len(events) - 1:02d}.json", events[-1])
        return result

    state = measured("encode", lambda: model.encode(public))
    initial = save_tensors(root / "INITIAL_STATE.pt", state.tensors())
    require(
        len(state.shared) == 1
        and state.steps == 0
        and state.core_transition_count == 0,
        "The path must start at the original encoded public input",
    )
    scores, transitions = [], []
    for index, seed in enumerate(particle["core_seeds"]):
        generator = torch.Generator(device="cpu").manual_seed(seed)
        rng_before = generator.get_state().clone()
        prior = state
        prior_sha = tensor_digest(prior.tensors())
        state, auxiliary = measured(
            "shared",
            lambda: model.advance(prior, "shared", public, core_generator=generator),
            index,
        )
        packet = save_tensors(
            root / f"CORE-{index:02d}.pt",
            {
                "before_state": prior.tensors(),
                "after_state": state.tensors(),
                "auxiliary": auxiliary,
                "rng_before": rng_before,
                "rng_after": generator.get_state(),
            },
        )
        require(
            auxiliary["sampled_receipt"]["sampled_core_executed"]
            and len(auxiliary["trace"]) == model.config["depth"]
            and state.core_transition_count == index + 1,
            "A complete sampled transition is missing",
        )
        require(
            tensor_digest(prior.tensors()) == prior_sha,
            "A transition mutated its previous state",
        )
        score = auxiliary["kernel_log_mass"].sum()
        require(
            score.ndim == 0 and bool(torch.isfinite(score)),
            "Nonfinite complete core score",
        )
        scores.append(score)
        row = {
            "index": index,
            "seed": seed,
            "raw": packet,
            "before_state_sha256": prior_sha,
            "after_state_sha256": tensor_digest(state.tensors()),
            "transition": auxiliary["sampled_receipt"],
            "score_hex": float(score.detach()).hex(),
        }
        write_json(root / f"CORE-{index:02d}.json", row)
        transitions.append(row)
    require(len(transitions) == 3, "The fixed three-transition schedule changed")
    prior = state
    state, stop = measured("stop", lambda: model.advance(prior, "stop", public))
    stopped = save_tensors(
        root / "STOPPED_STATE.pt", {"state": state.tensors(), "auxiliary": stop}
    )
    require(
        state.stopped
        and not stop["trace"]
        and not stop["sampled_receipt"]["sampled_core_executed"]
        and state.core_transition_count == 3,
        "STOP changed the core path",
    )
    generator = torch.Generator(device="cpu").manual_seed(particle["emission_seed"])
    emission_rng_before = generator.get_state().clone()

    raw = measured("decoder", lambda: model.outputs(state))
    decoder_packet = save_tensors(
        root / "RAW_DECODER.pt",
        {
            "decoder_raw": raw,
            "emission_rng_before": emission_rng_before,
            "emission_seed": particle["emission_seed"],
        },
    )
    emitted = measured("emission", lambda: registered_emission_particle(raw, generator))
    packet = save_tensors(
        root / "RAW_EMISSION.pt",
        {
            "raw_latents": emitted["raw_latents"],
            "sampled_pre_codec_values": emitted["sampled"],
            "full_raw_log_probability": emitted["full_raw_log_probability"],
            "media_gaussian_log_probability": emitted["media_gaussian_log_probability"],
            "text_probabilities": emitted["text_probabilities"],
            "rng_before": emission_rng_before,
            "rng_after": generator.get_state(),
        },
    )
    emission_score = emitted["full_raw_log_probability"]
    require(
        emission_score.ndim == 0 and bool(torch.isfinite(emission_score)),
        "Nonfinite complete emission score",
    )
    recovered, media = measured(
        "delivery", lambda: write_observation(emitted["observation"], root / "media")
    )
    require(
        array_key(recovered) == array_key(emitted["observation"]),
        "Actual codec changed the complete observation",
    )
    require(
        budget.phase == "delivered" and budget.spent == 185 and budget.remaining == 5,
        "The complete service account is inconsistent",
    )
    require(
        tensor_digest(public) == public_before,
        "Public input changed during the complete path",
    )
    kernel_score = torch.stack(scores).sum()
    require(bool(torch.isfinite(kernel_score)), "Accumulated path score is nonfinite")
    receipt = {
        "schema": SCHEMA + ".complete-path",
        "status": "delivered",
        "particle": particle,
        "initial_state": initial,
        "core_transitions": transitions,
        "stopped_state": stopped,
        "stop_receipt": stop["sampled_receipt"],
        "decoder": decoder_packet,
        "emission": packet,
        "kernel_score_hex": float(kernel_score.detach()).hex(),
        "emission_score_hex": float(emission_score.detach()).hex(),
        "observation_sha256": array_sha(recovered),
        "media_sha256": media,
        "service_account": budget.receipt(),
        "events": events,
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - cpu,
        "logical_budget_is_not_a_physical_deadline": True,
    }
    require(
        all(
            math.isfinite(receipt[key]) and receipt[key] >= 0
            for key in ("wall_seconds", "cpu_seconds")
        ),
        "Invalid path accounting",
    )
    write_json(root / "PATH.json", receipt)
    factors = {
        "kernel_score": kernel_score,
        "media_score": emitted["media_gaussian_log_probability"],
        "full_emission_score": emission_score,
        "head_probabilities": emitted["text_probabilities"],
        "head_logits": tuple(raw["text"]),
        "sampled_text": tuple(int(value) for value in recovered["text"]),
    }
    return recovered, factors, receipt, {name: raw[name] for name in ("image", "audio", "video")}, emitted["raw_latents"]
