"""Four independent original-law paths selected before observing their outputs."""

import torch

from admission import require


def select(items):
    require(len(items) == 4, "Proper joint risk needs four independent original-law roots")
    selected, factors = [], []
    for item in items:
        leaf = next(leaf for leaf in item["leaves"] if leaf["address"] == (0, 0, 0))
        edges = [next(row for row in item["edge_scores"] if row["subtree"] == (0,) * depth) for depth in (1, 2, 3)]
        require(len({row["edge_id"] for row in edges}) == 3, "A selected path edge was omitted or duplicated")
        factors.append({"kernel_score": torch.stack([row["log_factor"] for row in edges]).sum(),
                        "media_score": leaf["media_score"],
                        "full_emission_score": leaf["text_score"] + leaf["media_score"],
                        "head_probabilities": leaf["head_probabilities"], "head_logits": leaf["head_logits"],
                        "sampled_text": tuple(int(v) for v in leaf["observation"]["text"])})
        selected.append(leaf)
    return selected, factors


def forms(experiment, items, targets, weights, sampled):
    selected, factors = select(items)
    risk_forms, receipt = experiment.forms([leaf["observation"] for leaf in selected], factors, targets, weights, sampled)
    joint = risk_forms["joint", "target_text_rb"]
    cv, cv_receipt = experiment.build_cv(joint, factors, [leaf["means"] for leaf in selected],
                                        [leaf["latents"] for leaf in selected], targets, weights)
    require(float(cv.detach()).hex() == float(joint.risk).hex(), "Risk CV changed its actual reported primal")
    return {"selected": selected, "factors": factors, "forms": risk_forms, "joint": joint,
            "cv_objective": cv, "cv_receipt": cv_receipt, "receipt": receipt}


def combined(ndu_forms, bridge, arm, multiplier, cap):
    require(arm in ("raw_ndu", "cv_ndu", "cv_fixed_risk", "cv_dual_risk"), "Unknown training arm")
    require(0 <= multiplier <= 10 and multiplier == float(multiplier), "Invalid detached dual multiplier")
    ndu = ndu_forms["raw" if arm == "raw_ndu" else "whole_tree_gaussian_cv"]
    # A Python float is fixed during this primal step; no gradient through the dual update.
    objective = ndu + multiplier * (bridge["cv_objective"] - cap)
    require(objective.ndim == 0 and bool(torch.isfinite(objective)), "Invalid combined scalar surrogate")
    return objective


def next_multiplier(arm, previous, risk, p):
    require(0 <= previous <= p["dual_max"] and isinstance(risk, float), "Invalid dual state")
    if arm == "cv_dual_risk":
        return min(p["dual_max"], max(0.0, previous + p["dual_rate"] * (risk - p["risk_cap"])))
    return 1.0 if arm == "cv_fixed_risk" else 0.0
