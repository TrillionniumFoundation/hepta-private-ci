"""Differentiable observable masses and complete prior-particle Hepta fitting.

This is a separate data-model objective. It neither replaces an NDU risk loss
nor calls a latent-conditioned emission mass an exact marginal likelihood.
Only fixed public action schedules and ideal registered core noise are used.
"""

import math

import numpy as np
import torch

from .contract import digest
from .model import ACTIONS, EMISSION_SIGMA, tensor_digest
from .observable_codec_v3 import SHAPES, validate_observation
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


PROFILE = "hepta.observable-likelihood.prior-particle-mixed-gradient.v3"


def _tensor(value, name):
    if (not isinstance(value, torch.Tensor) or value.dtype != torch.float64
            or value.device.type != "cpu" or not bool(torch.isfinite(value).all())):
        raise ValueError(name + " must be finite CPU float64")
    return value


def _log_cdf_with_fixed_infinite_edges(value):
    finite = torch.isfinite(value)
    ordinary = torch.special.log_ndtr(torch.where(finite, value, torch.zeros_like(value)))
    return torch.where(value == -torch.inf, torch.full_like(value, -torch.inf),
                       torch.where(value == torch.inf, torch.zeros_like(value), ordinary))


def cell_log_mass_tensor(values, mean, *, kind, sigma=EMISSION_SIGMA):
    mean = _tensor(mean, "Decoder mean")
    values = np.asarray(values)
    if (type(sigma) not in (int, float) or not math.isfinite(sigma) or not .001 <= sigma <= 10.
            or bool((mean.abs() > 32.).any()) or not np.issubdtype(values.dtype, np.integer)
            or tuple(values.shape) != tuple(mean.shape) or kind not in ("visual", "audio")):
        raise ValueError("Invalid quantizer observation, shape or compact numerical domain")
    low, high = (-32767, 32767) if kind == "audio" else (0, 255)
    if np.any(values < low) or np.any(values > high):
        raise ValueError("Observed cell is outside the fixed decoder support")
    # Bounds are fixed data. Computing them independently of the autograd
    # means also prevents infinity * zero artifacts at the two tail cells.
    value = values.astype(np.float64)
    lower, upper = np.full(value.shape, -np.inf), np.full(value.shape, np.inf)
    left, right = values > low, values < high
    if kind == "visual":
        lower[left] = np.log(value[left] - .5) - np.log(255.5 - value[left])
        upper[right] = np.log(value[right] + .5) - np.log(254.5 - value[right])
    else:
        lo, hi = (value[left] - .5) / 32767., (value[right] + .5) / 32767.
        lower[left] = .5 * (np.log1p(lo) - np.log1p(-lo))
        upper[right] = .5 * (np.log1p(hi) - np.log1p(-hi))
    a = (torch.from_numpy(lower) - mean) / sigma
    b = (torch.from_numpy(upper) - mean) / sigma
    reflected = a >= 0.
    large = _log_cdf_with_fixed_infinite_edges(torch.where(reflected, -a, b))
    small = _log_cdf_with_fixed_infinite_edges(torch.where(reflected, -b, a))
    difference = small - large
    if bool((difference >= 0.).any()) or bool(torch.isnan(difference).any()):
        raise ArithmeticError("Positive observable cell mass was not numerically resolved")
    result = large + torch.log(-torch.expm1(difference))
    if not bool(torch.isfinite(result).all()) or bool((result > 0.).any()):
        raise ArithmeticError("A finite nonpositive observable log mass is required")
    return result


def observation_log_mass_tensor(raw, observation, *, sigma=EMISSION_SIGMA):
    observation = validate_observation(observation)
    if type(raw) is not dict or set(raw) != set(SHAPES):
        raise ValueError("Every decoder modality is required")
    terms = {}
    for name in ("image", "audio", "video"):
        mean = _tensor(raw[name], name)
        if mean.shape != (1, *SHAPES[name]):
            raise ValueError("This explicit likelihood profile supports one complete source at a time")
        terms[name] = cell_log_mass_tensor(observation[name], mean[0], sigma=sigma,
                                            kind="audio" if name == "audio" else "visual").sum()
    if type(raw["text"]) not in (tuple, list) or len(raw["text"]) != 2:
        raise ValueError("Both normalized text heads are required")
    text = []
    for index, (logits, count) in enumerate(zip(raw["text"], (63, 17), strict=True)):
        logits = _tensor(logits, "Text logits")
        if logits.shape != (1, count) or bool((logits.abs() > 1e6).any()):
            raise ValueError("Text head shape or numerical domain changed")
        text.append(logits.log_softmax(-1)[0, int(observation["text"][index])])
    terms["text"] = torch.stack(text).sum()
    return torch.stack(tuple(terms.values())).sum(), terms


