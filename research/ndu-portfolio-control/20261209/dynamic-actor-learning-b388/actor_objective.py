"""Proper-risk score for actor-only updates of an unchanged generator law."""

import torch

from common import require
from cv import smooth_terms


PARENT_KEYS = ("kernel_score", "media_score", "full_emission_score", "head_probabilities", "head_logits", "sampled_text")


def parent_factors(factors):
    require(len(factors) == 4 and all(set(row) == set(PARENT_KEYS) | {"actor_score", "prefix_score"} for row in factors),
            "An explicit complete dynamic factor is missing")
    return [{key: row[key] for key in PARENT_KEYS} for row in factors]


def build(form, factors, latents, targets, weights):
    require(len(factors) == len(latents) == 4, "Four independent complete paths are required")
    actor = torch.stack([row["actor_score"] for row in factors])
    # This is only the already qualified own-excluded baseline. No media
    # score correction contributes to actor derivatives of a fixed generator.
    with torch.no_grad():
        raw_media = [{m: (torch.tanh if m == "audio" else torch.sigmoid)(latent[m])[0]
                      for m in ("image", "audio", "video")} for latent in latents]
        heads = [tuple(h.detach() for h in row["head_probabilities"]) for row in factors]
        baseline = smooth_terms(raw_media, heads, targets, weights)["baselines"].detach()
    coefficients = actor.new_tensor(form.coefficients)
    score = ((coefficients - baseline) * actor).sum()
    objective = actor.new_tensor(form.risk) + (score - score.detach())
    require(bool(torch.isfinite(objective)) and float(objective.detach()).hex() == form.risk.hex(),
            "The actor surrogate changed the original proper-risk primal")
    return objective, {"proper_risk_hex": form.risk.hex(), "actor_coefficients": coefficients.tolist(),
                       "leave_other_complete_path_baselines": baseline.tolist(),
                       "actor_scores_hex": [float(v.detach()).hex() for v in actor],
                       "stochastic_STOP_score_included": True, "generator_parameters_updated": False,
                       "media_Gaussian_CV_gradient_used_for_actor": False,
                       "hard_actions_differentiated_pathwise": False,
                       "ideal_law_first_order_only": True, "literal_finite_head_mass_limit_preserved": True}
