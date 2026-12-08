"""Full-cost hybrid: pathwise pre-codec media, analytic text, scored residual.

The original loss is not changed. All admitted failures stay in the denominator.
Action baselines target the full objective; emission baselines target only the
full-minus-proxy residual. Fixed sigma and a correct retained pathwise graph are
required. Timing/fault-law derivative limitations of the full score remain.
"""

import math

import torch

from .learning import _vector, population_metrics
from .learning_v3 import _baseline, _scalar
from .risk_marginal_v3 import torch_text_factor


def _strength(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("Strength must be frozen independently of the current draws")
    return value


def hybrid_score_terms(action_log_probability, emission_log_probability, full_moment_cost,
                       proxy_moment_cost, conditional_proxy, *, strength=1.):
    """Vector surrogate; exact-law callers may weight terms by detached masses.

Only conditional_proxy retains its direct pathwise/text derivative. Observed
full/proxy values and all score coefficients are frozen. No same-batch CE ratio.
"""
    strength = _strength(strength)
    action, emission, full, proxy, conditional = [_vector(v, "Hybrid term") for v in
        (action_log_probability, emission_log_probability, full_moment_cost, proxy_moment_cost, conditional_proxy)]
    if any(v.shape != action.shape or v.device != action.device or v.dtype != action.dtype
           for v in (emission, full, proxy, conditional)):
        raise ValueError("Hybrid terms require matching batch shape, dtype and device")
    residual = full.detach() - strength * proxy.detach()
    return ((residual + strength * conditional.detach()) * action
            + residual * emission + strength * conditional)


def _proxy(episode, target):
    draw = episode.emission_draw
    if (not episode.record.get("collected_emission_partitions")
            or episode.record.get("emission_law") != "stochastic"):
        raise ValueError("Hybrid learning needs the retained stochastic emission law")
    for score in (draw.joint_log_probability, draw.media_log_probability, draw.text_log_probability):
        if score.shape != (1,) or not bool(torch.isfinite(score).all()):
            raise ValueError("One finite retained emission partition is required")
    if not torch.allclose(draw.joint_log_probability.detach(),
                         (draw.media_log_probability + draw.text_log_probability).detach(), rtol=1e-5, atol=1e-4):
        raise ValueError("Media/text partitions do not reconstruct the emission law")
    errors = []
    for name in ("image", "audio", "video"):
        sample, path = draw.sampled[name], draw.pathwise[name]
        if (sample.shape != path.shape or sample.shape != target[name].shape or sample.shape[0] != 1
                or sample.requires_grad or target[name].requires_grad
                or not bool(torch.isfinite(torch.stack((sample, path.detach(), target[name]))).all())
                or not torch.allclose(sample, path.detach(), rtol=1e-6, atol=1e-7)):
            raise ValueError("The live pathwise media must represent the same frozen observed sample")
        # Exact primal alignment, retaining the already supplied reparameterized
        # transform derivative; this is not a derivative through a codec/round.
        live = sample + (path - path.detach())
        errors.append((live - target[name]).square().flatten(1).mean(1))
    media = .65 * torch.exp(-4 * torch.stack(errors, -1).sum(-1))
    cost = episode.proxy_service_cost
    if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0:
        raise ValueError("Proxy service cost must be prepaid and detached")
    factor = torch_text_factor(draw.text_logits, target["text"])
    correct = .175 * (draw.sampled["text"] == target["text"]).to(media.dtype).sum(-1)
    proxy = torch.expm1(-2 * (media.detach() + correct - cost)) / 2
    conditional = (torch.exp(2 * (cost - media)) * factor - 1) / 2
    if not bool(torch.isfinite(torch.stack((proxy, conditional))).all()):
        raise ValueError("Hybrid proxy moment overflow; objective values are not clipped")
    return proxy.reshape(()).detach(), conditional.reshape(())


def conditional_hybrid_cv_loss(episodes, targets, *, strength=1., action_baseline="conditional_loo",
                               emission_baseline="zero", baseline_log_bound=12., independent_episodes=False):
    """Preserve full measured-cost gamma2 objective with a mixed gradient CV.

Hf/Ho denote full/proxy moment costs and F the text-conditional pathwise proxy:
  (Hf-lambda Ho+lambda F) Sa + (Hf-lambda Ho) Se + lambda dF.
Actions retain predictable full-target baselines. Emissions receive only a
residual baseline: zero or other-independent-episode residual LOO. A full-target
critic cannot be carried into this emission coefficient by simple subtraction.
"""
    strength = _strength(strength)
    if (not episodes or len(episodes) != len(targets) or action_baseline not in ("zero", "conditional_loo")
            or emission_baseline not in ("zero", "independent_loo")
            or not math.isfinite(baseline_log_bound) or baseline_log_bound <= 0):
        raise ValueError("Valid complete population, targets and separate baseline contracts are required")
    use_loo = action_baseline == "conditional_loo" or emission_baseline == "independent_loo"
    if len(episodes) > 1 and use_loo and independent_episodes is not True:
        raise ValueError("LOO requires independent episode choices; enumeration may use zero baselines")
    reference = _scalar(episodes[0].log_probability, "Joint score")
    returns = reference.new_tensor([e.net_return for e in episodes]).detach()
    full = torch.expm1(-2 * returns) / 2
    if not bool(torch.isfinite(torch.stack((returns, full))).all()):
        raise ValueError("Every full observed return and its moment must remain finite")
    actions, emissions, proxies, conditionals, initial = [], [], [], [], []
    available, failed_after_draw, baseline_clipped = 0, 0, 0
    for episode, target in zip(episodes, targets, strict=True):
        score = _scalar(episode.log_probability, "Joint score")
        if score.dtype != reference.dtype or score.device != reference.device:
            raise ValueError("Mixed score dtype/device")
        terms = episode.score_terms
        if any(t.kind not in ("action", "emission") for t in terms):
            raise ValueError("An unmodeled conditional score node cannot be silently ignored")
        if terms:
            reconstructed = torch.stack([_scalar(t.log_probability, "Conditional score") for t in terms]).sum()
            if not torch.allclose(reconstructed.detach(), score.detach(), rtol=1e-5, atol=1e-4):
                raise ValueError("Retained conditional scores do not reconstruct the full law")
        elif float(score.detach()) != 0 or not episode.record.get("failure"):
            raise ValueError("Empty score is only valid for a retained pre-draw failure")
        action_terms = [t for t in terms if t.kind == "action"]
        emission_terms = [t for t in terms if t.kind == "emission"]
        if len(emission_terms) > 1:
            raise ValueError("This profile has one terminal emission node")
        actions.append(torch.stack([t.log_probability for t in action_terms]).sum() if action_terms else score * 0)
        emissions.append(emission_terms[0].log_probability if emission_terms else score * 0)
        draw = getattr(episode, "emission_draw", None)
        if draw is None:
            if emission_terms or not episode.record.get("failure"):
                raise ValueError("Missing emission partition; do not reinterpret sampled emissions as pre-draw failure")
            proxies.append(reference.new_zeros(())); conditionals.append(score * 0)
        else:
            if (not emission_terms or not torch.allclose(draw.joint_log_probability[0].detach(),
                    emission_terms[0].log_probability.detach(), rtol=1e-5, atol=1e-4)):
                raise ValueError("A retained draw must have exactly its already-sampled emission score")
            proxy, conditional = _proxy(episode, target)
            proxies.append(proxy); conditionals.append(conditional)
            available += 1; failed_after_draw += int(bool(episode.record.get("failure")))
        if action_baseline == "conditional_loo" and episode.critic_values:
            value, clipped = _baseline(episode.critic_values[0], 0., 2., baseline_log_bound)
            initial.append(value); baseline_clipped += clipped
        else:
            initial.append(reference.new_zeros(()))
    proxies, conditionals = torch.stack(proxies), torch.stack(conditionals)
    residual = (full - strength * proxies).detach()
    def loo(values):
        return (values.sum() - values) / (len(episodes) - 1) if len(episodes) > 1 else torch.zeros_like(values)
    action_loo = loo(full - torch.stack(initial)) if action_baseline == "conditional_loo" else torch.zeros_like(full)
    emission_loo = loo(residual) if emission_baseline == "independent_loo" else torch.zeros_like(residual)
    losses = hybrid_score_terms(torch.stack(actions), torch.stack(emissions), full, proxies, conditionals, strength=strength)
    corrections, action_coefficients = [], []
    for index, episode in enumerate(episodes):
        correction = emissions[index] * emission_loo[index].detach()
        for term in episode.score_terms:
            if term.kind != "action":
                continue
            baseline = reference.new_zeros(())
            if action_baseline == "conditional_loo":
                baseline, clipped = _baseline(term.prior_log_moment, term.prefix_cost, 2., baseline_log_bound)
                baseline_clipped += clipped
            correction = correction + (baseline + action_loo[index]).detach() * term.log_probability
            action_coefficients.append(float((residual[index] + strength * conditionals[index].detach()
                                              - baseline - action_loo[index]).detach()))
        corrections.append(correction)
    loss = (losses - torch.stack(corrections)).mean()
    return loss, {**population_metrics(returns), "estimator": "full_cost_media_pathwise_text_analytic_hybrid_cv",
        "strength": strength, "full_objective_changed": False, "moment_objective_estimate": float(full.mean()),
        "loss_denominator_episodes": len(episodes), "cv_available_episodes": available,
        "cv_failed_after_draw_episodes": failed_after_draw, "pre_emission_failures_retained": len(episodes) - available,
        "action_baseline": action_baseline, "action_baseline_target": "full_observed_cost_moment",
        "emission_baseline": emission_baseline, "emission_baseline_target": "full_minus_strength_proxy",
        "emission_full_target_critic_used": False, "baseline_only_clipped": baseline_clipped,
        "emission_residual_coefficient_mean_square": float(((residual - emission_loo).square()).mean()),
        "action_coefficient_mean_square": sum(x * x for x in action_coefficients) / max(1, len(action_coefficients)),
        "coefficient_diagnostic_is_not_gradient_variance": True,
        "unconditional_variance_reduction_claimed": False, "direct_timing_or_fault_derivative_modelled": False}
