"""Four actual proper-observable particles under each declared H1/H3 schedule."""

import json
import math
from pathlib import Path
import time

import numpy as np
import torch

from .conditional_mechanism_v4 import (
    array_identity,
    oracle_text_laws,
    source,
    tensor_task,
)
from .contract import digest
from .kernel_control_variate_v4 import registered_emission_particle
from .kernel_score_torch_v4 import text_rb_terms
from .model import CLASSES, SHAPES, tensor_digest
from .observable_codec_v3 import read_observation, write_observation
from .observable_likelihood_torch_v3 import observation_log_mass_tensor
from .probability_diagnostics_v4 import particle_pair_calibration
from .proper_fitting_plan_v4 import COORDINATES
from .proper_fitting_study_v4 import scalar_metrics
from .proper_fitting_worker_v4 import sha, validate_model, write_json
from .temporal_fitting_contract_v2 import (
    relative_file,
    require,
    seal_inventory,
    verify_inventory,
)
from .temporal_fitting_plan_v2 import (
    CORE_STEP_DT,
    LOG_PARTICLE_COUNTS,
    PARTICLES,
    SCHEMA,
    SUBSETS,
    TEST_SOURCE_BLOCKS,
    evaluation_case,
    evaluation_cases,
    identity,
)


PROFILE = SCHEMA + ".four-particle-evaluation"
COHORT_SCHEMA = SCHEMA + ".evaluation-cohort"


