"""Focused qualification helpers; called by a separately sealed outer protocol.

These helpers do not admit an execution environment or ancestor on their own.
The outer runner verifies those pins before calling them. No optimizer, formal
TRAIN/TEST, learned policy, learned critic or harmonic multiplier is used here.
"""

import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

import harmonic_q_gradient_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import EMISSION_SIGMA
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import validate_model


PROFILE = "hepta.harmonic-real-generator.reciprocal-gradient-qualification.v1"
CASES = ((0, 9, ("shared",)), (1, 15, ("shared", "shared", "shared")))
TEXT_ATOL, TEXT_RTOL = 3e-14, 3e-11
CV_ATOL = 3e-10


def _failure(root, exc):
    q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(exc).__name__,
        "message": str(exc), "traceback": traceback.format_exc(), "optimizer_updates": 0,
        "formal_TRAIN_or_TEST_consumed": False, "partial_population_admissible": False,
        "drop_resample_or_automatic_retry": False})


def _text_oracles():
    _, base, _ = q.qualification_case(0, 9)
    rows, rejected_alternatives = [], []
    for labels in ((0, 0), (62, 16)):
        target = {name: value.copy() for name, value in base.items()}
        target["text"] = np.array(labels, dtype=np.int64)
        for different_media in (False, True):
            observation = {name: value.copy() for name, value in target.items()}
            if different_media:
                for name in ("image", "video"):
                    observation[name] = 255 - observation[name]
                observation["audio"] = -observation["audio"]
            for concentrated in (False, True):
                logits = [torch.zeros(count, dtype=torch.float64) for count in q.CLASSES]
                if concentrated:
                    for values, label in zip(logits, labels, strict=True):
                        values[label] = 8.
                logits = [values.requires_grad_() for values in logits]
                laws = [values.softmax(-1) for values in logits]
                distance = torch.tensor(q.continuous_squared_distance(observation, target), dtype=torch.float64)
                actual, groups = q.reciprocal_text_rb(distance, laws, list(labels))
                oracle = q.full_text_enumeration_oracle(observation, laws, target)
                first = torch.autograd.grad(actual, logits, retain_graph=True)
                second = torch.autograd.grad(oracle, logits)
                q.require(torch.allclose(actual, oracle, atol=TEXT_ATOL, rtol=TEXT_RTOL)
                          and all(torch.allclose(a, b, atol=TEXT_ATOL, rtol=TEXT_RTOL)
                                  for a, b in zip(first, second, strict=True)),
                          "Full 1071-law value or an original logit derivative differs")
                rows.append({"target_text": list(labels), "different_media": different_media,
                    "concentrated": concentrated, "actual": float(actual.detach()),
                    "oracle": float(oracle.detach()), "actual_logit_gradients": [g.tolist() for g in first],
                    "oracle_logit_gradients": [g.tolist() for g in second],
                    "maximum_gradient_error": max(float((a - b).abs().max())
                        for a, b in zip(first, second, strict=True))})
                if labels == (0, 0) and not different_media and not concentrated:
                    truncated = sum(laws[0][i] * laws[1][j] /
                        (1 + q.kernel(dict(observation, text=np.array([i, j], dtype=np.int64)), target))
                        for i in range(4) for j in range(4))
                    reversed_order = (1 + (groups["group_weights"] *
                        (groups["group_reciprocals"].reciprocal() - 1)).sum()).reciprocal()
                    for name, wrong in (("truncate_to_16_without_rest_mass", truncated),
                                        ("reciprocal_after_kernel_expectation", reversed_order)):
                        error = abs(float((actual - wrong).detach()))
                        q.require(error > 1e-7, "The declared wrong-law negative control was not separated")
                        rejected_alternatives.append({"name": name, "absolute_difference": error})
    rare, rare_logits = [], []
    for count in q.CLASSES:
        logits = torch.full((count,), -50., dtype=torch.float64)
        logits[0] = 0.; logits.requires_grad_()
        probability = logits.log_softmax(-1).exp()
        q.require(probability[0].item() == 1. and bool((probability[1:] > 0).all()),
                  "Rare support fixture must expose the 1-minus-p cancellation")
        rare.append(probability); rare_logits.append(logits)
    rare_value, groups = q.reciprocal_text_rb(torch.tensor(0., dtype=torch.float64), rare, [0, 0])
    expected = [rare[1][1:].sum().item(), rare[0][1:].sum().item()]
    q.require(groups["group_weights"][1].item() == expected[0]
              and groups["group_weights"][2].item() == expected[1]
              and groups["group_weights"][3].item() > 0,
              "A rounded target probability erased off-target probability")
    rare_target = dict(base, text=np.array([0, 0], dtype=np.int64))
    rare_oracle = q.full_text_enumeration_oracle(rare_target, rare, rare_target)
    rare_first = torch.autograd.grad(rare_value, rare_logits, retain_graph=True)
    rare_second = torch.autograd.grad(rare_oracle, rare_logits)
    q.require(all(bool((a[1:] != 0).all()) and torch.allclose(a[1:], b[1:], atol=0., rtol=1e-9)
                  for a, b in zip(rare_first, rare_second, strict=True)),
              "Tiny off-target logit gradients vanished or differ relatively")
    return {"cases": rows, "negative_controls": rejected_alternatives,
        "all_80_original_logit_derivatives_checked_per_case": True,
        "rare_off_target_group_weights": groups["group_weights"].tolist(),
        "rare_off_target_gradient_atol": 0., "rare_off_target_gradient_rtol": 1e-9,
        "rare_logit_gradients": [g.tolist() for g in rare_first],
        "rare_oracle_logit_gradients": [g.tolist() for g in rare_second],
        "rare_dominant_logit_cancellation_not_claimed_roundoff_certified": True,
        "value_and_gradient_atol": TEXT_ATOL, "value_and_gradient_rtol": TEXT_RTOL}


