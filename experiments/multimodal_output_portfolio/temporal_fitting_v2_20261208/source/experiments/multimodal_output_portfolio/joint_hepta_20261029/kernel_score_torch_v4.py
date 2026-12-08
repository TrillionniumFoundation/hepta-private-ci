"""Strict joint kernel score with exact text Rao-Blackwellization.

Media remain fixed canonical integers inside differentiation. Text laws remain
on the graph. Complete global-H and quantized-media scores carry the other
mixed-law derivative. No Gaussian-density score or extra media path derivative
is added. This is a first-order offline data-model objective.
"""

import math

import torch

from .conditional_mechanism_v4 import array_identity
from .contract import digest
from .joint_kernel_v4 import BANDWIDTHS, continuous_squared_distance
from .model import ACTIONS, tensor_digest
from .observable_codec_v3 import quantize_sample, validate_observation
from .observable_likelihood_torch_v3 import observation_log_mass_tensor
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


PROFILE = "hepta.observable-joint-kernel.text-rb-mixed-gradient.v4"


def _probability(value, count):
    if (not torch.is_tensor(value) or value.dtype != torch.float64 or value.device.type != "cpu"
            or value.shape != (count,) or not bool(torch.isfinite(value).all()) or bool((value < 0.).any())
            or not math.isclose(float(value.detach().sum()), 1., rel_tol=0., abs_tol=1e-12)):
        raise ValueError("Use each complete normalized CPU float64 text law, without truncation")
    return value


def text_rb_from_distances(target_distances, pair_distances, text_probabilities, target_text):
    """Internal algebra shared by canonical scores and an explicit raw-media CV.

    Callers construct squared distances with the fixed injective embedding.
    This helper does not turn an arbitrary supplied dissimilarity into a
    characteristic kernel or a valid deployed model.
    """
    if type(text_probabilities) not in (tuple, list) or not 2 <= len(text_probabilities) <= 64:
        raise ValueError("At least two complete independent particle laws are required")
    count = len(text_probabilities)
    if (type(target_text) not in (tuple, list) or len(target_text) != 2
            or any(type(value) is not int or not 0 <= value < classes
                   for value, classes in zip(target_text, (63, 17), strict=True))):
        raise ValueError("The fixed target must contain two valid text labels")
    for values, shape in ((target_distances, (count,)), (pair_distances, (count, count))):
        if (not torch.is_tensor(values) or values.dtype != torch.float64 or values.device.type != "cpu"
                or values.shape != shape or not bool(torch.isfinite(values).all())
                or bool((values < 0.).any()) or bool((values > 6. + 1e-12).any())):
            raise ValueError("Distances must come from the bounded registered media embedding")
    probabilities = []
    for pair in text_probabilities:
        if type(pair) not in (tuple, list) or len(pair) != 2:
            raise ValueError("Both declared text heads are required")
        probabilities.append(tuple(_probability(value, classes) for value, classes in zip(pair, (63, 17), strict=True)))
    targets, pairs = [], []
    for i in range(count):
        terms = []
        for bandwidth in BANDWIDTHS:
            c = math.exp(-1 / (2 * bandwidth ** 2))
            factor = torch.exp(-target_distances[i] / (2 * bandwidth ** 2))
            for head in range(2):
                factor = factor * (c + (1 - c) * probabilities[i][head][target_text[head]])
            terms.append(factor)
        targets.append(torch.stack(terms).mean())
        row = []
        for j in range(count):
            if i == j:
                row.append(probabilities[i][0].new_zeros(()))
                continue
            terms = []
            for bandwidth in BANDWIDTHS:
                c = math.exp(-1 / (2 * bandwidth ** 2))
                factor = torch.exp(-pair_distances[i, j] / (2 * bandwidth ** 2))
                for head in range(2):
                    factor = factor * (c + (1 - c) * torch.dot(probabilities[i][head], probabilities[j][head]))
                terms.append(factor)
            row.append(torch.stack(terms).mean())
        pairs.append(torch.stack(row))
    a, b = torch.stack(targets), torch.stack(pairs)
    objective = 2 * a.mean() - b.sum() / (count * (count - 1))
    coefficients = (2 / count) * (a - b.sum(1) / (count - 1))
    return {"objective": objective, "target_expectations": a,
            "offdiagonal_pair_expectations": b, "score_coefficients": coefficients}


def text_rb_terms(observations, text_probabilities, target):
    if (type(observations) not in (tuple, list) or not 2 <= len(observations) <= 64
            or type(text_probabilities) not in (tuple, list) or len(text_probabilities) != len(observations)):
        raise ValueError("At least two complete independent media/text-law particles are required")
    target = validate_observation(target)
    observations = [validate_observation(value) for value in observations]
    distances = torch.tensor([continuous_squared_distance(value, target) for value in observations], dtype=torch.float64)
    pairs = torch.tensor([[continuous_squared_distance(left, right) for right in observations]
                          for left in observations], dtype=torch.float64)
    return text_rb_from_distances(distances, pairs, text_probabilities, [int(x) for x in target["text"]])


