"""Exact raw-emission control variate for a canonical-output kernel score.

The optimized law remains the quantized four-modal law. A smooth pre-codec
proxy changes only the gradient estimator. Both residual and proxy use the
same raw Gaussian augmentation; a raw-dependent proxy is never subtracted from
a quantized-cell likelihood ratio. All baselines exclude the scored particle.
"""

import math

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity
from .contract import digest
from .kernel_score_torch_v4 import text_rb_from_distances, text_rb_terms
from .model import ACTIONS, CLASSES, EMISSION_SIGMA, SHAPES, tensor_digest
from .observable_codec_v3 import quantize_sample, validate_observation
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


PROFILE = "hepta.observable-joint-kernel.raw-emission-control-variate.v4"


def registered_emission_particle(raw, generator):
    """Expose the existing emission's raw augmentation without changing draws.

    This is qualified against JointGenerator.sample, including final RNG state,
    each sampled modality and its original full raw log probability.
    """
    if type(raw) is not dict or set(raw) != {*SHAPES, "text"}:
        raise ValueError("The full registered decoder output is required")
    if not isinstance(generator, torch.Generator) or str(generator.device) != "cpu":
        raise ValueError("An explicitly owned CPU emission generator is required")
    sampled, fixed, linked, latents = {}, {}, {}, {}
    log_probability = None
    for name, shape in SHAPES.items():
        mean = raw[name]
        if (not torch.is_tensor(mean) or mean.dtype != torch.float64 or mean.device.type != "cpu"
                or mean.shape != (1, *shape) or not bool(torch.isfinite(mean).all()) or bool((mean.abs() > 32.).any())):
            raise ValueError("Decoder mean is outside the qualified observable numerical domain")
        if log_probability is None:
            log_probability = mean.new_zeros(1)
        latent = (mean + EMISSION_SIGMA * torch.randn(mean.shape, generator=generator, device=mean.device, dtype=mean.dtype)).detach()
        log_probability = log_probability + (-.5 * ((latent - mean) / EMISSION_SIGMA).square()
            - math.log(EMISSION_SIGMA * math.sqrt(2 * math.pi))).flatten(1).sum(1)
        transport = mean + (latent - mean).detach()
        transform = torch.tanh if name == "audio" else torch.sigmoid
        sampled[name], fixed[name], linked[name] = transform(latent), transform(latent)[0], transform(transport)[0]
        latents[name] = latent
    media_score = log_probability[0]
    if type(raw["text"]) not in (tuple, list) or len(raw["text"]) != 2:
        raise ValueError("Both complete text heads are required")
    tokens, probabilities = [], []
    for logits, count in zip(raw["text"], CLASSES, strict=True):
        if (not torch.is_tensor(logits) or logits.dtype != torch.float64 or logits.device.type != "cpu"
                or logits.shape != (1, count) or not bool(torch.isfinite(logits).all()) or bool((logits.abs() > 1e6).any())):
            raise ValueError("Text logits changed their registered shape or precision")
        law = logits.log_softmax(-1)
        index = torch.multinomial(law.exp(), 1, generator=generator)
        log_probability = log_probability + law.gather(1, index)[:, 0]
        tokens.append(index[:, 0]); probabilities.append(law.exp()[0])
    sampled["text"] = torch.stack(tokens, -1).detach()
    observation = quantize_sample({name: value[0].detach().numpy() for name, value in sampled.items()})
    return {"observation": observation, "sampled": sampled,
            "fixed_continuous_media": fixed, "pathwise_continuous_media": linked,
            "media_gaussian_log_probability": media_score,
            "full_raw_log_probability": log_probability[0], "text_probabilities": tuple(probabilities),
            "raw_latents": latents}


def continuous_proxy_terms(media, text_probabilities, target):
    target = validate_observation(target)
    target_media = {name: torch.from_numpy(target[name].astype(np.float64) / (32767. if name == "audio" else 255.))
                    for name in SHAPES}
    for particle in media:
        if type(particle) is not dict or set(particle) != set(SHAPES):
            raise ValueError("The proxy cannot omit a generated media modality")
        for name, shape in SHAPES.items():
            value = particle[name]
            low = -1. if name == "audio" else 0.
            if (not torch.is_tensor(value) or value.dtype != torch.float64 or value.device.type != "cpu"
                    or value.shape != shape or not bool(torch.isfinite(value).all())
                    or bool(((value < low) | (value > 1.)).any())):
                raise ValueError("The proxy must be the registered bounded media transform")
    distances = torch.stack([sum((value[name] - target_media[name]).square().mean() for name in SHAPES) for value in media])
    pairs = torch.stack([torch.stack([sum((left[name] - right[name]).square().mean() for name in SHAPES)
                                     for right in media]) for left in media])
    return text_rb_from_distances(distances, pairs, text_probabilities, [int(x) for x in target["text"]])


def independent_hit_baselines(terms):
    a, b = terms["target_expectations"], terms["offdiagonal_pair_expectations"]
    count = len(a)
    if count < 3:
        return torch.zeros_like(a)
    baselines = []
    for i in range(count):
        other = [j for j in range(count) if j != i]
        mean_target = a[other].mean()
        pair_mean = torch.stack([b[j, k] for j in other for k in other if j != k]).mean()
        baselines.append((2 / count) * (mean_target - pair_mean))
    return torch.stack(baselines).detach()


