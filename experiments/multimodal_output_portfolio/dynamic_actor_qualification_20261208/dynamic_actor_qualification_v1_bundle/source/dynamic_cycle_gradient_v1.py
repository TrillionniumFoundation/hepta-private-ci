"""A separate, predeclared same-root actor control-variate postprocessor.

Consumes the complete verified original root sequence, including rejections.
It never changes the root sampler, does not make a model call and cannot
certify its own input provenance. The caller must verify original root files.
"""

import math
import re

import torch


PROFILE = "hepta.proper-pair.dynamic-actor-centered-cycle-gradient.v1"
PARAMETERS = ("actor.2.weight", "actor.2.bias")
BASELINE = 2.0 / 3.0


def require(value, message):
    if not value:
        raise ValueError(message)


def centered_cycle_gradient(rows, *, max_roots, horizon, hidden_width):
    """Return -sum((X-b)S) on the already completed stopped root sequence.

    With fresh complete roots and b constant, its ideal expectation is the
    same finite-Phi_N gradient as the original accepted-root/whole-zero rule.
    Here a no-success cap generally has a NONZERO gradient; it is not an
    implementation replacement for that original whole-zero convention.
    """
    require(type(max_roots) is int and 1 <= max_roots <= 8
            and type(horizon) is int and 1 <= horizon <= 8
            and type(hidden_width) is int and hidden_width > 0,
            "Expected the declared bounded native qualification geometry")
    require(type(rows) is list and 1 <= len(rows) <= max_roots,
            "All completed original roots must be supplied")
    shapes = {"actor.2.weight": (7, hidden_width), "actor.2.bias": (7,)}
    seen = set()
    for index, row in enumerate(rows):
        require(row["attempt"] == index and type(row["accepted"]) is bool
                and (not row["accepted"] or index == len(rows)-1)
                and type(row["X"]) is float and math.isfinite(row["X"]) and .5 <= row["X"] <= 1.,
                "Changed root order, canonical probability or first-success stopping law")
        identity = row["pair_result_sha256"]
        require(type(identity) is str and re.fullmatch(r"[0-9a-f]{64}", identity)
                and identity not in seen, "Missing or repeated complete original pair identity")
        seen.add(identity)
        require(tuple(row["score"]) == PARAMETERS, "Changed actor score parameter order")
        for name, score in row["score"].items():
            require(torch.is_tensor(score) and tuple(score.shape) == shapes[name]
                    and score.dtype == torch.float64 and score.device.type == "cpu"
                    and not score.requires_grad and bool(torch.isfinite(score).all()),
                    "Expected original detached, finite CPU-float64 last-layer scores")
        norm_square = math.fsum(float(score.square().sum()) for score in row["score"].values())
        bound = (2*horizon)**2 * 2*(hidden_width+1)
        require(norm_square <= bound * (1+1024*torch.finfo(torch.float64).eps),
                "Complete joint score exceeds its deterministic last-layer norm bound")
    accepted = rows[-1]["accepted"]
    require(accepted or len(rows) == max_roots,
            "An incomplete or failed prefix is not a mathematical no-success cap")
    success, cycle, correction = {}, {}, {}
    errors, tolerances = {}, {}
    with torch.no_grad():
        for name in PARAMETERS:
            scores = [row["score"][name] for row in rows]
            success[name] = -scores[-1] if accepted else torch.zeros_like(scores[-1])
            cycle[name] = -torch.stack([(row["X"]-BASELINE)*score
                for row, score in zip(rows, scores, strict=True)]).sum(0)
            correction[name] = torch.stack([(int(row["accepted"])-row["X"]+BASELINE)*score
                for row, score in zip(rows, scores, strict=True)]).sum(0)
            tolerance = 128*torch.finfo(torch.float64).eps*(1+torch.stack([s.abs() for s in scores]).sum(0))
            error = (cycle[name]-success[name]-correction[name]).abs()
            require(bool((error <= tolerance).all()), "Declared coin/score correction identity failed")
            require(bool(torch.isfinite(cycle[name]).all()), "Nonfinite centered-cycle gradient")
            errors[name], tolerances[name] = float(error.max()), float(tolerance.max())
    return {"profile": PROFILE, "baseline": BASELINE, "gradient": cycle,
        "original_success_gradient": success, "zero_mean_correction": correction,
        "pair_result_sha256": [row["pair_result_sha256"] for row in rows],
        "completed_original_roots": len(rows), "original_sampler_had_success": accepted,
        "no_success_cap_does_not_imply_zero_cycle_gradient": True,
        "cap_target": "gradient_sum_n_1_to_N_of_(1-q)^n/n",
        "coordinate_identity_max_errors": errors, "coordinate_identity_max_tolerances": tolerances,
        "sampler_and_root_population_changed": False,
        "same_root_estimators_are_correlated_not_independent_replicates": True,
        "ideal_complete_root_independence_and_conditional_zero_mean_scores_required": True,
        "universal_variance_reduction_or_native_training_benefit_claimed": False,
        "new_model_calls": 0, "new_generator_particles": 0, "optimizer_updates": 0}
