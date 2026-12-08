"""Complete conditional-law diagnostics and actual four-file output bundles.

The first four of 32 independent latent particles produce actual canonical
deliveries. Exact text-law Rao-Blackwellization integrates only the text draw,
not the latent prior. Source-block inference is performed after all endpoints.
"""

import math
from pathlib import Path
import time

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity, oracle_text_laws, source, tensor_task
from .contract import digest
from .kernel_control_variate_v4 import registered_emission_particle
from .kernel_score_torch_v4 import text_rb_terms
from .model import CLASSES, SHAPES, tensor_digest
from .observable_codec_v3 import write_observation
from .observable_likelihood_torch_v3 import observation_log_mass_tensor
from .probability_diagnostics_v4 import particle_pair_calibration
from .proper_fitting_plan_v4 import COORDINATES, DELIVERY_DRAWS, EVALUATION_PARTICLES, development_case, identity
from .proper_fitting_worker_v4 import sha, validate_model, write_json


PROFILE = "hepta.conditional-law-complete-evaluation.v4"


def evaluate_case(model, source_id, subset, directory, *, qualification=False):
    started, cpu = time.perf_counter(), time.process_time()
    case = development_case(source_id, subset, qualification=qualification)
    before = validate_model(model)
    root = Path(directory); root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {"profile": PROFILE, "case": case, "case_id": identity(case),
        "model_execution_sha256": digest(before), "qualification": qualification,
        "nested_likelihood_particles": list(EVALUATION_PARTICLES), "actual_delivery_draws": DELIVERY_DRAWS})
    observation, source_receipt = source(source_id, case["namespace"])
    public, _ = tensor_task(observation, subset)
    write_json(root / "SOURCE.json", source_receipt)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **observation)
    logs, probabilities, text_logs, draws, receipts, deliveries = [], [], [], [], [], []
    per_modality = {name: [] for name in (*SHAPES, "text")}
    with torch.no_grad():
        for index, seed in enumerate(case["core_seeds"]):
            generator = torch.Generator(device="cpu").manual_seed(seed)
            state = model.encode(public); transitions = []
            for action in case["schedule"]:
                state, auxiliary = model.advance(state, action, public, core_generator=generator)
                transitions.append(auxiliary["sampled_receipt"])
            raw = model.outputs(state)
            full_mass, terms = observation_log_mass_tensor(raw, observation)
            logs.append(full_mass)
            log_law = tuple(logits.log_softmax(-1)[0] for logits in raw["text"])
            law = tuple(value.exp() for value in log_law)
            text_logs.append(log_law)
            probabilities.append(law)
            for name, mass in terms.items():
                per_modality[name].append(float(mass))
            particle = {"index": index, "core_seed": seed, "terminal_state_sha256": tensor_digest(state.tensors()),
                "final_core_rng_sha256": tensor_digest(generator.get_state()), "transitions": transitions,
                "complete_H_log_mass": None,
                "complete_H_log_mass_status": "not_computed_in_the_forward_only_no_grad_profile"}
            if index < DELIVERY_DRAWS:
                emission = torch.Generator(device="cpu").manual_seed(case["emission_seeds"][index])
                actual = registered_emission_particle(raw, emission)
                recovered, hashes = write_observation(actual["observation"], root / f"DRAW-{index:02d}")
                if array_identity(recovered) != array_identity(actual["observation"]):
                    raise ArithmeticError("Actual canonical codec readback differs")
                draws.append(recovered)
                particle.update(emission_seed=case["emission_seeds"][index],
                    final_emission_rng_sha256=tensor_digest(emission.get_state()),
                    raw_latents_sha256=tensor_digest(actual["raw_latents"]), observation_sha256=array_identity(recovered))
                media_mse, known = {}, {}
                for name in SHAPES:
                    scale = 32767. if name == "audio" else 255.
                    media_mse[name] = float(np.square((recovered[name].astype(np.float64) - observation[name]) / scale).mean())
                    mask = public[name + "_mask"][0].numpy() != 0.
                    known[name] = {"public_known_coordinates": int(mask.sum()),
                        "known_integer_mismatches": int((recovered[name][mask] != observation[name][mask]).sum())}
                deliveries.append({"index": index, "files": hashes, "directory": f"DRAW-{index:02d}",
                    "media_MSE": media_mse, "text_correct": [bool(a == b) for a, b in zip(recovered["text"], observation["text"], strict=True)],
                    "known_coordinate_diagnostics": known})
            receipts.append(particle)
        log_tensor = torch.stack(logs)
        bounds = {str(k): float((torch.logsumexp(log_tensor[:k], 0) - math.log(k)) / COORDINATES)
                  for k in EVALUATION_PARTICLES}
        kernel = text_rb_terms(draws, probabilities[:DELIVERY_DRAWS], observation)
    if validate_model(model) != before:
        raise ValueError("Read-only evaluation changed model/execution state")
    arrays = {"joint_log_mass": log_tensor.numpy(),
              **{f"modality_log_mass_{name}": np.asarray(values) for name, values in per_modality.items()},
              **{f"text_head_{head}": np.stack([p[head].numpy() for p in probabilities]) for head in range(2)},
              **{f"text_log_head_{head}": np.stack([p[head].numpy() for p in text_logs]) for head in range(2)},
              "kernel_targets": kernel["target_expectations"].numpy(),
              "kernel_pairs": kernel["offdiagonal_pair_expectations"].numpy()}
    with (root / "PARTICLES.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    oracle = oracle_text_laws(observation, subset)
    text = {}
    for head, (name, classes) in enumerate(zip(("shape", "tone"), CLASSES, strict=True)):
        law = arrays[f"text_head_{head}"]
        label = int(observation["text"][head]); target = np.zeros(classes); target[label] = 1.
        calibration = None
        if oracle[name] is not None:
            prior = np.zeros(classes); prior[:4] = oracle[name]
            calibration = particle_pair_calibration(law, prior)
        text[name] = {"unbiased_Brier": particle_pair_calibration(law, target),
            "known_conditional_law": oracle[name], "known_law_calibration": calibration,
            "outside_four_task_classes_mass": float(law[:, 4:].sum(1).mean()),
            "finite_particle_log_score_by_K": {str(k): float(torch.logsumexp(
                torch.from_numpy(arrays[f"text_log_head_{head}"][:k, label]), 0) - math.log(k)) for k in EVALUATION_PARTICLES},
            "finite_particle_log_is_not_exact_or_strictly_proper_marginal_score": True}
    result = {"schema": PROFILE, "case": case, "case_id": identity(case),
        "model_execution_sha256": digest(before), "public_sha256": tensor_digest(public),
        "target_sha256": array_identity(observation), "particles": receipts,
        "particle_arrays": {"path": "PARTICLES.npz", "bytes": (root / "PARTICLES.npz").stat().st_size,
                            "sha256": sha(root / "PARTICLES.npz")},
        "joint_kernel_U_statistic_K4": float(kernel["objective"]),
        "normalized_joint_log_mean_emission": bounds, "text": text, "deliveries": deliveries,
        "actual_latent_particle_paths": len(receipts), "actual_bundles": len(deliveries),
        "actual_generation_media_files": 4 * len(deliveries), "source_block_is_one_underlying_source": True,
        "negative_unbiased_calibration_estimates_retained": True,
        "no_pointwise_nested_monotonicity_or_exact_marginal_likelihood_claim": True,
        "formal_training_or_hardware_NDU_control_claimed": False,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_receipt": time.perf_counter() - started}
    write_json(root / "RESULT.json", result)
    return result
