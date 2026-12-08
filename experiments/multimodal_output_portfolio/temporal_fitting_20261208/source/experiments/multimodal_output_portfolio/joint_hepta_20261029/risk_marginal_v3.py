"""Conditional emission marginalization; the legacy loss is not changed.

Text marginalization supplies a zero-mean control variate for the full measured
cost objective. A service-cost objective is available separately. Scalar
Gaussian quadrature gives analytic enclosures for independent scalar transforms,
not an unverified exact expectation of a palette-coupled GIF or physical timing.
Numerical bounds use ordinary float64/libm, not directed interval arithmetic.
"""

from dataclasses import dataclass
import math


def _objective(gamma, weight):
    if not math.isfinite(gamma) or gamma <= 0 or not math.isfinite(weight) or weight < 0:
        raise ValueError("A positive finite gamma and nonnegative reward weight are required")
    return math.expm1(-gamma * weight)


def text_factor(correct_probabilities, gamma=2., weight=.175):
    """E exp(-gamma*text_reward), conditional on two independent heads."""
    probabilities = tuple(correct_probabilities)
    delta = _objective(gamma, weight)
    if len(probabilities) != 2 or any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Two conditional correct-label probabilities are required")
    return math.prod(1 + delta * p for p in probabilities)


def text_logit_gradient(probabilities, correct, gamma=2., weight=.175):
    """Small finite-law oracle; derivatives are with respect to every head logit."""
    if len(probabilities) != 2 or len(correct) != 2:
        raise ValueError("Two categorical heads are required")
    for law, label in zip(probabilities, correct):
        if (not law or type(label) is not int or not 0 <= label < len(law)
                or any(not math.isfinite(p) or p < 0 for p in law)
                or not math.isclose(math.fsum(law), 1., abs_tol=1e-12, rel_tol=0)):
            raise ValueError("Invalid normalized categorical law")
    delta = _objective(gamma, weight)
    factors = [1 + delta * law[label] for law, label in zip(probabilities, correct)]
    gradients = [tuple(factors[1 - j] * delta * law[label] * (int(c == label) - p)
                       for c, p in enumerate(law))
                 for j, (law, label) in enumerate(zip(probabilities, correct))]
    return math.prod(factors), gradients


def torch_text_factor(logits, target, gamma=2., weight=.175):
    """Differentiable conditional factor; importing this module needs no Torch."""
    import torch
    delta = _objective(gamma, weight)
    if (len(logits) != 2 or target.ndim != 2 or target.shape[0] < 1 or target.shape[1] != 2
            or target.dtype not in (torch.int32, torch.int64)):
        raise ValueError("Expected two batched heads and integer target labels")
    factors = []
    for j, head in enumerate(logits):
        if (head.ndim != 2 or head.shape[0] != target.shape[0] or head.shape[1] < 2
                or head.dtype not in (torch.float32, torch.float64) or not bool(torch.isfinite(head).all())
                or head.device != target.device or head.dtype != logits[0].dtype
                or not bool(((target[:, j] >= 0) & (target[:, j] < head.shape[1])).all())):
            raise ValueError("Invalid categorical logits or labels")
        p = head.softmax(-1).gather(1, target[:, j:j + 1].long())[:, 0]
        factors.append(1 + delta * p)
    return factors[0] * factors[1]


def _torch_vector(value, reference):
    import torch
    result = torch.as_tensor(value, dtype=reference.dtype, device=reference.device)
    if result.numel() == 1:
        result = result.reshape(()).expand_as(reference)
    if result.shape != reference.shape or not bool(torch.isfinite(result).all()):
        raise ValueError("Finite batch-aligned rewards, costs and scores are required")
    return result