def prior_particle_surrogate(log_emissions, hit_log_masses):
    """Complete mixed derivative of E log[(1/K) sum_i q_theta(y|Z_i)].

    Particles must be independent conditional on the same fixed public input.
    The score is the sum of every discrete conditional event score for that
    particle; smooth conditional transport remains in each log emission graph.
    A leave-one-particle-out baseline excludes *all* of the scored particle.
    Its parameter dependence is detached in the score multiplier.
    """
    log_emissions = _tensor(log_emissions, "Particle log emissions")
    hit_log_masses = _tensor(hit_log_masses, "Complete particle hit log masses")
    if (log_emissions.ndim != 1 or not 1 <= len(log_emissions) <= 8
            or hit_log_masses.shape != log_emissions.shape or bool((log_emissions > 0.).any())
            or bool((hit_log_masses > 0.).any())):
        raise ValueError("Supply one complete finite log emission and event score per particle")
    count = len(log_emissions)
    objective = torch.logsumexp(log_emissions, 0) - math.log(count)
    if count == 1:
        baselines = torch.zeros_like(log_emissions)
    else:
        baselines = torch.stack([torch.logsumexp(torch.cat((log_emissions[:i], log_emissions[i + 1:])), 0)
                                 - math.log(count - 1) for i in range(count)])
    surrogate = objective + ((objective - baselines).detach() * hit_log_masses).sum()
    return {"surrogate": surrogate, "sample_log_mean_likelihood": objective,
            "particle_log_emissions": log_emissions, "particle_hit_log_masses": hit_log_masses,
            "leave_one_out_baselines": baselines.detach(),
            "normalized_particle_weights": log_emissions.softmax(0).detach()}


def fixed_schedule_particle_likelihood(model, public, observation, *, seeds, schedule):
    """Build graphs for a separately declared offline proper-model objective.

    No private target is provided to encode/advance, no training RNG controls a
    deployed action, and no actual-cost claim is inferred from this graph work.
    Training/deployment/output-codec profiles must be independently qualified.
    """
    if type(model) is not SampledJointGeneratorV3 or not torch.is_grad_enabled():
        raise ValueError("Use the sampled model with an explicit offline autograd context")
    if (type(seeds) not in (tuple, list) or not 1 <= len(seeds) <= 8 or len(set(seeds)) != len(seeds)
            or any(type(s) is not int or not 0 <= s < 2 ** 63 for s in seeds)):
        raise ValueError("One distinct owned CPU stream is required per particle")
    if (type(schedule) not in (tuple, list) or not 1 <= len(schedule) <= 8
            or any(a not in ACTIONS[:6] for a in schedule)
            or not any(a in ACTIONS[:5] for a in schedule)):
        raise ValueError("Specify a fixed public content/verification schedule, without hidden STOP choice")
    observation = validate_observation(observation)
    identity = digest(model_execution_snapshot(model))
    log_emissions, scores, receipts = [], [], []
    for seed in seeds:
        generator = torch.Generator(device="cpu").manual_seed(seed)
        state = model.encode(public)
        if len(state.shared) != 1:
            raise ValueError("Particles must share one complete public source")
        terms, traces = [], []
        for action in schedule:
            state, aux = model.advance(state, action, public, core_generator=generator)
            terms.append(aux["kernel_log_mass"].sum())
            traces.append(aux["sampled_receipt"])
        log_mass, partitions = observation_log_mass_tensor(model.outputs(state), observation)
        log_emissions.append(log_mass)
        scores.append(torch.stack(terms).sum())
        receipts.append({"seed": seed, "terminal_state_sha256": tensor_digest(state.tensors()),
                         "final_rng_sha256": tensor_digest(generator.get_state()), "steps": traces,
                         "modality_log_masses": {m: float(value.detach()) for m, value in partitions.items()}})
    result = prior_particle_surrogate(torch.stack(log_emissions), torch.stack(scores))
    if digest(model_execution_snapshot(model)) != identity:
        raise RuntimeError("The model changed while constructing one offline particle objective")
    result["receipt"] = {"schema": PROFILE, "model_execution_sha256": identity,
                         "public_input_sha256": tensor_digest(public),
                         "observation_sha256": tensor_digest({k: torch.from_numpy(v) for k, v in observation.items()}),
                         "seeds": list(seeds), "schedule": list(schedule), "particles": receipts,
                         "target_enters_generation_state": False,
                         "objective_expectation_is_lower_bound": True,
                         "single_sample_is_pointwise_likelihood_bound": False,
                         "exact_marginal_likelihood_computed": False,
                         "finite_prng_independence_certified": False,
                         "physical_cost_gradient_claimed": False}
    return result