def _cv_integral():
    """Exact 256-cell canonical score plus Gaussian-quadrature smooth CV.

    Only one image coordinate varies in this reduced reference. The complete
    multidimensional registered law is exercised separately by real ancestors.
    Canonical cell probabilities are differentiated, never fixed-PRNG paths.
    """
    laws = [torch.nn.functional.one_hot(torch.tensor(0), count).double() for count in q.CLASSES]
    coordinates = math.prod(q.SHAPES["image"])
    boundaries = [-math.inf] + [math.log((j + .5) / (254.5 - j)) for j in range(255)] + [math.inf]
    phi = lambda x: 0. if math.isinf(x) else math.exp(-.5 * x * x) / math.sqrt(2 * math.pi)
    rows = []
    for mean, target_integer in ((-.7, 79), (.35, 181)):
        target = target_integer / 255.
        rewards = [1 / (1 + math.fsum(math.exp(-((level / 255. - target) ** 2) / (coordinates * 2 * h * h))
                    for h in q.BANDWIDTHS) / len(q.BANDWIDTHS)) for level in range(256)]
        exact = math.fsum(rewards[j] * (phi((boundaries[j] - mean) / EMISSION_SIGMA)
                    - phi((boundaries[j + 1] - mean) / EMISSION_SIGMA)) / EMISSION_SIGMA
                    for j in range(256))
        resolutions = []
        for order in (32, 64):
            nodes, weights = np.polynomial.hermite.hermgauss(order)
            corrections, canonical_quadrature = [], []
            for node, weight in zip(nodes, weights / math.sqrt(math.pi), strict=True):
                mu = torch.tensor(mean, dtype=torch.float64, requires_grad=True)
                latent = torch.tensor(mean + EMISSION_SIGMA * math.sqrt(2.) * float(node), dtype=torch.float64)
                fixed = latent.sigmoid()
                linked = (mu + (latent - mu).detach()).sigmoid()
                integer = int(np.rint(float(fixed) * 255.))
                c, _ = q.reciprocal_text_rb(torch.tensor((integer / 255. - target) ** 2 / coordinates,
                    dtype=torch.float64), laws, [0, 0])
                p, _ = q.reciprocal_text_rb((fixed - target).square() / coordinates, laws, [0, 0])
                linked_p, _ = q.reciprocal_text_rb((linked - target).square() / coordinates, laws, [0, 0])
                logp = -.5 * ((latent - mu) / EMISSION_SIGMA).square() - math.log(EMISSION_SIGMA * math.sqrt(2 * math.pi))
                surrogate = q.reciprocal_surrogate(c, p, linked_p, mu.new_zeros(()), logp)
                derivative = float(torch.autograd.grad(surrogate, mu)[0])
                canonical_score = float(c) * float(latent - mean) / EMISSION_SIGMA ** 2
                corrections.append(float(weight) * (derivative - canonical_score))
                canonical_quadrature.append(float(weight) * canonical_score)
            correction = math.fsum(corrections)
            q.require(abs(correction) < CV_ATOL, "The same-raw proxy changes the expected q gradient")
            resolutions.append({"hermite_order": order, "smooth_CV_correction": correction,
                "exact_canonical_plus_CV": exact + correction,
                "canonical_GH_score_not_used_as_reference": math.fsum(canonical_quadrature)})
        q.require(abs(resolutions[0]["smooth_CV_correction"] - resolutions[1]["smooth_CV_correction"]) < CV_ATOL,
                  "The declared quadrature resolutions disagree")
        rows.append({"mean": mean, "sigma": EMISSION_SIGMA, "target_integer": target_integer,
            "exact_all_256_cell_gradient": exact, "resolutions": resolutions})
    return {"cases": rows, "absolute_tolerance": CV_ATOL, "active_image_coordinates": 1,
        "original_image_distance_denominator": coordinates,
        "canonical_score_integrated_analytically_over_all_256_cells": True,
        "numerical_quadrature_used_only_for_smooth_CV_identity": True,
        "fixed_PRNG_finite_difference_used": False, "full_generator_qualification_claimed_here": False}


