"""Full quantized-generator reciprocal-payoff gradient, offline and first order.

For fixed public input/target/schedule and theta, X=1/(1+k(output,target)) and
q=E[X]. This module returns D estimating grad(q), or separately owned X draws.
It does not estimate 1/q**2, optimize parameters, choose actions, or fit a critic.
The target enters only the offline score after generation. All 63*17 text
outcomes are integrated using four exact target-match equivalence classes.
"""

import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_model_v3
from experiments.multimodal_output_portfolio.joint_hepta_20261029.conditional_mechanism_v4 import (
    array_identity, source, tensor_task,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.contract import digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.joint_kernel_v4 import (
    BANDWIDTHS, PROFILE as KERNEL_PROFILE, continuous_squared_distance, kernel,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import (
    registered_emission_particle,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_score_torch_v4 import _probability
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import ACTIONS, CLASSES, SHAPES, tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import (
    PROFILE as CODEC_PROFILE, validate_observation, write_observation,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import sha, validate_model, write_json
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
from experiments.multimodal_output_portfolio.joint_hepta_20261029.temporal_fitting_contract_v1 import runtime_identity


PROFILE = "hepta.harmonic-real-generator.reciprocal-gradient.v1"
GENERATION_STREAM_PROFILE = "hepta.harmonic-real-generator.generation-stream.v1"
BASE_SOURCE_SHA256 = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
QUALIFICATION_NAMESPACE = "hepta-harmonic-generator-gradient-20261208-v1/qualification"
TEXT_GROUPS = ((True, True), (True, False), (False, True), (False, False))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def qualification_case(source_id, subset):
    require(type(source_id) is int and source_id in (0, 1), "Only two declared qualification sources")
    require(type(subset) is int and subset in (1, 9, 15), "Undeclared qualification input mask")
    observation, receipt = source(source_id, QUALIFICATION_NAMESPACE)
    public, _ = tensor_task(observation, subset)
    return public, observation, {"namespace": QUALIFICATION_NAMESPACE,
        "source_id": source_id, "subset": subset, "source_receipt": receipt,
        "formal_TRAIN_or_TEST_data_constructed": False}


def owned_streams(generation_sha256, role, count, draw_id):
    require(role in ("D", "NORMALIZER") and type(count) is int and 1 <= count <= 64,
            "Own a finite declared particle count in one role")
    require(type(generation_sha256) is str and len(generation_sha256) == 64,
            "A target-free generation-stream identity is required")
    require(type(draw_id) is int and 0 <= draw_id < 2 ** 63, "A declared repeat identity is required")
    result = []
    for index in range(count):
        row = {"index": index, "role": role, "draw_id": draw_id}
        for kind in ("core", "emission"):
            raw = digest([GENERATION_STREAM_PROFILE, generation_sha256, role, draw_id, index, kind])
            row[kind + "_seed"] = int(raw[:16], 16) % (2 ** 63)
        result.append(row)
    seeds = [r[k] for r in result for k in ("core_seed", "emission_seed")]
    require(len(set(seeds)) == len(seeds), "Owned stream identity collision")
    return result


def reciprocal_text_rb(distance, probabilities, target_text):
    """E_text[1/(1+k)], with reciprocal applied before expectation.

    Off-target probability is a sum over every other class, never a 16-class
    truncation or the subtraction 1-p that can erase tiny off-target mass.
    """
    require(torch.is_tensor(distance) and distance.dtype == torch.float64
            and distance.device.type == "cpu" and distance.ndim == 0
            and bool(torch.isfinite(distance)) and 0 <= float(distance.detach()) <= 6 + 1e-12,
            "Distance must use all bounded registered media coordinates")
    require(type(probabilities) in (tuple, list) and len(probabilities) == 2
            and type(target_text) in (tuple, list) and len(target_text) == 2,
            "Both complete text laws and both target labels are required")
    masses = []
    for probability, count, target in zip(probabilities, CLASSES, target_text, strict=True):
        require(type(target) is int and 0 <= target < count, "Invalid target text")
        probability = _probability(probability, count)
        other = torch.cat((probability[:target], probability[target + 1:])).sum()
        masses.append({True: probability[target], False: other})
    terms, weights, utilities = [], [], []
    for matches in TEXT_GROUPS:
        mismatches = sum(not match for match in matches)
        k = torch.stack([torch.exp(-(distance + mismatches) / (2 * h * h))
                         for h in BANDWIDTHS]).mean()
        x = (1 + k).reciprocal()
        weight = masses[0][matches[0]] * masses[1][matches[1]]
        terms.append(weight * x); weights.append(weight); utilities.append(x)
    value = torch.stack(terms).sum()
    require(bool(torch.isfinite(value)) and .5 <= float(value.detach()) <= 1.,
            "Reciprocal-payoff bound failed; no clipping or replacement is allowed")
    return value, {"group_weights": torch.stack(weights), "group_reciprocals": torch.stack(utilities)}


def full_text_enumeration_oracle(observation, probabilities, target):
    """Independent canonical-kernel oracle; all 1071 outcomes, for qualification."""
    observation, target = validate_observation(observation), validate_observation(target)
    first, second = (_probability(p, c) for p, c in zip(probabilities, CLASSES, strict=True))
    values = np.empty(CLASSES, dtype=np.float64)
    for i in range(CLASSES[0]):
        for j in range(CLASSES[1]):
            outcome = dict(observation, text=np.array([i, j], dtype=np.int64))
            values[i, j] = 1. / (1. + kernel(outcome, target))
    return (first[:, None] * second[None, :] * torch.from_numpy(values)).sum()


def _proxy_distance(media, target):
    require(type(media) is dict and set(media) == set(SHAPES), "Missing proxy modality")
    total = None
    for name, shape in SHAPES.items():
        value = media[name]
        require(value.shape == shape and value.dtype == torch.float64
                and value.device.type == "cpu" and bool(torch.isfinite(value).all()),
                "Changed raw-media proxy law")
        reference = torch.from_numpy(target[name].astype(np.float64)
                                     / (32767. if name == "audio" else 255.))
        term = (value - reference).square().mean()
        total = term if total is None else total + term
    return total


def _save_packet(path, value):
    with Path(path).open("xb") as stream:
        torch.save(value, stream)
    return {"path": Path(path).name, "file_sha256": sha(path),
            "payload_sha256": tensor_digest(value), "bytes": Path(path).stat().st_size}


def condition_identity(model, public, target, schedule, source_manifest):
    require(type(model) is sampled_model_v3.SampledJointGeneratorV3, "Exact sampled generator required")
    require(type(schedule) in (tuple, list) and 1 <= len(schedule) <= 8
            and all(action in ACTIONS[:5] for action in schedule),
            "Only a fixed content schedule; no policy, verification or target-adaptive choice")
    verify_source(source_manifest, BASE_SOURCE_SHA256)
    require(Path(sampled_model_v3.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent),
            "Imported model is outside the declared immutable base source")
    environment = runtime_identity()
    require(environment["torch_threads"] == environment["torch_interop_threads"] == 1
            and environment["deterministic_algorithms"] is True,
            "Declare a single-thread deterministic diagnostic runtime")
    return {"profile": PROFILE, "base_source_manifest_sha256": BASE_SOURCE_SHA256,
        "module_file_sha256": sha(__file__), "model_execution_sha256": digest(validate_model(model)),
        "public_sha256": tensor_digest(public), "target_sha256": array_identity(target),
        "schedule": list(schedule), "codec_profile": CODEC_PROFILE,
        "external_score_profile": KERNEL_PROFILE, "V_definition": "1+kernel(actual_canonical_output,target)",
        "X_definition": "reciprocal_V_before_full_text_expectation", "X_bounds": [.5, 1.],
        "environment": environment}


def generation_stream_binding(condition):
    """Generation randomness excludes the private target and score-only fields.

    The complete objective identity remains target-bound for D/A admission.
    Holding this binding and role/draw fixed permits an exact target-only
    noninterference check without changing any generated path or raw draw.
    """
    keys = ("base_source_manifest_sha256", "model_execution_sha256", "public_sha256",
            "schedule", "codec_profile", "environment")
    return {"profile": GENERATION_STREAM_PROFILE, **{key: condition[key] for key in keys}}


def reciprocal_surrogate(canonical, proxy_fixed, proxy_pathwise, hit_mass, gaussian_mass):
    """First-order q gradient; all coefficients use the same complete draw."""
    return (canonical - proxy_fixed + proxy_pathwise
            + canonical.detach() * hit_mass
            + (canonical - proxy_fixed).detach() * gaussian_mass)


def _draw(model, public, target, schedule, stream, root, gradient):
    started, cpu = time.perf_counter(), time.process_time()
    core = torch.Generator(device="cpu").manual_seed(stream["core_seed"])
    emission = torch.Generator(device="cpu").manual_seed(stream["emission_seed"])
    initial_rng = {"core": tensor_digest(core.get_state()), "emission": tensor_digest(emission.get_state())}
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "STARTED.json", {"stream": stream, "initial_rng": initial_rng,
               "complete_suffix_restarted_from_same_public_input": True})
    with torch.set_grad_enabled(gradient):
        state, logs, transitions = model.encode(public), [], []
        require(len(state.shared) == 1, "Condition on exactly one public input")
        for step, action in enumerate(schedule):
            _save_packet(root / f"STEP-{step:02d}-START.pt",
                         {"state": state.tensors(), "core_rng": core.get_state()})
            state, aux = model.advance(state, action, public, core_generator=core)
            _save_packet(root / f"STEP-{step:02d}-TRACE.pt", aux["trace"])
            transitions.append(aux["sampled_receipt"])
            if gradient:
                logs.append(aux["kernel_log_mass"].sum())
        particle = registered_emission_particle(model.outputs(state), emission)
        probabilities = particle["text_probabilities"]
        target_text = [int(x) for x in target["text"]]
        distance = torch.tensor(continuous_squared_distance(particle["observation"], target), dtype=torch.float64)
        canonical, groups = reciprocal_text_rb(distance, probabilities, target_text)
        proxy_fixed = proxy_pathwise = hit_mass = gaussian_mass = None
        surrogate = None
        if gradient:
            proxy_fixed, _ = reciprocal_text_rb(
                _proxy_distance(particle["fixed_continuous_media"], target), probabilities, target_text)
            proxy_pathwise, _ = reciprocal_text_rb(
                _proxy_distance(particle["pathwise_continuous_media"], target), probabilities, target_text)
            hit_mass, gaussian_mass = torch.stack(logs).sum(), particle["media_gaussian_log_probability"]
            require(bool(torch.isfinite(hit_mass)) and float(hit_mass.detach()) <= 0
                    and bool(torch.isfinite(gaussian_mass)), "Complete trajectory score is invalid")
            require(torch.allclose(proxy_fixed.detach(), proxy_pathwise.detach(),
                                   atol=16 * torch.finfo(torch.float64).eps, rtol=0),
                    "Shared raw proxy disagrees beyond the declared roundoff tolerance")
            surrogate = reciprocal_surrogate(canonical, proxy_fixed, proxy_pathwise, hit_mass, gaussian_mass)
            require(bool(torch.isfinite(surrogate)), "Nonfinite complete q gradient surrogate")
    recovered, hashes = write_observation(particle["observation"], root / "MEDIA")
    require(array_identity(recovered) == array_identity(particle["observation"]), "Actual media changed")
    packet = _save_packet(root / "PARTICLE.pt", {
        "terminal_state": state.tensors(), "raw_latents": particle["raw_latents"],
        "text_probabilities": probabilities, "text_groups": groups,
        "fixed_continuous_media": particle["fixed_continuous_media"],
        "pathwise_continuous_media": particle["pathwise_continuous_media"],
        "canonical_X": canonical, "proxy_fixed_X": proxy_fixed, "proxy_pathwise_X": proxy_pathwise,
        "global_H_log_mass": hit_mass, "raw_media_gaussian_log_probability": gaussian_mass})
    receipt = {"profile": PROFILE + ".particle", "stream": stream, "initial_rng": initial_rng,
        "final_rng": {"core": tensor_digest(core.get_state()), "emission": tensor_digest(emission.get_state())},
        "X": float(canonical.detach()), "sampled_text_used_in_X_or_score": False,
        "text_outcomes_integrated": 1071, "text_equivalence_groups": 4,
        "target_match_distance": float(distance), "group_weights": groups["group_weights"].detach().tolist(),
        "group_reciprocals": groups["group_reciprocals"].detach().tolist(),
        "actual_media_files": 4, "files": hashes, "observation_sha256": array_identity(recovered),
        "actual_core_transitions": len(schedule), "transitions": transitions,
        "terminal_state_sha256": tensor_digest(state.tensors()), "packet": packet,
        "whole_trajectory_H_coefficient": float(canonical.detach()) if gradient else None,
        "raw_gaussian_CV_coefficient": float((canonical - proxy_fixed).detach()) if gradient else None,
        "proxy_fixed_minus_pathwise_value": float((proxy_fixed - proxy_pathwise).detach()) if gradient else None,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_receipt": time.perf_counter() - started}
    write_json(root / "PARTICLE.json", receipt)
    return canonical, surrogate, receipt


def estimate_q(model, public, target, schedule, *, source_manifest, role, count, draw_id, output):
    """Return a complete independent X population, and D only for role='D'."""
    started, cpu = time.perf_counter(), time.process_time()
    global_rng_before = torch.get_rng_state().clone()
    target = validate_observation(target)
    condition = condition_identity(model, public, target, schedule, source_manifest)
    condition_sha = digest(condition)
    generation_binding = generation_stream_binding(condition)
    generation_sha = digest(generation_binding)
    streams = owned_streams(generation_sha, role, count, draw_id)
    root = Path(output).resolve()
    require(not root.is_relative_to(Path(source_manifest).resolve().parent)
            and not root.is_relative_to(Path(__file__).resolve().parent), "Output cannot modify immutable source")
    require(all(p.grad is None for p in model.parameters()), "No preexisting accumulated gradients")
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {"profile": PROFILE, "condition": condition,
        "condition_sha256": condition_sha, "role": role, "streams": streams,
        "generation_stream_binding": generation_binding, "generation_stream_sha256": generation_sha,
        "global_torch_rng_before_sha256": tensor_digest(global_rng_before),
        "optimizer_updates": 0, "fixed_schedule_only": True, "learned_critic_or_policy_called": False})
    _save_packet(root / "MODEL_BEFORE.pt", {"model": model.state_dict(), "config": model.config})
    _save_packet(root / "PUBLIC.pt", public)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **target)
    particles, values, surrogates, raw = [], [], [], None
    try:
        for stream in streams:
            x, surrogate, receipt = _draw(model, public, target, schedule, stream,
                                          root / f"PARTICLE-{stream['index']:03d}", role == "D")
            particles.append(receipt); values.append(float(x.detach()))
            if role == "D":
                surrogates.append(surrogate)
        gradient_packet = None
        if role == "D":
            named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
            with torch.enable_grad():
                grads = torch.autograd.grad(torch.stack(surrogates).mean(), [p for _, p in named], allow_unused=True)
            raw = {n: None if g is None else g.detach().clone() for (n, _), g in zip(named, grads, strict=True)}
            require(all(g is None or bool(torch.isfinite(g).all()) for g in raw.values()), "Nonfinite D")
            gradient_packet = _save_packet(root / "RAW_D.pt", raw)
        require(all(p.grad is None for p in model.parameters()), "Autograd changed accumulated/None gradients")
        require(condition_identity(model, public, target, schedule, source_manifest) == condition,
                "Model, frozen heads, public input, target, runtime or source changed")
        require(torch.equal(torch.get_rng_state(), global_rng_before), "A draw polluted the global Torch RNG")
        receipt = {"profile": PROFILE, "status": "complete", "condition": condition,
            "condition_sha256": condition_sha, "role": role, "streams": streams,
            "generation_stream_binding": generation_binding, "generation_stream_sha256": generation_sha,
            "global_torch_rng_before_sha256": tensor_digest(global_rng_before),
            "global_torch_rng_after_sha256": tensor_digest(torch.get_rng_state()),
            "global_torch_rng_unchanged_owned_streams_consumed": True,
            "X": values, "sample_q": math.fsum(values) / count, "particles": particles,
            "gradient_packet": gradient_packet, "actual_generator_particles": count,
            "actual_core_transitions": count * len(schedule), "actual_media_files": 4 * count,
            "text_RB_groups_are_not_generation_count": True, "normalizer_computed": False,
            "root_harmonic_gradient_computed": False, "optimizer_updates": 0,
            "actor_and_learned_critics_frozen": True,
            "encoder_core_four_decoders_differentiated": role == "D", "model_unchanged": True,
            "None_preserved_no_zero_fill": True, "first_order_ideal_law_representation": True,
            "binary64_exact_unbiasedness_claimed": False, "finite_PRNG_independence_certified": False,
            "quantized_cell_score_used": False, "same_raw_augmentation_proxy_CV": role == "D",
            "target_used_only_by_offline_score": True, "generation_streams_exclude_target_and_score": True,
            "dynamic_NDU_training_claimed": False,
            "files": {p.relative_to(root).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
                      for p in sorted(root.rglob("*")) if p.is_file()},
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_receipt": time.perf_counter() - started}
        write_json(root / "RESULT.json", receipt)
        return {"X": values, "D": raw, "receipt": receipt,
                "result_path": str(root / "RESULT.json"), "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE, "condition_sha256": condition_sha,
            "generation_stream_sha256": generation_sha,
            "role": role, "planned_streams": streams, "completed_particles": len(particles),
            "exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
            "optimizer_updates": 0, "drop_resample_or_automatic_retry": False,
            "partial_population_admissible": False})
        raise


def check_independent_packets(gradient_result, normalizer_result):
    """Admission for a future registered multiplier; does not certify its formula."""
    for result in (gradient_result, normalizer_result):
        path = Path(result["result_path"])
        require(sha(path) == result["result_sha256"] and json.loads(path.read_bytes()) == result["receipt"],
                "Original complete result receipt changed")
        require(result["X"] == result["receipt"]["X"], "Returned normalizer sample values changed")
        files = result["receipt"]["files"]
        require({p.relative_to(path.parent).as_posix() for p in path.parent.rglob("*") if p.is_file()}
                == set(files) | {"RESULT.json"}, "Incomplete or unsealed scientific tree")
        for name, item in files.items():
            member = path.parent / name
            require(not Path(name).is_absolute() and ".." not in Path(name).parts
                    and not member.is_symlink() and member.resolve().is_relative_to(path.parent.resolve())
                    and member.stat().st_size == item["bytes"] and sha(member) == item["sha256"],
                    "A complete scientific artifact changed")
    d, n = gradient_result["receipt"], normalizer_result["receipt"]
    require(d["status"] == n["status"] == "complete" and d["role"] == "D"
            and n["role"] == "NORMALIZER" and d["condition"] == n["condition"]
            and d["condition_sha256"] == n["condition_sha256"], "Different conditional laws or roles")
    require(d["generation_stream_binding"] == n["generation_stream_binding"]
            == generation_stream_binding(d["condition"])
            and d["generation_stream_sha256"] == n["generation_stream_sha256"]
            == digest(d["generation_stream_binding"]), "Generation-stream binding changed")
    d_seeds = {r[k] for r in d["streams"] for k in ("core_seed", "emission_seed")}
    n_seeds = {r[k] for r in n["streams"] for k in ("core_seed", "emission_seed")}
    require(d_seeds.isdisjoint(n_seeds), "D and normalizer streams overlap")
    require(gradient_result["D"] is not None and normalizer_result["D"] is None,
            "Normalizer must not reuse a scored D graph")
    require(tensor_digest(gradient_result["D"]) == d["gradient_packet"]["payload_sha256"],
            "Returned D differs from its retained complete gradient packet")
    return {"condition_sha256": d["condition_sha256"],
        "generation_stream_sha256": d["generation_stream_sha256"], "distinct_owned_stream_identities": True,
        "all_normalizer_draws_restart_complete_suffix_at_same_theta": True,
        "conditional_iid_is_mathematical_assumption_not_PRNG_certificate": True,
        "multiplier_formula_or_tail_certificate_validated": False,
        "no_action_selection_or_optional_stopping_performed_here": True}
