"""Population score learning that retains admitted failed trajectories.

An exogenous failure before any parameter-dependent draw has zero likelihood
score, but its observed return remains in the population moment, CE and batch
normalization. A later failure retains every draw's score already accumulated.
No failure-probability derivative is invented here. Gradient identities require
a complete correct conditional law, predictable baselines, independent LOO
episodes and parameter-exogenous fault/timing/reward components. Actual runtime
exceptions do not, by themselves, establish those assumptions.
"""

import math

import torch

from .learning import critic_log_moment_loss, population_metrics


def _scalar(value, name):
    if (not torch.is_tensor(value) or value.dtype not in (torch.float32, torch.float64)
            or value.numel() != 1 or not bool(torch.isfinite(value).all())):
        raise ValueError(f"{name} must be one finite floating tensor")
    return value.reshape(())


def _baseline(value, prefix_cost, gamma, bound):
    value = _scalar(value, "Pre-draw baseline").detach()
    if not math.isfinite(prefix_cost) or prefix_cost < 0:
        raise ValueError("Baseline prefix cost must be finite and nonnegative")
    log_moment = value + 2 * prefix_cost
    clipped = log_moment.clamp(-bound, bound)
    return (clipped / 2 if gamma == 0 else torch.expm1(clipped) / 2), int(float(clipped) != float(log_moment))


def conditional_score_loss(episodes, *, gamma=2.0, baseline_log_bound=12.0,
                           independent_episodes=False):
    """Minimize the unnormalized moment; never condition the batch on success.

    An empty score is admitted only for a recorded failure, and its declared
    joint log probability must also be zero. This excludes accidentally using
    successful deterministic, parameter-dependent emissions in a score-only
    estimator. The failure's probability must be exogenous or represented by
    supplied conditional scores; the exception string is not evidence of that.
    """
    if (isinstance(gamma, bool) or gamma not in (0.0, 2.0) or not episodes
            or not math.isfinite(baseline_log_bound) or baseline_log_bound <= 0):
        raise ValueError("Unsupported objective, baseline bound or empty batch")
    if len(episodes) > 1 and independent_episodes is not True:
        raise ValueError("Residual LOO requires independent episode choices")
    reference = _scalar(episodes[0].log_probability, "Joint score")
    returns = reference.new_tensor([e.net_return for e in episodes]).detach()
    if returns.ndim != 1 or not bool(torch.isfinite(returns).all()):
        raise ValueError("Every admitted trajectory needs a finite observed return")
    moments = -returns if gamma == 0 else torch.expm1(-gamma * returns) / gamma
    if not bool(torch.isfinite(moments).all()):
        raise ValueError("Actual moment overflow; failed returns are not clipped")
    initial, zero_score, clipped_count = [], [], 0
    for episode in episodes:
        score = _scalar(episode.log_probability, "Joint score")
        if score.dtype != reference.dtype or score.device != reference.device:
            raise ValueError("Mixed score dtype/device in one update")
        terms = episode.score_terms
        if terms:
            reconstructed = torch.stack([_scalar(t.log_probability, "Conditional score") for t in terms]).sum()
            if not torch.allclose(reconstructed.detach(), score.detach(), rtol=1e-5, atol=1e-4):
                raise ValueError("Conditional scores do not reconstruct the declared joint law")
        elif float(score.detach()) != 0 or not getattr(episode, "record", {}).get("failure"):
            raise ValueError("Empty score requires a declared pre-draw failure with zero joint score")
        zero_score.append(not terms)
        if episode.critic_values:
            value, clipped = _baseline(episode.critic_values[0], 0.0, gamma, baseline_log_bound)
            clipped_count += clipped
        else:
            value = reference.new_zeros(())
        initial.append(value)
    residuals = moments - torch.stack(initial)
    corrections = ((residuals.sum() - residuals) / (len(episodes) - 1)
                   if len(episodes) > 1 else torch.zeros_like(residuals))
    losses, coefficients = [], []
    for index, episode in enumerate(episodes):
        terms = []
        for term in episode.score_terms:
            baseline, clipped = _baseline(term.prior_log_moment, term.prefix_cost, gamma, baseline_log_bound)
            clipped_count += clipped
            coefficient = (moments[index] - baseline - corrections[index]).detach()
            terms.append(coefficient * term.log_probability)
            coefficients.append(float(coefficient))
        losses.append(torch.stack(terms).sum() if terms else _scalar(episode.log_probability, "Joint score") * 0)
    loss = torch.stack(losses).mean()  # denominator includes all admitted failures
    return loss, {**population_metrics(returns), "training_gamma": gamma,
                  "moment_objective_estimate": float(moments.mean()),
                  "zero_score_failed_episodes": sum(zero_score),
                  "sampled_conditional_terms": len(coefficients),
                  "loss_denominator_episodes": len(episodes),
                  "loo_pool_episodes": len(episodes),
                  "baseline_only_clipped": clipped_count,
                  "baseline": "pre_draw_conditional_plus_other_independent_episode_residual_LOO",
                  "coefficient_mean_square": sum(v * v for v in coefficients) / max(1, len(coefficients)),
                  "coefficient_diagnostic_is_not_gradient_variance": True,
                  "failure_law_exogeneity_verified": False,
                  "parameter_dependent_fault_or_physical_timing_derivative_modelled": False,
                  "unbiased_only_under_complete_law_and_declared_exogeneity": True,
                  "success_conditioning_or_failed_sample_deletion": False}


def critic_loss(episodes, *, gamma=2.0):
    """Fit only actual pre-draw values, including their eventual failed returns.

    An episode that failed before producing any critic state contributes no
    invented critic example. Its return still belongs to conditional_score_loss
    and population evaluation. Inputs must already be detached from the generator
    by the model's critic interface, as in V1/V2.
    """
    if not episodes or isinstance(gamma, bool) or gamma not in (0.0, 2.0):
        raise ValueError("Cannot fit an empty batch or an unsupported critic objective")
    predictions, suffix = [], []
    for episode in episodes:
        if len(episode.critic_values) != len(episode.suffix_returns):
            raise ValueError("Only aligned executed critic states and suffix returns are valid")
        predictions.extend(_scalar(v, "Executed critic prediction") for v in episode.critic_values)
        suffix.extend(episode.suffix_returns)
    if not predictions:
        zero = _scalar(episodes[0].log_probability, "Joint score") * 0
        return zero, {"samples": 0, "episodes": len(episodes), "invented_initial_states": False}
    loss, stats = critic_log_moment_loss(torch.stack(predictions), suffix, gamma=gamma)
    return loss, {**stats, "episodes": len(episodes), "invented_initial_states": False}