def full_cost_text_cv_loss(logits, target, sampled_text, media_reward, proxy_cost,
                           full_net_return, nontext_log_probability, *, gamma=2., strength=1.):
    """Preserve the full measured-cost objective using an analytic text proxy.

The proxy cost is known conditional on prefix/media and cannot depend on text.
The supplied nontext score excludes text. Full cost may depend on the realized
text/media. Any direct parameter derivative of physical cost remains outside
the score estimator's assumptions. Strength is frozen independently of this draw.
No variance reduction is claimed for arbitrary full/proxy residual correlation.
"""
    import torch
    if not isinstance(strength, (int, float)) or not math.isfinite(strength):
        raise ValueError("Control-variate strength must be a frozen finite number")
    factor = torch_text_factor(logits, target, gamma)
    media, cost, net, nontext = [_torch_vector(v, factor) for v in
                               (media_reward, proxy_cost, full_net_return, nontext_log_probability)]
    if (any(v.requires_grad for v in (media, cost, net)) or not bool(((media >= 0) & (media <= .65)).all())
            or not bool((cost >= 0).all()) or sampled_text.shape != target.shape
            or sampled_text.dtype not in (torch.int32, torch.int64) or sampled_text.device != target.device):
        raise ValueError("Observed payoffs/costs must be frozen; sampled text must obey the declared law")
    text_score = torch.zeros_like(factor)
    for j, head in enumerate(logits):
        if not bool(((sampled_text[:, j] >= 0) & (sampled_text[:, j] < head.shape[1])).all()):
            raise ValueError("Sampled text outside its categorical support")
        text_score = text_score + head.log_softmax(-1).gather(1, sampled_text[:, j:j + 1].long())[:, 0]
    text_reward = .175 * (sampled_text == target).to(factor.dtype).sum(-1)
    scale = torch.exp(gamma * (cost - media)).detach()
    proxy = torch.expm1(-gamma * (media + text_reward - cost)) / gamma
    full = torch.expm1(-gamma * net) / gamma
    conditional = (scale * factor - 1) / gamma
    if not bool(torch.isfinite(torch.stack((scale, proxy, full, conditional))).all()):
        raise ValueError("Risk moment overflow; the full objective is not clipped")
    loss = (strength * (conditional.detach() * nontext + scale * factor / gamma)
            + (full - strength * proxy).detach() * (nontext + text_score)).mean()
    return loss, {"full_moment_objective_mean": float(full.mean()),
                  "proxy_conditional_objective_mean": float(conditional.detach().mean()),
                  "residual_objective_mean": float((full - proxy).mean()), "strength": strength,
                  "objective": "full_observed_cost", "marginalized_categorical_heads": 2,
                  "physical_cost_text_independence_assumed": False,
                  "direct_parameter_cost_derivative_modelled": False,
                  "unconditional_variance_reduction_claimed": False}


def fixed_service_text_rb_loss(logits, target, media_reward, service_cost, nontext_log_probability, gamma=2.):
    """Unbiased score surrogate for (E exp(-gamma R_net)-1)/gamma.

nontext_log_probability must contain the sampled prefix and media scores and
exclude both text scores. Rewards/costs are observed constants. The direct text
factor derivative remains live through emission heads, shared state and encoder.
This does not silently replace the measured-CPU/wall objective in the runtime.
"""
    import torch
    factor = torch_text_factor(logits, target, gamma)
    media, cost, score = [_torch_vector(v, factor) for v in (media_reward, service_cost, nontext_log_probability)]
    if (cost.requires_grad or media.requires_grad or not bool(((media >= 0) & (media <= .65)).all())
            or not bool((cost >= 0).all())):
        raise ValueError("Fixed service costs and actual media reward must be frozen observed inputs")
    scale = torch.exp(gamma * (cost - media)).detach()
    moment = scale * factor
    if not bool(torch.isfinite(moment).all()):
        raise ValueError("Risk moment overflow; the objective is not clipped")
    loss = (((moment - 1).detach() * score + scale * factor) / gamma).mean()
    return loss, {"conditional_moment_mean": float(moment.detach().mean()),
                  "marginalized_categorical_heads": 2, "objective": "fixed_service_cost",
                  "physical_CPU_wall_cost_marginalized": False,
                  "sampled_media_and_prefix_scores_still_required": True}


@dataclass(frozen=True)
class MomentBounds:
    lower: float
    upper: float
    mean_gradient_lower: float
    mean_gradient_upper: float


def _normal_mass(left, right):
    if left >= 0:
        return (math.erfc(left / math.sqrt(2)) - math.erfc(right / math.sqrt(2))) / 2
    if right <= 0:
        return (math.erfc(-right / math.sqrt(2)) - math.erfc(-left / math.sqrt(2))) / 2
    return 1 - (math.erfc(-left / math.sqrt(2)) + math.erfc(right / math.sqrt(2))) / 2


