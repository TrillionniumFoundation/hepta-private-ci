"""Add every adapted actor factor to the existing full-joint proper estimator."""

import math

import torch

from cv import build, require


PARENT_FACTOR_KEYS=("kernel_score","media_score","full_emission_score","head_probabilities","head_logits","sampled_text")


def parent_factors(factors):
    require(all(set(row)==set(PARENT_FACTOR_KEYS)|{"actor_score","prefix_score"} for row in factors),
            "Incomplete explicitly extended dynamic factorization")
    # The unchanged parent rejects extra keys. Project only its original six
    # fields; do not weaken that guard or disguise actor score as core score.
    return [{name:row[name] for name in PARENT_FACTOR_KEYS} for row in factors]


def build_dynamic(form, factors, means, latents, targets, weights, service_costs, cost_weight=0.0):
    """One four-particle objective, with shared model parameters at both endpoints.

    The parent form already retains terminal text derivatives, global core
    scores and raw-media scores. Its historical `kernel_score` field remains
    the core factor here; the actor is added explicitly, never hidden in it.
    The optional service term is a separate declared objective component. It
    is not a nonlinear recursive NDU estimator or a physical-clock gradient.
    """
    require(len(factors)==len(service_costs)==4 and math.isfinite(cost_weight) and cost_weight>=0,
            "Four complete paths and a fixed nonnegative service weight required")
    require(all(math.isfinite(v) and v>=0 for v in service_costs), "Invalid actual charged service cost")
    actor=torch.stack([row["actor_score"] for row in factors])
    core=torch.stack([row["kernel_score"] for row in factors])
    prefix=actor+core
    coefficients=actor.new_tensor(form.coefficients)
    media_cv,receipt=build(form,parent_factors(factors),means,latents,targets,weights)
    baseline=actor.new_tensor(receipt["leave_one_out_core_baselines"])
    raw_actor=(coefficients*actor).sum()
    cv_actor=((coefficients-baseline)*actor).sum()
    raw=form.objective+(raw_actor-raw_actor.detach())
    cv=media_cv+(cv_actor-cv_actor.detach())
    # Costs are realized before final emission and may affect future policy
    # through the budget. They therefore use the full prefix, not media scores.
    costs=actor.new_tensor(service_costs)
    cost_mean=costs.mean()
    cost_coefficients=costs/4
    cost_baselines=torch.stack([(costs.sum()-costs[i])/12 for i in range(4)])
    raw_cost=(cost_coefficients*prefix).sum()
    cv_cost=((cost_coefficients-cost_baselines)*prefix).sum()
    raw_service=cost_mean+(raw_cost-raw_cost.detach())
    cv_service=cost_mean+(cv_cost-cv_cost.detach())
    if cost_weight:
        raw=raw+cost_weight*raw_service
        cv=cv+cost_weight*cv_service
    require(bool(torch.isfinite(raw)) and bool(torch.isfinite(cv))
            and float(raw.detach()).hex()==float(cv.detach()).hex(), "Dynamic raw/CV primal changed")
    if not cost_weight:
        require(float(raw.detach()).hex()==form.risk.hex(), "The registered proper risk changed")
    return raw,cv,{"risk_hex":form.risk.hex(),"objective_hex":float(raw.detach()).hex(),
                   "actor_score_hex":[float(v.detach()).hex() for v in actor],
                   "core_score_hex":[float(v.detach()).hex() for v in core],
                   "actor_coefficients":coefficients.tolist(),
                   "whole_path_leave_own_out_baselines":baseline.tolist(),
                   "media_CV":receipt,"actual_mean_service_cost":float(cost_mean),"service_cost_weight":cost_weight,
                   "cost_prefix_coefficients":cost_coefficients.tolist(),"cost_leave_own_out_baselines":cost_baselines.tolist(),
                   "actor_state_transport_detached":False,"stochastic_STOP_score_included":True,
                   "critic_called_or_fitted":False,"recursive_NDU_gradient_claimed":False,
                   "first_order_ideal_law_only":True}
