"""Four declared, fixed-action qualification trajectories for a new encoder.

The caller supplies already constructed initial states. Paired paths use the
same declared innovations to test interface parity, not independent samples.
This module does not train, choose actions, use targets, or reconstruct paths.
"""

from pathlib import Path

import torch

import paired_global_objective_v1 as q
from ordered_public_initial_v1 import OrderedInitialState


SCHEDULE = ("shared", "image")


def numeric_equal(left, right):
    """Full typed value comparison; signed-zero byte identities remain separate."""
    if torch.is_tensor(left) or torch.is_tensor(right):
        return (torch.is_tensor(left) and torch.is_tensor(right)
                and left.dtype == right.dtype and left.device == right.device
                and left.shape == right.shape and torch.equal(left, right))
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return set(left) == set(right) and all(numeric_equal(left[k], right[k]) for k in left)
    if isinstance(left, (tuple, list)):
        return len(left) == len(right) and all(numeric_equal(a, b) for a, b in zip(left, right, strict=True))
    return left == right


def inner_payload(state):
    return state.base_state.tensors() if type(state) is OrderedInitialState else state.tensors()


def fixed_path(model, initial, public, *, core_seed, emission_seed, output):
    """Execute and retain every original transition and actual codec output."""
    q.require(type(core_seed) is int and type(emission_seed) is int
              and 0 <= core_seed < 2**63 and 0 <= emission_seed < 2**63,
              "Owned, predeclared qualification seeds are required")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    public_before, initial_before = q.tensor_digest(public), q.tensor_digest(initial.tensors())
    core = torch.Generator(device="cpu").manual_seed(core_seed)
    emission = torch.Generator(device="cpu").manual_seed(emission_seed)
    initial_rng = {"core": core.get_state().clone(), "emission": emission.get_state().clone()}
    q.save_packet(root / "INITIAL.pt", {"state": initial.tensors(), "rng": initial_rng})
    states, traces, steps = [inner_payload(initial)], [], []
    state = initial
    with torch.no_grad():
        for index, action in enumerate(SCHEDULE):
            prior = q.save_packet(root / f"STEP-{index:02d}-START.pt",
                {"state": state.tensors(), "core_rng": core.get_state()})
            state, aux = model.advance(state, action, public, core_generator=core)
            q.require(aux["kernel_log_mass"] is None and all(
                row["training_gradient_representation_available"] is False
                and row["observed_global_hit_log_mass"] is None for row in aux["trace"]),
                "This interface qualification must remain forward-only in the core")
            if "ordered_initial_receipt" in aux:
                q.require(aux["ordered_initial_receipt"]["inherited_external_feedback_used"] is False,
                          "No verification or external feedback was declared")
            after = q.save_packet(root / f"STEP-{index:02d}-END.pt",
                {"state": state.tensors(), "core_rng": core.get_state(), "auxiliary": aux})
            states.append(inner_payload(state)); traces.append(aux["trace"])
            steps.append({"index": index, "action": action, "before": prior, "after": after,
                          "sampled_receipt": aux["sampled_receipt"],
                          "ordered_receipt": aux.get("ordered_initial_receipt")})
        particle = q.registered_emission_particle(model.outputs(state), emission)
    actual, media = q.write_observation(particle["observation"], root / "MEDIA")
    q.require(q.array_identity(actual) == q.array_identity(particle["observation"]),
              "Actual canonical media do not equal the emitted observation")
    final_rng = {"core": core.get_state().clone(), "emission": emission.get_state().clone()}
    packet = q.save_packet(root / "GENERATION.pt", {"state": state.tensors(),
        "raw_latents": particle["raw_latents"], "text_probabilities": particle["text_probabilities"],
        "fixed_media": particle["fixed_continuous_media"],
        "pathwise_media": particle["pathwise_continuous_media"],
        "raw_gaussian_log_probability": particle["media_gaussian_log_probability"],
        "whole_H_log_mass": None, "initial_rng": initial_rng, "final_rng": final_rng})
    q.require(q.tensor_digest(public) == public_before and q.tensor_digest(initial.tensors()) == initial_before,
              "A path mutated its original public input or initial state")
    media_index = {p.relative_to(root / "MEDIA").as_posix(): {"bytes": p.stat().st_size, "sha256": q.sha(p)}
                   for p in sorted((root / "MEDIA").rglob("*")) if p.is_file()}
    q.require(len(media_index) == 4, "The complete four actual media files must be present")
    receipt = {"schedule": list(SCHEDULE), "core_seed": core_seed, "emission_seed": emission_seed,
        "initial_state_sha256": initial_before, "public_sha256": public_before,
        "steps": steps, "generation": packet, "media": media, "media_index": media_index,
        "observation_sha256": q.array_identity(actual), "actual_core_transitions": len(steps),
        "actual_generator_output_calls": 1, "actual_emission_particles": 1, "actual_media_files": 4,
        "native_H_score_is_None": True, "actor_forward_calls": 0, "optimizer_updates": 0,
        "private_target_read": False, "external_feedback_read": False}
    q.write_json(root / "PATH.json", receipt)
    return {"receipt": receipt, "inner_states": states, "traces": traces, "particle": particle,
            "initial_rng": initial_rng, "final_rng": final_rng}


def compare_zero_pair(base, wrapped):
    """Compare already executed paths; no replay or additional model call."""
    checks = {
        "all_initial_and_step_inner_values_equal": numeric_equal(base["inner_states"], wrapped["inner_states"]),
        "all_complete_core_trace_values_equal": numeric_equal(base["traces"], wrapped["traces"]),
        "all_raw_latents_equal": numeric_equal(base["particle"]["raw_latents"], wrapped["particle"]["raw_latents"]),
        "complete_text_laws_equal": numeric_equal(base["particle"]["text_probabilities"],
                                                  wrapped["particle"]["text_probabilities"]),
        "initial_rng_equal": numeric_equal(base["initial_rng"], wrapped["initial_rng"]),
        "final_rng_equal": numeric_equal(base["final_rng"], wrapped["final_rng"]),
        "canonical_observation_identity_equal": base["receipt"]["observation_sha256"] == wrapped["receipt"]["observation_sha256"],
        "actual_media_byte_index_equal": base["receipt"]["media_index"] == wrapped["receipt"]["media_index"],
    }
    q.require(all(checks.values()), "The declared zero-adapter actual paired paths differ")
    return {**checks, "inner_state_byte_identities_equal": q.tensor_digest(base["inner_states"])
            == q.tensor_digest(wrapped["inner_states"]), "native_pair_only_not_universal_bit_parity": True,
            "same_innovations_not_independent_observations": True, "new_native_calls_for_comparison": 0}