def text_rb_surrogate(observations, text_probabilities, target, complete_partial_log_scores):
    result = text_rb_terms(observations, text_probabilities, target)
    scores = complete_partial_log_scores
    if (not torch.is_tensor(scores) or scores.dtype != torch.float64 or scores.device.type != "cpu"
            or scores.shape != (len(observations),) or not bool(torch.isfinite(scores).all())
            or bool((scores > 0.).any())):
        raise ValueError("One complete global-H plus quantized-media log score is required per particle")
    result["surrogate"] = result["objective"] + (result["score_coefficients"].detach() * scores).sum()
    return result


def fixed_schedule_kernel_score(model, public, target, *, core_seeds, emission_seeds, schedule):
    if type(model) is not SampledJointGeneratorV3 or not torch.is_grad_enabled():
        raise ValueError("Use the exact sampled model in an explicit offline autograd context")
    if (type(core_seeds) not in (tuple, list) or type(emission_seeds) not in (tuple, list)
            or not 2 <= len(core_seeds) <= 8 or len(core_seeds) != len(emission_seeds)):
        raise ValueError("Own one independent core and emission stream per particle")
    seeds = list(core_seeds) + list(emission_seeds)
    if len(set(seeds)) != len(seeds) or any(type(seed) is not int or not 0 <= seed < 2 ** 63 for seed in seeds):
        raise ValueError("All core/emission stream identities must be distinct bounded integers")
    if (type(schedule) not in (tuple, list) or not 1 <= len(schedule) <= 8
            or any(a not in ACTIONS[:6] for a in schedule) or not any(a in ACTIONS[:5] for a in schedule)):
        raise ValueError("Use a fixed public content schedule without hidden STOP choice")
    target = validate_observation(target)
    identity = digest(model_execution_snapshot(model))
    observations, probabilities, scores, receipts = [], [], [], []
    for core_seed, emission_seed in zip(core_seeds, emission_seeds, strict=True):
        core_rng = torch.Generator(device="cpu").manual_seed(core_seed)
        emission_rng = torch.Generator(device="cpu").manual_seed(emission_seed)
        state = model.encode(public)
        if len(state.shared) != 1:
            raise ValueError("All particles condition on exactly one complete public source")
        hit_masses, transitions = [], []
        for action in schedule:
            state, aux = model.advance(state, action, public, core_generator=core_rng)
            hit_masses.append(aux["kernel_log_mass"].sum())
            transitions.append(aux["sampled_receipt"])
        sampled, _, _ = model.sample(state, emission_rng)
        observation = quantize_sample({name: value[0].detach().numpy() for name, value in sampled.items()})
        raw = model.outputs(state)
        _, partitions = observation_log_mass_tensor(raw, observation)
        media_mass = torch.stack([partitions[name] for name in ("image", "audio", "video")]).sum()
        hit_mass = torch.stack(hit_masses).sum()
        observations.append(observation)
        probabilities.append(tuple(logits.softmax(-1)[0] for logits in raw["text"]))
        scores.append(hit_mass + media_mass)
        receipts.append({"core_seed": core_seed, "emission_seed": emission_seed,
            "terminal_state_sha256": tensor_digest(state.tensors()), "transitions": transitions,
            "final_core_rng_sha256": tensor_digest(core_rng.get_state()),
            "final_emission_rng_sha256": tensor_digest(emission_rng.get_state()),
            "observation_sha256": array_identity(observation),
            "global_H_log_mass": float(hit_mass.detach()), "media_log_mass": float(media_mass.detach()),
            "sampled_text_not_used_in_objective_or_score": True})
    result = text_rb_surrogate(observations, probabilities, target, torch.stack(scores))
    if digest(model_execution_snapshot(model)) != identity:
        raise RuntimeError("The full model changed inside one offline kernel objective")
    result["observations"] = observations
    result["receipt"] = {"profile": PROFILE, "model_execution_sha256": identity,
        "public_sha256": tensor_digest(public), "target_sha256": array_identity(target),
        "particles": receipts, "schedule": list(schedule), "bandwidths": list(BANDWIDTHS),
        "embedding": "per-media-normalized-full-coordinates; each-text-onehot-divided-by-sqrt2",
        "all_offdiagonal_particle_indices_retained": True, "sampled_media_fixed_inside_autograd": True,
        "text_analytically_integrated": True, "finite_K_objective_unbiased_for_joint_kernel_score": True,
        "finite_PRNG_independence_certified": False, "physical_cost_gradient_claimed": False,
        "numeric_surrogate_is_not_reported_as_objective": True}
    return result