def qualify_components(output):
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "role": "components",
        "text_regular_cases": 8, "rare_support_cases": 1, "original_logits_per_case": 80, "CV_means": 2,
        "CV_Hermite_orders": [32, 64], "optimizer_updates": 0, "actual_generator_particles": 0})
    try:
        receipt = {"profile": PROFILE, "status": "qualified", "text": _text_oracles(), "CV": _cv_integral(),
            "actual_generator_particles": 0, "actual_media_files": 0, "optimizer_updates": 0,
            "formal_TRAIN_or_TEST_consumed": False}
        q.write_json(root / "RESULT.json", receipt)
        return receipt
    except BaseException as exc:
        _failure(root, exc)
        raise


def _target_noninterference(original, changed):
    left, right = original["receipt"], changed["receipt"]
    q.require(left["condition_sha256"] != right["condition_sha256"]
              and left["generation_stream_binding"] == right["generation_stream_binding"]
              and left["generation_stream_sha256"] == right["generation_stream_sha256"],
              "Private target must change the objective identity only")
    a, b = left["particles"][0], right["particles"][0]
    keys = ("stream", "initial_rng", "final_rng", "files", "observation_sha256",
            "transitions", "terminal_state_sha256")
    q.require(all(a[key] == b[key] for key in keys), "Target changed actual generation or a stream")
    directories = [Path(result["result_path"]).parent / "PARTICLE-000" for result in (original, changed)]
    packets = [torch.load(path / "PARTICLE.pt", weights_only=True, map_location="cpu") for path in directories]
    for key in ("terminal_state", "raw_latents", "text_probabilities", "fixed_continuous_media", "pathwise_continuous_media"):
        q.require(q.tensor_digest(packets[0][key]) == q.tensor_digest(packets[1][key]),
                  "Target changed retained raw generation tensors")
    for step in range(a["actual_core_transitions"]):
        for suffix in ("START", "TRACE"):
            values = [torch.load(path / f"STEP-{step:02d}-{suffix}.pt", weights_only=True, map_location="cpu")
                      for path in directories]
            q.require(q.tensor_digest(values[0]) == q.tensor_digest(values[1]), "Target changed a complete core step")
    return {"same_role_draw_index_core_and_emission_seeds": True,
        "all_raw_core_media_and_rng_equal": True, "objective_identity_changed": True,
        "original_X": a["X"], "changed_X": b["X"], "replay_excluded_from_main_D_and_normalizer": True}


