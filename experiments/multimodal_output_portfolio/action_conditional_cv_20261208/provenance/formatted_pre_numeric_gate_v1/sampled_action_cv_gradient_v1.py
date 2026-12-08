"""Finite-action identities on actual neural logits, with full raw derivatives.

These enumerate one categorical law at a fixed initial public state. They do
not claim to differentiate an entire codec episode or demonstrate training
benefit. No model/critic optimizer, random draw, or new delivery is performed.
"""

import math

import torch

from .budget_v3 import ACTIONS
from .model import tensor_digest
from .model_v3 import ControlContext
from .sampled_action_cv_critic_v1 import ActionValueCritic
from .sampled_action_cv_loss_v1 import action_delta
from .sampled_action_cv_plan_v1 import FINITE_ACTION_COEFFICIENTS, GRADIENT_TOLERANCE
from .sampled_action_cv_update_v1 import same_gradients
from .sampled_training_checkpoint_v3 import save_torch
from .sampled_training_update_v3 import gradient_norm


FORMS = (
    "reference",
    "correct_cv",
    "zero_mean_correction",
    "wrong_omit_exact_sum",
    "wrong_detach_actor_features",
)


def probe_critic():
    result = ActionValueCritic()
    with torch.no_grad():
        values = torch.arange(result.weight.numel(), dtype=torch.float64).reshape_as(
            result.weight
        )
        result.weight.copy_(((values % 17) - 8.0) / 1000.0)
        result.bias.copy_(torch.arange(1, len(ACTIONS) + 1, dtype=torch.float64) / 20.0)
    result.eval()
    for parameter in result.parameters():
        parameter.requires_grad_(False)
    return result


def _difference(left, right):
    values = []
    none_mismatch = 0
    for a, b in zip(left, right, strict=True):
        if a is None and b is None:
            continue
        if a is None:
            none_mismatch += 1
            values.append(-b)
        elif b is None:
            none_mismatch += 1
            values.append(a)
        else:
            values.append(a - b)
    return {
        "max_absolute": max(
            (float(value.abs().max()) for value in values), default=0.0
        ),
        "l2": gradient_norm(values),
        "None_mismatches": none_mismatch,
    }


