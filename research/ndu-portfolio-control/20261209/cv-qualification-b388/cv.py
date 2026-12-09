"""First-order raw-Gaussian control variate for the original proper risk.

The caller supplies the original target/text-RB form and the same four actual
paths. No new random numbers, neural calls, output law or objective are used.
"""

from fractions import Fraction
import math

import torch


MEDIA = ("image", "audio", "video")
BANDWIDTHS = (0.1, 0.3, 1.0)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pair_kernel(left, right, left_heads, right_heads):
    """Literal full-head polynomial; both total masses remain live."""
    distance = sum((left[m] - right[m]).square().mean() for m in MEDIA)
    u, v = left_heads
    r, s = right_heads
    a, b = torch.dot(u, r), torch.dot(v, s)
    tu, tv = u.sum() * r.sum(), v.sum() * s.sum()
    weights = torch.stack((a * b, a * (tv - b), (tu - a) * b, (tu - a) * (tv - b)))
    mismatch = distance.new_tensor((0.0, 1.0, 1.0, 2.0))
    return torch.stack(
        [torch.dot(weights, torch.exp(-(distance + mismatch) / (2 * h * h))) for h in BANDWIDTHS]
    ).mean()


def smooth_terms(media, heads, targets, weights):
    """Proxy student terms, particle influence and own-excluded baseline.

The fixed target-target term is omitted because its derivative is zero. This
omission changes neither the correction nor any particle influence.
"""
    count = len(media)
    require(count >= 3 and count == len(heads), "At least three full particles are required")
    require(len(targets) == len(weights) > 0, "Incomplete target law")
    require(all(isinstance(w, Fraction) and w > 0 for w in weights) and sum(weights) == 1,
            "Target masses must be a fixed exact rational probability law")
    converted = []
    for target in targets:
        physical = {m: torch.as_tensor(target[m], dtype=torch.float64) / (32767.0 if m == "audio" else 255.0)
                    for m in MEDIA}
        one_hot = []
        for head, label in zip(heads[0], target["text"], strict=True):
            value = torch.zeros_like(head)
            value[int(label)] = 1.0
            one_hot.append(value)
        converted.append((physical, tuple(one_hot)))
    pairs = {}
    for i in range(count):
        for j in range(i + 1, count):
            pairs[i, j] = pair_kernel(media[i], media[j], heads[i], heads[j])
    target_values = torch.stack([
        torch.stack([pair_kernel(media[i], physical, heads[i], labels) * float(w)
                     for (physical, labels), w in zip(converted, weights, strict=True)]).sum()
        for i in range(count)
    ])
    pair_weight, target_weight = 2.0 / (count * (count - 1)), -2.0 / count
    objective = pair_weight * torch.stack(list(pairs.values())).sum() + target_weight * target_values.sum()
    influences, baselines = [], []
    for i in range(count):
        others = [j for j in range(count) if j != i]
        own_pairs = torch.stack([pairs[min(i, j), max(i, j)] for j in others]).sum()
        influences.append(pair_weight * own_pairs + target_weight * target_values[i])
        excluded_pairs = torch.stack([pairs[j, k] for j in others for k in others if j < k]).sum()
        excluded_pair_mean = 2.0 * excluded_pairs / ((count - 1) * (count - 2))
        excluded_target_mean = target_values[others].mean()
        baselines.append((2.0 / count) * (excluded_pair_mean - excluded_target_mean))
    return {"objective": objective, "coefficients": torch.stack(influences),
            "baselines": torch.stack(baselines), "pairs": pairs, "targets": target_values}


def build(form, factors, means, latents, targets, weights):
    """Add a zero-mean gradient correction with bit-identical reported primal."""
    count = len(factors)
    require(count == len(means) == len(latents) == 4, "The frozen qualification uses four complete paths")
    fixed, linked = [], []
    for row, raw in zip(means, latents, strict=True):
        require(set(row) == set(raw) == set(MEDIA), "A Gaussian modality is missing")
        a, b = {}, {}
        for name in MEDIA:
            mean, latent = row[name], raw[name]
            require(mean.shape == latent.shape and mean.dtype == latent.dtype == torch.float64
                    and mean.device.type == latent.device.type == "cpu"
                    and not latent.requires_grad and bool(torch.isfinite(latent).all()),
                    "Use the same detached raw CPU float64 Gaussian augmentation")
            # Forward exactly equals latent. Its derivative with respect to the
            # live mean is one, without subtract/add cancellation of latent.
            transport = latent + (mean - mean.detach())
            require(torch.equal(transport.detach(), latent), "Transport changed a raw Gaussian value")
            transform = torch.tanh if name == "audio" else torch.sigmoid
            a[name], b[name] = transform(latent)[0], transform(transport)[0]
        fixed.append(a)
        linked.append(b)
    heads = [row["head_probabilities"] for row in factors]
    proxy_fixed = smooth_terms(fixed, heads, targets, weights)
    proxy_transport = smooth_terms(linked, heads, targets, weights)
    require(torch.equal(proxy_fixed["objective"].detach(), proxy_transport["objective"].detach()),
            "Fixed and transported proxy primal values differ")
    c = proxy_fixed["coefficients"].detach()
    baseline = proxy_fixed["baselines"].detach()
    media_score = torch.stack([row["media_score"] for row in factors])
    core_score = torch.stack([row["kernel_score"] for row in factors])
    correction = (-proxy_fixed["objective"] + proxy_transport["objective"]
                  - (c * media_score).sum() - (baseline * core_score).sum())
    objective = form.objective + (correction - correction.detach())
    require(bool(torch.isfinite(objective)) and math.isfinite(float(correction.detach())),
            "Nonfinite CV correction")
    require(float(objective.detach()).hex() == form.risk.hex(), "CV changed the original risk bits")
    return objective, {
        "risk_hex": form.risk.hex(),
        "original_coefficients": list(form.coefficients),
        "proxy_coefficients": c.tolist(),
        "media_residual_coefficients": (c.new_tensor(form.coefficients) - c).tolist(),
        "leave_one_out_core_baselines": baseline.tolist(),
        "centered_core_coefficients": (c.new_tensor(form.coefficients) - baseline).tolist(),
        "proxy_objective_hex": float(proxy_fixed["objective"].detach()).hex(),
        "same_raw_gaussian_and_reported_primal": True,
        "first_order_only": True,
        "rounded_program_or_finite_PRNG_unbiasedness_claimed": False,
    }