def qualify_ancestor(model, ancestor, source_manifest, output):
    """Two fixed D=4 conditions and one target-only D replay per condition.

    The caller retains returned model/public/target/gradient packets if it has
    separately declared NORMALIZER draws. Replays must never enter that sample.
    """
    started = time.perf_counter()
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    before = validate_model(model)
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "ancestor": ancestor,
        "cases": [{"source_id": s, "subset": m, "schedule": list(a)} for s, m, a in CASES],
        "main_D_particles": 8, "target_only_replay_particles": 2,
        "actual_core_transitions": 20, "actual_media_files": 40, "optimizer_updates": 0})
    rows, handles = [], []
    try:
        for index, (source_id, subset, schedule) in enumerate(CASES):
            public, target, case = q.qualification_case(source_id, subset)
            actual = q.estimate_q(model, public, target, schedule, source_manifest=source_manifest,
                role="D", count=4, draw_id=0, output=root / f"CASE-{index}-D")
            changed_target = {name: value.copy() for name, value in target.items()}
            for name in ("image", "video"):
                changed_target[name] = 255 - changed_target[name]
            changed_target["audio"] = -changed_target["audio"]
            changed_target["text"] = (changed_target["text"] + 1) % np.array(q.CLASSES)
            changed = q.estimate_q(model, public, changed_target, schedule, source_manifest=source_manifest,
                role="D", count=1, draw_id=0, output=root / f"CASE-{index}-TARGET-REPLAY")
            contrast = _target_noninterference(actual, changed)
            statistics = {name: {"None": value is None, "elements": 0 if value is None else value.numel(),
                "nonzero": 0 if value is None else int(torch.count_nonzero(value)),
                "l2": None if value is None else float(value.norm())} for name, value in actual["D"].items()}
            q.require(any(row["nonzero"] > 0 for row in statistics.values()), "All generator gradients vanished")
            row = {"case": case, "schedule": list(schedule), "gradient_result_sha256": actual["result_sha256"],
                "replay_result_sha256": changed["result_sha256"], "target_noninterference": contrast,
                "gradient_statistics": statistics}
            q.write_json(root / f"CASE-{index}.json", row); rows.append(row)
            handles.append({"public": public, "target": target, "schedule": list(schedule), "gradient_result": actual})
        q.require(validate_model(model) == before, "Ancestor parameters or execution changed")
        receipt = {"profile": PROFILE, "status": "qualified", "ancestor": ancestor, "cases": rows,
            "main_D_particles": 8, "target_only_replay_particles": 2, "actual_generator_particles": 10,
            "actual_core_transitions": 20, "actual_media_files": 40, "optimizer_updates": 0,
            "model_unchanged": True, "formal_TRAIN_or_TEST_consumed": False,
            "finite_D_does_not_prove_global_unbiasedness_or_second_moments": True,
            "wall_seconds_before_receipt": time.perf_counter() - started}
        q.write_json(root / "RESULT.json", receipt)
        return {"receipt": receipt, "conditions": handles}
    except BaseException as exc:
        _failure(root, exc)
        raise