def control_variate_surrogate(canonical, proxy_fixed, proxy_pathwise, hit_log_masses, gaussian_log_masses):
    count = len(canonical["target_expectations"])
    for value in (hit_log_masses, gaussian_log_masses):
        if (not torch.is_tensor(value) or value.dtype != torch.float64 or value.device.type != "cpu"
                or value.shape != (count,) or not bool(torch.isfinite(value).all())):
            raise ValueError("Both complete owned per-particle score laws are required")
    if bool((hit_log_masses > 0.).any()):
        raise ValueError("Global-H probabilities cannot have positive log mass")
    baseline = independent_hit_baselines(canonical)
    core_coefficients = canonical["score_coefficients"].detach() - baseline
    residual = (canonical["score_coefficients"] - proxy_fixed["score_coefficients"]).detach()
    surrogate = (canonical["objective"] - proxy_fixed["objective"] + proxy_pathwise["objective"]
                 + (core_coefficients * hit_log_masses).sum() + (residual * gaussian_log_masses).sum())
    return {"surrogate": surrogate, "objective": canonical["objective"],
            "raw_proxy_objective": proxy_fixed["objective"], "independent_hit_baselines": baseline,
            "centered_hit_coefficients": core_coefficients, "media_residual_coefficients": residual}


def fixed_schedule_kernel_control_variate(model, public, target, *, core_seeds, emission_seeds, schedule):
    if type(model) is not SampledJointGeneratorV3 or not torch.is_grad_enabled():
        raise ValueError("Use the exact sampled model with an explicit offline autograd context")
    if (type(core_seeds) not in (tuple, list) or type(emission_seeds) not in (tuple, list)
            or not 2 <= len(core_seeds) <= 8 or len(core_seeds) != len(emission_seeds)):
        raise ValueError("Own a separate core and emission stream for each independent particle")
    seeds = list(core_seeds) + list(emission_seeds)
    if len(set(seeds)) != len(seeds) or any(type(seed) is not int or not 0 <= seed < 2 ** 63 for seed in seeds):
        raise ValueError("All stream identities must be distinct bounded integers")
    if (type(schedule) not in (tuple, list) or not 1 <= len(schedule) <= 8
            or any(a not in ACTIONS[:6] for a in schedule) or not any(a in ACTIONS[:5] for a in schedule)):
        raise ValueError("Only a declared fixed public generation schedule is supported")
    target = validate_observation(target)
    identity = digest(model_execution_snapshot(model))
    particles, hit_masses, receipts = [], [], []
    for core_seed, emission_seed in zip(core_seeds, emission_seeds, strict=True):
        core_rng = torch.Generator(device="cpu").manual_seed(core_seed)
        emission_rng = torch.Generator(device="cpu").manual_seed(emission_seed)
        state, logs, transitions = model.encode(public), [], []
        if len(state.shared) != 1:
            raise ValueError("Each objective conditions on exactly one complete public source")
        for action in schedule:
            state, aux = model.advance(state, action, public, core_generator=core_rng)
            logs.append(aux["kernel_log_mass"].sum()); transitions.append(aux["sampled_receipt"])
        particle = registered_emission_particle(model.outputs(state), emission_rng)
        particles.append(particle); hit_masses.append(torch.stack(logs).sum())
        receipts.append({"core_seed": core_seed, "emission_seed": emission_seed,
            "terminal_state_sha256": tensor_digest(state.tensors()), "transitions": transitions,
            "final_core_rng_sha256": tensor_digest(core_rng.get_state()),
            "final_emission_rng_sha256": tensor_digest(emission_rng.get_state()),
            "observation_sha256": array_identity(particle["observation"]),
            "raw_latents_sha256": tensor_digest(particle["raw_latents"])})
    observations = [p["observation"] for p in particles]
    probabilities = [p["text_probabilities"] for p in particles]
    canonical = text_rb_terms(observations, probabilities, target)
    fixed = continuous_proxy_terms([p["fixed_continuous_media"] for p in particles], probabilities, target)
    pathwise = continuous_proxy_terms([p["pathwise_continuous_media"] for p in particles], probabilities, target)
    result = control_variate_surrogate(canonical, fixed, pathwise, torch.stack(hit_masses),
        torch.stack([p["media_gaussian_log_probability"] for p in particles]))
    if digest(model_execution_snapshot(model)) != identity:
        raise RuntimeError("The full model changed while constructing one control-variate objective")
    result["observations"] = observations
    result["receipt"] = {"profile": PROFILE, "model_execution_sha256": identity,
        "public_sha256": tensor_digest(public), "target_sha256": array_identity(target),
        "particles": receipts, "schedule": list(schedule),
        "same_canonical_joint_kernel_objective": True, "raw_proxy_changes_only_gradient_estimator": True,
        "raw_emission_LR_not_quantized_cell_LR": True, "text_analytically_integrated": True,
        "own_particle_excluded_from_hit_baseline": True, "first_order_only": True,
        "finite_PRNG_independence_certified": False, "physical_cost_gradient_claimed": False}
    return result