def gaussian_scalar_moment_bounds(mean, target, kappa, *, sigma=.035, transform="sigmoid",
                                  cells=128, cutoff=8., quantization_levels=None):
    """Enclose E exp[-kappa*(q(g(X))-target)^2] and its mean derivative.

X~Normal(mean,sigma^2). q is identity or nearest-even scalar rounding to 1/levels.
Tail intervals are included, not discarded. Gaussian score integration proves
the derivative bounds even when q is discontinuous. This is not a GIF model.
"""
    if (any(not math.isfinite(v) for v in (mean, target, kappa, sigma, cutoff)) or sigma <= 0
            or kappa < 0 or cutoff <= 0 or type(cells) is not int or cells < 2 or cells % 2
            or transform not in ("sigmoid", "tanh")
            or (quantization_levels is not None and (type(quantization_levels) is not int or quantization_levels < 1))):
        raise ValueError("Invalid scalar Gaussian integration contract")
    lower_support = -1 if transform == "tanh" else 0
    if not lower_support <= target <= 1:
        raise ValueError("Target is outside the declared transform range")
    if kappa == 0:
        return MomentBounds(1., 1., 0., 0.)
    def emit(z):
        x = mean + sigma * z
        if transform == "tanh":
            value = math.tanh(x)
        else:
            value = 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))
        return round(value * quantization_levels) / quantization_levels if quantization_levels else value
    def density(z):
        return math.exp(-.5 * z * z) / math.sqrt(2 * math.pi)
    points = sorted({-math.inf, math.inf, 0., *[-cutoff + 2 * cutoff * i / cells for i in range(cells + 1)]})
    low, high, grad_low, grad_high = [], [], [], []
    for left, right in zip(points, points[1:]):
        yl, yr = emit(left), emit(right)
        distance_min = 0 if yl <= target <= yr else min(abs(yl - target), abs(yr - target))
        distance_max = max(abs(yl - target), abs(yr - target))
        lo, hi = math.exp(-kappa * distance_max**2), math.exp(-kappa * distance_min**2)
        mass, score_mass = _normal_mass(left, right), (density(left) - density(right)) / sigma
        low.append(mass * lo); high.append(mass * hi)
        grad_low.append(min(score_mass * lo, score_mass * hi))
        grad_high.append(max(score_mass * lo, score_mass * hi))
    return MomentBounds(math.fsum(low), math.fsum(high), math.fsum(grad_low), math.fsum(grad_high))


def media_series_bounds(laplace_moment_intervals, gamma=2., media_weight=.65):
    """Enclose E exp[-gamma*media_weight*exp(-4S)] from Q_k=E exp(-4kS).

The supplied intervals must actually enclose Q_0,...,Q_N of one common S>=0.
Independent coordinate quadrature can construct Q_k as a product of intervals.
Alternating Taylor remainder has a known sign and a rigorous analytic size.
"""
    _objective(gamma, media_weight)
    if (not laplace_moment_intervals or tuple(laplace_moment_intervals[0]) != (1., 1.)
            or any(not (math.isfinite(lo) and math.isfinite(hi) and 0 <= lo <= hi <= 1)
                   for lo, hi in laplace_moment_intervals)):
        raise ValueError("Require certified Laplace moment intervals starting at Q_0=1")
    a, lower, upper, coefficient = gamma * media_weight, [], [], 1.
    for k, (lo, hi) in enumerate(laplace_moment_intervals):
        if k:
            coefficient *= -a / k
        lower.append(min(coefficient * lo, coefficient * hi))
        upper.append(max(coefficient * lo, coefficient * hi))
    order = len(laplace_moment_intervals) - 1
    remainder = abs(coefficient) * a / (order + 1)
    lo = max(math.exp(-a), math.fsum(lower) - (remainder if order % 2 == 0 else 0))
    hi = min(1., math.fsum(upper) + (remainder if order % 2 else 0))
    if lo > hi + 1e-14:
        raise ValueError("Provided moment intervals are numerically inconsistent")
    return {"lower": lo, "upper": max(lo, hi), "order": order,
            "uniform_taylor_error": remainder, "floating_point_interval_certified": False}


def series_mean_gradient_tail(order, sigma=.035, gamma=2., media_weight=.65):
    if type(order) is not int or order < 0 or not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("A nonnegative Taylor order and positive sigma are required")
    _objective(gamma, media_weight)
    remainder = (gamma * media_weight)**(order + 1) / math.factorial(order + 1)
    return remainder / (sigma * math.sqrt(2 * math.pi))


def codec_reward_error_bound(max_rounding_errors, max_target_distances, media_weight=.65):
    """A pathwise reward/CE bound, conditional on a proven codec error bound."""
    if (len(max_rounding_errors) != len(max_target_distances) or not max_rounding_errors
            or any(not math.isfinite(x) or x < 0 for x in (*max_rounding_errors, *max_target_distances))
            or not math.isfinite(media_weight) or media_weight < 0):
        raise ValueError("Matched nonnegative per-modality codec and range bounds are required")
    error_s = math.fsum(2 * distance * error + error**2
                        for error, distance in zip(max_rounding_errors, max_target_distances))
    return media_weight * -math.expm1(-4 * error_s)