def evaluate_case(model, case, directory, *, bindings, qualification=False):
    started, cpu = time.perf_counter(), time.process_time()
    expected = evaluation_case(
        case["source_id"], case["subset"], case["horizon"], qualification=qualification
    )
    require(
        identity(case) == identity(expected),
        "Evaluation case is outside the frozen complete population",
    )
    before = validate_model(model)
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    write_json(
        root / "PLAN.json",
        {
            "schema": PROFILE + ".plan",
            "case": case,
            "case_id": identity(case),
            "bindings": bindings,
            "model_execution_sha256": digest(before),
            "qualification": qualification,
            "latent_particles": PARTICLES,
            "actual_four_modal_bundles": PARTICLES,
            "expected_core_transitions": PARTICLES * case["horizon"],
            "core_step_dt": CORE_STEP_DT,
        },
    )
    observation, source_receipt = source(case["source_id"], case["namespace"])
    public, _ = tensor_task(observation, case["subset"])
    write_json(root / "SOURCE.json", source_receipt)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **observation)
    logs, probabilities, text_logs, draws, receipts, deliveries = [], [], [], [], [], []
    per_modality = {name: [] for name in (*SHAPES, "text")}
    with torch.no_grad():
        for index, (core_seed, emission_seed) in enumerate(
            zip(case["core_seeds"], case["emission_seeds"], strict=True)
        ):
            write_json(
                root / f"STARTED-{index:02d}.json",
                {
                    "index": index,
                    "core_seed": core_seed,
                    "emission_seed": emission_seed,
                    "case_id": identity(case),
                },
            )
            core_rng = torch.Generator(device="cpu").manual_seed(core_seed)
            state = model.encode(public)
            transitions = []
            for step, action in enumerate(case["schedule"], 1):
                state, auxiliary = model.advance(
                    state, action, public, core_generator=core_rng
                )
                receipt = auxiliary["sampled_receipt"]
                require(
                    receipt["sampled_core_executed"] is True
                    and receipt["action"] == "shared"
                    and receipt["core_transition_count"] == step
                    and state.core_transition_count == step,
                    "Actual forward schedule differs from the frozen temporal profile",
                )
                transitions.append(receipt)
            raw = model.outputs(state)
            full_mass, terms = observation_log_mass_tensor(raw, observation)
            logs.append(full_mass)
            log_law = tuple(logits.log_softmax(-1)[0] for logits in raw["text"])
            law = tuple(value.exp() for value in log_law)
            text_logs.append(log_law)
            probabilities.append(law)
            for name, mass in terms.items():
                per_modality[name].append(float(mass))
            emission_rng = torch.Generator(device="cpu").manual_seed(emission_seed)
            actual = registered_emission_particle(raw, emission_rng)
            recovered, hashes = write_observation(
                actual["observation"], root / f"DRAW-{index:02d}"
            )
            require(
                array_identity(recovered) == array_identity(actual["observation"]),
                "Actual codec readback differs from the canonical generated observation",
            )
            draws.append(recovered)
            media_mse, known = {}, {}
            for name in SHAPES:
                scale = 32767.0 if name == "audio" else 255.0
                media_mse[name] = float(
                    np.square(
                        (recovered[name].astype(np.float64) - observation[name]) / scale
                    ).mean()
                )
                mask = public[name + "_mask"][0].numpy() != 0.0
                known[name] = {
                    "public_known_coordinates": int(mask.sum()),
                    "known_integer_mismatches": int(
                        (recovered[name][mask] != observation[name][mask]).sum()
                    ),
                }
            deliveries.append(
                {
                    "index": index,
                    "files": hashes,
                    "directory": f"DRAW-{index:02d}",
                    "media_MSE": media_mse,
                    "text_correct": [
                        bool(a == b)
                        for a, b in zip(
                            recovered["text"], observation["text"], strict=True
                        )
                    ],
                    "known_coordinate_diagnostics": known,
                }
            )
            particle = {
                "index": index,
                "core_seed": core_seed,
                "emission_seed": emission_seed,
                "terminal_state_sha256": tensor_digest(state.tensors()),
                "transitions": transitions,
                "final_core_rng_sha256": tensor_digest(core_rng.get_state()),
                "final_emission_rng_sha256": tensor_digest(emission_rng.get_state()),
                "raw_latents_sha256": tensor_digest(actual["raw_latents"]),
                "observation_sha256": array_identity(recovered),
                "complete_H_log_mass": None,
                "complete_H_log_mass_status": "forward_only_no_grad_profile",
            }
            write_json(root / f"PARTICLE-{index:02d}.json", particle)
            receipts.append(particle)
        log_tensor = torch.stack(logs)
        bounds = {
            str(k): float(
                (torch.logsumexp(log_tensor[:k], 0) - math.log(k)) / COORDINATES
            )
            for k in LOG_PARTICLE_COUNTS
        }
        kernel = text_rb_terms(draws, probabilities, observation)
    require(
        validate_model(model) == before,
        "Read-only evaluation changed model parameters or execution flags",
    )
    arrays = {
        "joint_log_mass": log_tensor.numpy(),
        **{
            f"modality_log_mass_{name}": np.asarray(values)
            for name, values in per_modality.items()
        },
        **{
            f"text_head_{head}": np.stack([p[head].numpy() for p in probabilities])
            for head in range(2)
        },
        **{
            f"text_log_head_{head}": np.stack([p[head].numpy() for p in text_logs])
            for head in range(2)
        },
        "kernel_targets": kernel["target_expectations"].numpy(),
        "kernel_pairs": kernel["offdiagonal_pair_expectations"].numpy(),
    }
    with (root / "PARTICLES.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    oracle = oracle_text_laws(observation, case["subset"])
    text = {}
    for head, (name, classes) in enumerate(
        zip(("shape", "tone"), CLASSES, strict=True)
    ):
        law = arrays[f"text_head_{head}"]
        label = int(observation["text"][head])
        target = np.zeros(classes)
        target[label] = 1.0
        calibration = None
        if oracle[name] is not None:
            prior = np.zeros(classes)
            prior[:4] = oracle[name]
            calibration = particle_pair_calibration(law, prior)
        text[name] = {
            "unbiased_Brier": particle_pair_calibration(law, target),
            "known_conditional_law": oracle[name],
            "known_law_calibration": calibration,
            "outside_four_task_classes_mass": float(law[:, 4:].sum(1).mean()),
            "finite_particle_log_score_by_K": {
                str(k): float(
                    torch.logsumexp(
                        torch.from_numpy(arrays[f"text_log_head_{head}"][:k, label]), 0
                    )
                    - math.log(k)
                )
                for k in LOG_PARTICLE_COUNTS
            },
            "finite_particle_log_is_not_exact_or_strictly_proper_marginal_score": True,
        }
    result = {
        "schema": PROFILE,
        "case": case,
        "case_id": identity(case),
        "bindings": bindings,
        "model_execution_sha256": digest(before),
        "public_sha256": tensor_digest(public),
        "target_sha256": array_identity(observation),
        "particles": receipts,
        "particle_arrays": {
            "path": "PARTICLES.npz",
            "bytes": (root / "PARTICLES.npz").stat().st_size,
            "sha256": sha(root / "PARTICLES.npz"),
        },
        "joint_kernel_U_statistic_K4": float(kernel["objective"]),
        "normalized_joint_log_mean_emission": bounds,
        "text": text,
        "deliveries": deliveries,
        "actual_latent_particle_paths": PARTICLES,
        "actual_bundles": PARTICLES,
        "actual_generation_media_files": PARTICLES * 4,
        "actual_core_transitions": sum(
            len(particle["transitions"]) for particle in receipts
        ),
        "core_step_dt": CORE_STEP_DT,
        "failure": False,
        "negative_U_estimates_retained": True,
        "source_block_is_one_underlying_source": True,
        "optimizer_updates": 0,
        "delivery_NDU_or_natural_semantics_claimed": False,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    # Reuse the unchanged scalar map, whose K dimensions are read from result.
    scalar_metrics(result)
    write_json(root / "RESULT.json", result)
    return result


def cohort_plan(
    model_id,
    horizon,
    source_block,
    *,
    checkpoint_receipt,
    bindings,
    qualification=False,
):
    cases = evaluation_cases(horizon, source_block, qualification=qualification)
    return {
        "schema": COHORT_SCHEMA + ".plan",
        "model_id": model_id,
        "horizon": horizon,
        "source_block": source_block,
        "qualification": qualification,
        "cases": list(cases),
        "checkpoint_receipt": checkpoint_receipt,
        "bindings": bindings,
        "expected_cases": len(cases),
        "expected_latent_paths": PARTICLES * len(cases),
        "expected_core_transitions": horizon * PARTICLES * len(cases),
        "expected_bundles": PARTICLES * len(cases),
        "expected_media_files": 4 * PARTICLES * len(cases),
    }


def evaluate_cohort(
    model,
    model_id,
    horizon,
    source_block,
    output,
    *,
    checkpoint_receipt,
    bindings,
    qualification=False,
):
    started, cpu = time.perf_counter(), time.process_time()
    before = validate_model(model)
    require(
        checkpoint_receipt["model_execution_sha256"] == digest(before),
        "Evaluation is not bound to the exact restored checkpoint",
    )
    expected = cohort_plan(
        model_id,
        horizon,
        source_block,
        checkpoint_receipt=checkpoint_receipt,
        bindings=bindings,
        qualification=qualification,
    )
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", expected)
    rows = []
    for case in expected["cases"]:
        directory = f"SOURCE-{case['source_id']:02d}-MASK-{case['subset']:02d}"
        result = evaluate_case(
            model,
            case,
            root / directory,
            bindings=bindings,
            qualification=qualification,
        )
        rows.append(
            {
                "model_id": model_id,
                "case": case,
                "case_id": identity(case),
                "directory": directory,
                "result_sha256": sha(root / directory / "RESULT.json"),
                "metrics": scalar_metrics(result),
                **{
                    key: result[key]
                    for key in (
                        "actual_latent_particle_paths",
                        "actual_bundles",
                        "actual_generation_media_files",
                        "actual_core_transitions",
                        "failure",
                    )
                },
            }
        )
        if case["subset"] == SUBSETS[-1]:
            print(
                f"temporal-evaluation {model_id} H{horizon} source={case['source_id']} cases={len(rows)}",
                flush=True,
            )
    require(
        validate_model(model) == before,
        "A completed evaluation cohort changed its restored model",
    )
    media = sum(
        path.suffix in {".png", ".apng", ".wav", ".txt"}
        for path in root.rglob("*")
        if path.is_file()
    )
    require(
        media == expected["expected_media_files"],
        "Actual cohort media population differs",
    )
    inventory_sha = seal_inventory(root, "COHORT.json")
    result = {
        "schema": COHORT_SCHEMA,
        "status": "complete",
        "model_id": model_id,
        "horizon": horizon,
        "source_block": source_block,
        "qualification": qualification,
        "bindings": bindings,
        "checkpoint_receipt": checkpoint_receipt,
        "plan_sha256": sha(root / "PLAN.json"),
        "all_files_sha256": inventory_sha,
        "model_execution_sha256": digest(before),
        "rows": rows,
        "complete_cases": len(rows),
        "actual_latent_paths": sum(row["actual_latent_particle_paths"] for row in rows),
        "actual_core_transitions": sum(row["actual_core_transitions"] for row in rows),
        "actual_bundles": sum(row["actual_bundles"] for row in rows),
        "actual_media_files": media,
        "underlying_sources": 1
        if qualification
        else len(TEST_SOURCE_BLOCKS[source_block]),
        "optimizer_updates": 0,
        "complete_population_required": True,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "COHORT.json", result)
    return result


def verify_cohort(
    directory,
    receipt_pin,
    *,
    model_id,
    horizon,
    source_block,
    checkpoint_receipt,
    bindings,
    qualification=False,
):
    root = Path(directory)
    result, inventory = verify_inventory(root, "COHORT.json", receipt_pin)
    expected = cohort_plan(
        model_id,
        horizon,
        source_block,
        checkpoint_receipt=checkpoint_receipt,
        bindings=bindings,
        qualification=qualification,
    )
    require(
        result["schema"] == COHORT_SCHEMA
        and result["status"] == "complete"
        and result["model_id"] == model_id
        and result["horizon"] == horizon
        and result["source_block"] == source_block
        and result["qualification"] is qualification
        and result["bindings"] == bindings
        and result["checkpoint_receipt"] == checkpoint_receipt,
        "Cohort binding or endpoint changed",
    )
    plan_path = relative_file(root, "PLAN.json")
    require(
        sha(plan_path) == result["plan_sha256"]
        and json.loads(plan_path.read_bytes()) == expected,
        "Actual cohort plan differs from its complete declared cases",
    )
    require(
        len(result["rows"]) == len(expected["cases"]),
        "Partial or excess evaluation cohort",
    )
    rows = []
    for row, case in zip(result["rows"], expected["cases"], strict=True):
        name = f"SOURCE-{case['source_id']:02d}-MASK-{case['subset']:02d}"
        require(
            row["model_id"] == model_id
            and row["case"] == case
            and row["case_id"] == identity(case)
            and row["directory"] == name,
            "A cohort conditional task changed",
        )
        path = relative_file(root, name + "/RESULT.json")
        actual = json.loads(path.read_bytes())
        require(
            sha(path) == row["result_sha256"]
            and actual["schema"] == PROFILE
            and actual["case"] == case
            and actual["case_id"] == identity(case)
            and actual["bindings"] == bindings
            and actual["model_execution_sha256"]
            == checkpoint_receipt["model_execution_sha256"]
            and actual["failure"] is False
            and row["failure"] is False
            and row["metrics"] == scalar_metrics(actual),
            "Actual conditional result or scalar metrics changed",
        )
        for key, count in (
            ("actual_latent_particle_paths", PARTICLES),
            ("actual_bundles", PARTICLES),
            ("actual_generation_media_files", 4 * PARTICLES),
            ("actual_core_transitions", horizon * PARTICLES),
        ):
            require(
                actual[key] == row[key] == count, "Conditional execution count changed"
            )
        require(
            len(actual["particles"]) == len(actual["deliveries"]) == PARTICLES,
            "Conditional particle or delivery receipt is incomplete",
        )
        for index, (particle, delivery) in enumerate(
            zip(actual["particles"], actual["deliveries"], strict=True)
        ):
            require(
                particle["index"] == delivery["index"] == index
                and particle["core_seed"] == case["core_seeds"][index]
                and particle["emission_seed"] == case["emission_seeds"][index]
                and len(particle["transitions"]) == horizon
                and delivery["directory"] == f"DRAW-{index:02d}",
                "Particle or owned stream binding changed",
            )
            for step, transition in enumerate(particle["transitions"], 1):
                require(
                    transition["action"] == "shared"
                    and transition["sampled_core_executed"] is True
                    and transition["core_transition_count"] == step,
                    "Actual core-step receipt changed",
                )
            recovered, hashes = read_observation(root / name / delivery["directory"])
            require(
                hashes == delivery["files"]
                and array_identity(recovered) == particle["observation_sha256"],
                "Complete actual media readback differs from the original canonical particle",
            )
        rows.append(row)
    expected_counts = {
        "complete_cases": len(rows),
        "actual_latent_paths": len(rows) * PARTICLES,
        "actual_core_transitions": len(rows) * PARTICLES * horizon,
        "actual_bundles": len(rows) * PARTICLES,
        "actual_media_files": len(rows) * PARTICLES * 4,
    }
    require(
        all(result[key] == value for key, value in expected_counts.items()),
        "Complete cohort totals changed",
    )
    require(
        sum(
            Path(name).suffix in {".png", ".apng", ".wav", ".txt"}
            for name in inventory["files"]
        )
        == expected_counts["actual_media_files"],
        "Inventory does not contain every actual media file",
    )
    return result
