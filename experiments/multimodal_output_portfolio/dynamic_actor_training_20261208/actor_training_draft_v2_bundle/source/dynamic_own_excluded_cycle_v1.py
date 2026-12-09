"""Reuse the published other-particle baseline on the original stopped roots.

This postprocessor performs no model call or new sampling. Original per-path
policy scores and canonical kernel terms must first be verified by the caller.
The root sampler, acceptance coins and complete retained population are fixed.
"""

import hashlib
import math
from pathlib import Path

import torch

import dynamic_cycle_gradient_v1 as centered


PROFILE = "hepta.proper-pair.dynamic-actor-own-excluded-cycle-gradient.v1"
CENTERED_SHA = "41f3b5283f02a97f64328079e561d59a9ac6b6eda44f51ef76a33d4e9f4b79e7"


def own_excluded_cycle_gradient(rows, *, max_roots, horizon, hidden_width):
    require = centered.require
    require(hashlib.sha256(Path(centered.__file__).read_bytes()).hexdigest() == CENTERED_SHA,
            "The reviewed stopped-root and centered-cycle validator changed")
    previous = centered.centered_cycle_gradient(rows, max_roots=max_roots,
        horizon=horizon, hidden_width=hidden_width)
    per_root, corrections, inputs = [], [], []
    epsilon = torch.finfo(torch.float64).eps
    with torch.no_grad():
        for row in rows:
            scores = row["particle_scores"]
            target, pair = row["target_kernel_expectations"], row["pair_kernel_expectation"]
            require(type(scores) is list and len(scores) == 2
                    and type(target) is list and len(target) == 2
                    and all(type(x) is float and math.isfinite(x) and 0. <= x <= 1. for x in [*target, pair]),
                    "Expected both independent path scores and the fixed canonical RB kernel terms")
            for particle in scores:
                require(tuple(particle) == centered.PARAMETERS, "Different per-path actor parameter order")
                for name, score in particle.items():
                    require(torch.is_tensor(score) and score.shape == row["score"][name].shape
                            and score.dtype == torch.float64 and score.device.type == "cpu"
                            and not score.requires_grad and bool(torch.isfinite(score).all()),
                            "Invalid original per-path actor score")
                norm_square = math.fsum(float(s.square().sum()) for s in particle.values())
                require(norm_square <= horizon**2 * 2*(hidden_width+1) * (1+1024*epsilon),
                        "Per-path score exceeds the finite-horizon last-layer bound")
            require(all(torch.allclose(scores[0][name]+scores[1][name], row["score"][name],
                        rtol=0, atol=128*horizon*epsilon) for name in centered.PARAMETERS),
                    "Both original per-path scores do not sum to the verified joint score")
            value = (5-target[0]-target[1]+pair)/6
            require(abs(row["X"]-value) <= 32*epsilon,
                    "Provided target/pair terms do not reconstruct the original canonical X")
            raw = {name: ((pair-target[0])*scores[0][name]+(pair-target[1])*scores[1][name])/6
                   for name in centered.PARAMETERS}
            # Each coefficient depends only on the OTHER path and the data.
            # Conditional mean zero follows from the original pair independence.
            correction = {name: ((1-target[1])*scores[0][name]+(1-target[0])*scores[1][name])/6
                          for name in centered.PARAMETERS}
            per_root.append(raw); corrections.append(correction)
            inputs.append({"attempt": row["attempt"], "pair_result_sha256": row["pair_result_sha256"],
                           "target_kernel_expectations": target, "pair_kernel_expectation": pair})
        gradient = {name: -torch.stack([root[name] for root in per_root]).sum(0)
                    for name in centered.PARAMETERS}
        correction = {name: torch.stack([root[name] for root in corrections]).sum(0)
                      for name in centered.PARAMETERS}
        errors, tolerances = {}, {}
        for name in centered.PARAMETERS:
            scale = torch.stack([particle[name].abs() for row in rows for particle in row["particle_scores"]]).sum(0)
            tolerance = 256*epsilon*(1+scale)
            error = (gradient[name]-previous["gradient"][name]-correction[name]).abs()
            require(bool(torch.isfinite(gradient[name]).all()) and bool((error <= tolerance).all()),
                    "Other-particle baseline correction identity failed")
            errors[name], tolerances[name] = float(error.max()), float(tolerance.max())
    return {"profile": PROFILE, "gradient": gradient, "per_root_unbiased_q_gradients": per_root,
        "other_particle_zero_mean_correction": correction, "centered_cycle_result": previous,
        "original_inputs": inputs, "coordinate_identity_max_errors": errors,
        "coordinate_identity_max_tolerances": tolerances,
        "cap_target": previous["cap_target"], "original_root_sampler_unchanged": True,
        "other_particle_baseline_is_existing_published_proper_score_identity": True,
        "only_stopped_cycle_composition_is_the_new_interface": True,
        "cap_without_success_may_have_nonzero_gradient": True,
        "all_same_root_gradients_correlated": True,
        "input_provenance_and_iid_root_law_certified_by_this_helper": False,
        "universal_variance_reduction_or_training_benefit_claimed": False,
        "new_model_calls": 0, "new_generator_particles": 0, "optimizer_updates": 0}