def finite_action_check(model, public, record, *, case, output):
    before_model = tensor_digest(model.state_dict())
    before_rng = tensor_digest(torch.get_rng_state())
    before_gradients = tensor_digest(
        {name: p.grad for name, p in model.named_parameters()}
    )
    if not record["actions"]:
        raise ValueError("A real initial action record is required")
    state = model.encode(public)
    first = record["actions"][0]
    if tensor_digest(state.tensors()) != first["before_state_sha256"]:
        raise ValueError(
            "Neural finite-law probe is not the original initial public state"
        )
    control = ControlContext(**first["control"])
    legal = torch.tensor([first["legal_mask"]], dtype=torch.bool)
    features = model.features(state, control)
    logits = model.actor(features)
    logp = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
    if (
        not first["stochastic_draw"]
        or not first["policy_head_executed"]
        or logp.exp()[0].detach().tolist() != first["joint_action_probabilities"]
        or not bool(torch.isfinite(logp[legal]).all())
        or not bool((logp[legal].exp() > 0).all())
        or features.grad_fn is None
    ):
        raise ValueError(
            "Fixed qualification context did not expose the declared live categorical law"
        )
    baseline = float(record["learning_baseline_receipt"]["mean"])
    predictor = probe_critic()
    with torch.no_grad():
        c = predictor(features, baseline).detach().clone()
    coefficients = logits.new_tensor(FINITE_ACTION_COEFFICIENTS)
    selected = [index for index in range(len(ACTIONS)) if bool(legal[0, index])]
    weights = logp.exp()[0, selected]
    correction_terms, corrected_terms, omitted_terms = [], [], []
    for index in selected:
        delta = action_delta(logp, legal, index, c)
        zero_forward = delta - delta.detach()
        correction_terms.append(zero_forward)
        corrected_terms.append(coefficients[index] * logp[0, index] + zero_forward)
        omitted_terms.append((coefficients[index] - c[0, index]) * logp[0, index])
    # The two wrong laws are deliberately retained negative controls. They
    # never replace a training estimator, endpoint, probability or seed.
    detached_logits = model.actor(features.detach())
    detached_logp = detached_logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
    if tensor_digest(detached_logits.detach()) != tensor_digest(logits.detach()):
        raise ValueError("The detach negative control changed its forward logits")
    detached_terms = []
    for index in selected:
        delta = action_delta(detached_logp, legal, index, c)
        detached_terms.append(
            coefficients[index] * detached_logp[0, index] + (delta - delta.detach())
        )
    scalars = {
        "reference": (weights * coefficients[selected]).sum(),
        "correct_cv": (weights.detach() * torch.stack(corrected_terms)).sum(),
        "zero_mean_correction": (
            weights.detach() * torch.stack(correction_terms)
        ).sum(),
        "wrong_omit_exact_sum": (weights.detach() * torch.stack(omitted_terms)).sum(),
        "wrong_detach_actor_features": (
            detached_logp.exp()[0, selected].detach() * torch.stack(detached_terms)
        ).sum(),
    }
    named = list(model.named_parameters())
    active = [(name, parameter) for name, parameter in named if parameter.requires_grad]
    targets = [p for _, p in active] + [features, logits]
    raw = {}
    for form in FORMS:
        values = torch.autograd.grad(
            scalars[form], targets, retain_graph=True, allow_unused=True
        )
        if any(
            value is not None and not bool(torch.isfinite(value).all())
            for value in values
        ):
            raise ValueError("A finite-law diagnostic gradient is nonfinite")
        active_gradients = {
            name: None if value is None else value.detach().clone()
            for (name, _), value in zip(active, values[:-2], strict=True)
        }
        raw[form] = {
            "parameters": {name: active_gradients.get(name) for name, _ in named},
            "features": None if values[-2] is None else values[-2].detach().clone(),
            "logits": None if values[-1] is None else values[-1].detach().clone(),
        }
    reference = [raw["reference"]["parameters"][name] for name, _ in named]
    corrected = [raw["correct_cv"]["parameters"][name] for name, _ in named]
    extra_reference = [raw["reference"]["features"], raw["reference"]["logits"]]
    extra_corrected = [raw["correct_cv"]["features"], raw["correct_cv"]["logits"]]
    correct_equal = same_gradients(
        reference + extra_reference, corrected + extra_corrected
    )
    zero_values = [
        *raw["zero_mean_correction"]["parameters"].values(),
        raw["zero_mean_correction"]["features"],
        raw["zero_mean_correction"]["logits"],
    ]
    zero_maximum = max(
        (float(value.abs().max()) for value in zero_values if value is not None),
        default=0.0,
    )
    if not correct_equal or zero_maximum > GRADIENT_TOLERANCE["absolute"]:
        raise ValueError("Exact finite-action conditional CV identity failed")
    p = logp.exp().detach()[0]
    mean = (p * coefficients).sum()
    analytic_reference = (p * (coefficients - mean)).reshape(1, -1)
    analytic_reference[~legal] = 0.0
    analytic_omitted_difference = (-p * (c[0] - (p * c[0]).sum())).reshape(1, -1)
    analytic_omitted_difference[~legal] = 0.0
    observed_omitted_difference = (
        raw["wrong_omit_exact_sum"]["logits"] - raw["reference"]["logits"]
    )
    if not torch.allclose(
        raw["reference"]["logits"],
        analytic_reference,
        atol=GRADIENT_TOLERANCE["absolute"],
        rtol=GRADIENT_TOLERANCE["relative"],
    ) or not torch.allclose(
        observed_omitted_difference,
        analytic_omitted_difference,
        atol=GRADIENT_TOLERANCE["absolute"],
        rtol=GRADIENT_TOLERANCE["relative"],
    ):
        raise ValueError(
            "Independent categorical logit derivative or omitted-sum formula failed"
        )
    omitted = [raw["wrong_omit_exact_sum"]["parameters"][name] for name, _ in named]
    detached = [
        raw["wrong_detach_actor_features"]["parameters"][name] for name, _ in named
    ]
    generator_names = [
        name for name, p in named if p.requires_grad and not name.startswith("actor.")
    ]
    generator_reference = [
        raw["reference"]["parameters"][name] for name in generator_names
    ]
    generator_detached = [
        raw["wrong_detach_actor_features"]["parameters"][name]
        for name in generator_names
    ]
    omitted_difference = _difference(omitted, reference)
    generator_difference = _difference(generator_detached, generator_reference)
    omitted_scale = max(
        float(analytic_reference.abs().max()),
        max(
            (float(value.abs().max()) for value in reference if value is not None),
            default=0.0,
        ),
    )
    generator_scale = max(
        (
            float(value.abs().max())
            for value in generator_reference
            if value is not None
        ),
        default=0.0,
    )
    omitted_threshold = (
        GRADIENT_TOLERANCE["absolute"] + GRADIENT_TOLERANCE["relative"] * omitted_scale
    )
    generator_threshold = (
        GRADIENT_TOLERANCE["absolute"]
        + GRADIENT_TOLERANCE["relative"] * generator_scale
    )
    negative = {
        "wrong_omit_exact_sum": {
            **omitted_difference,
            "expected_logit_difference": analytic_omitted_difference.tolist(),
            "observed_logit_difference": observed_omitted_difference.tolist(),
            "expected_logit_max_absolute": float(
                analytic_omitted_difference.abs().max()
            ),
            "reference_scale": omitted_scale,
            "resolution_threshold": omitted_threshold,
            "resolved": max(
                omitted_difference["max_absolute"],
                float(observed_omitted_difference.abs().max()),
            )
            > omitted_threshold,
        },
        "wrong_detach_actor_features": {
            **_difference(detached, reference),
            "generator_difference": generator_difference,
            "reference_generator_l2": gradient_norm(generator_reference),
            "detached_generator_l2": gradient_norm(generator_detached),
            "reference_scale": generator_scale,
            "resolution_threshold": generator_threshold,
            "resolved": generator_difference["max_absolute"] > generator_threshold,
            "None_mismatch_is_preserved": True,
        },
    }
    payload = {
        "schema": "hepta.action-cv-finite-action-full-named-gradients.v1",
        "case": case,
        "model_sha256": before_model,
        "parameter_inventory": {
            name: {
                "shape": list(p.shape),
                "dtype": str(p.dtype),
                "requires_grad": p.requires_grad,
            }
            for name, p in named
        },
        "features": features.detach().clone(),
        "logits": logits.detach().clone(),
        "legal": legal,
        "probabilities": p,
        "log_probabilities": logp.detach().clone(),
        "coefficients": coefficients,
        "frozen_residual_values": c,
        "probe_critic_config": predictor.config,
        "probe_critic_parameters": predictor.state_dict(),
        "baseline": baseline,
        "gradient_forms": raw,
        "analytic_reference_logits": analytic_reference,
        "analytic_omitted_sum_difference_logits": analytic_omitted_difference,
        "tolerance": GRADIENT_TOLERANCE,
    }
    pin = save_torch(output, payload)
    if (
        tensor_digest(model.state_dict()) != before_model
        or tensor_digest(torch.get_rng_state()) != before_rng
        or tensor_digest({name: p.grad for name, p in model.named_parameters()})
        != before_gradients
    ):
        raise ValueError(
            "A read-only finite-law diagnostic changed model, gradients or RNG"
        )
    result = {
        "case_id": case["case_id"],
        "model_id": case["model_id"],
        "raw_file": str(output),
        "raw_file_sha256": pin,
        "raw_tensor_tree_sha256": tensor_digest(payload),
        "forms": list(FORMS),
        "all_named_parameters": len(named),
        "model_parameter_elements": sum(p.numel() for _, p in named),
        "retained_gradient_tensor_elements": sum(
            value.numel()
            for form in raw.values()
            for value in [
                *form["parameters"].values(),
                form["features"],
                form["logits"],
            ]
            if value is not None
        ),
        "correct_named_features_logits_identity": correct_equal,
        "correct_difference": _difference(
            corrected + extra_corrected, reference + extra_reference
        ),
        "zero_mean_correction_max_absolute": zero_maximum,
        "reference_logit_oracle_max_absolute": float(
            (raw["reference"]["logits"] - analytic_reference).abs().max()
        ),
        "negative_controls": negative,
        "all_zero_or_unresolved_cases_retained": True,
        "model_gradients_RNG_unchanged": True,
        "actual_requests_added": 0,
        "optimizer_updates": 0,
        "scope": "fixed initial live neural categorical law; not the complete codec objective gradient",
    }
    if any(
        not math.isfinite(value)
        for value in (
            result["zero_mean_correction_max_absolute"],
            result["reference_logit_oracle_max_absolute"],
        )
    ):
        raise ValueError("Nonfinite finite-law receipt")
    return result
