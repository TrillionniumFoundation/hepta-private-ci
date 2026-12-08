"""Integrated regression of the previously failed TRAIN case, with no update.

This reads a known original TRAIN input/stream, never a TEST observation. It
uses the unchanged canonical K4 objective, global-H scores and raw-emission CV,
then replays every actual transition only to retain complete numerical traces.
The replay is counted separately. None gradients remain None; no optimizer is
constructed or stepped.
"""

from pathlib import Path
import time

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity, source, tensor_task
from .kernel_control_variate_v4 import registered_emission_particle
from .model import tensor_digest
from .observable_codec_v3 import read_observation, write_observation
from .proper_fitting_worker_v4 import HEAD_PREFIXES, objective, sha, validate_model, write_json
from .sampled_hepta_torch_logmass_v4 import PROFILE as KERNEL_PROFILE
from .temporal_fitting_contract_v1 import read_pinned, require
from .temporal_fitting_plan_v1 import SCHEMA, identity, training_cases
from .temporal_fitting_worker_v1 import gradient_statistics

PROFILE = SCHEMA + ".known-failed-TRAIN-regression"
TERMS_SHA256 = "a889000bfbb1088a014bb6ca258dc442a4e041e280e2f2874df3065cf50e67e4"
KNOWN_REPLICATE = 2026120801
KNOWN_CASE_POSITION = 10
EXPECTED_CORE_SEED = 6875155234420662129
EXPECTED_EMISSION_SEED = 5680311833232336071
EXPECTED_MEDIA_FILES = 16


def known_case():
    case = training_cases(0, "H3-U24", KNOWN_REPLICATE)[KNOWN_CASE_POSITION]
    require(case["source_id"] == 3 and case["subset"] == 9
            and case["seeds"][0] == EXPECTED_CORE_SEED
            and case["emission_seeds"][0] == EXPECTED_EMISSION_SEED
            and case["schedule"] == ["shared"] * 3,
            "The exact previously failed TRAIN case/streams changed")
    return case


def _save_tensor(path, value):
    with Path(path).open("xb") as stream:
        torch.save(value, stream)
    return {"file_sha256": sha(path), "payload_sha256": tensor_digest(value),
            "bytes": Path(path).stat().st_size}


def qualify_boundary(model, ancestor, inputs, output, *, bindings):
    started, started_cpu = time.perf_counter(), time.process_time()
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    fixture = Path(inputs) / "ORIGINAL_FAILED_TRAIN_TERMS.json"
    require(sha(fixture) == TERMS_SHA256, "Original failed TRAIN numerical fixture changed")
    case = known_case()
    before = validate_model(model)
    require(all(parameter.grad is None for parameter in model.parameters()),
            "Regression starts from an original ancestor with no accumulated gradients")
    write_json(root / "PLAN.json", {
        "schema": PROFILE + ".plan", "ancestor": ancestor, "case": case,
        "case_id": identity(case), "bindings": bindings,
        "original_failed_train_case_regression": True, "original_train_data_read": True,
        "TEST_opened": False, "optimizer_updates": 0,
        "original_terms_file_sha256": TERMS_SHA256,
        "objective_particle_paths": 4, "additional_trace_replay_particle_paths": 4,
        "objective_core_transitions": 12, "additional_trace_replay_core_transitions": 12,
        "actual_media_files": EXPECTED_MEDIA_FILES,
    })
    observation, source_receipt = source(case["source_id"], case["namespace"])
    public, target = tensor_task(observation, case["subset"])
    write_json(root / "SOURCE.json", source_receipt)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **observation)
    public_packet = _save_tensor(root / "PUBLIC.pt", public)
    named = [(name, parameter) for name, parameter in model.named_parameters()
             if parameter.requires_grad]
    with torch.enable_grad():
        result = objective(model, public, observation, target, case, 0.0)
        require(bool(torch.isfinite(result["surrogate"])) and
                bool(torch.isfinite(result["objective"])),
                "Known failed case remains nonfinite in the integrated objective")
        # Same minimization sign as temporal train_update; no /15 aggregation
        # is claimed for this one-case diagnostic, and no optimizer is present.
        gradients = torch.autograd.grad(-result["surrogate"],
                                        [p for _, p in named], allow_unused=True)
    raw = {name: None if gradient is None else gradient.detach().clone()
           for (name, _), gradient in zip(named, gradients, strict=True)}
    stats = {name: gradient_statistics(raw[name], parameter.numel())
             for name, parameter in named}
    require(all(row["finite"] for row in stats.values()),
            "Known failed case produced a nonfinite full generator gradient")
    require(any(not row["exact_zero"] for row in stats.values()),
            "Integrated regression lost all generator gradients")
    require(all(parameter.grad is None for parameter in model.parameters()),
            "Read-only autograd changed .grad or unused-gradient semantics")
    require(all(not p.requires_grad for name, p in model.named_parameters()
                if name.startswith(HEAD_PREFIXES)), "Frozen head membership changed")
    gradient_packet = _save_tensor(root / "RAW_GENERATOR_GRADIENTS.pt", raw)
    write_json(root / "OBJECTIVE.json", {
        "canonical_objective": float(result["objective"].detach()),
        "numeric_gradient_surrogate": float(result["surrogate"].detach()),
        "surrogate_not_reported_as_objective": True,
        "receipt": result["receipt"], "gradient_statistics": stats,
        "minimization_sign": "negative_unscaled_one_case_surrogate",
        "no_gradient_clip_or_optimizer": True,
    })
    particles, deliveries, rare_count, hit_count, survivor_count = [], [], 0, 0, 0
    for index, (core_seed, emission_seed) in enumerate(
            zip(case["seeds"], case["emission_seeds"], strict=True)):
        core_rng = torch.Generator(device="cpu").manual_seed(core_seed)
        emission_rng = torch.Generator(device="cpu").manual_seed(emission_seed)
        traces, transitions = [], []
        with torch.enable_grad():
            state = model.encode(public)
            for step, action in enumerate(case["schedule"]):
                state, auxiliary = model.advance(state, action, public, core_generator=core_rng)
                transition = auxiliary["sampled_receipt"]
                require(transition == result["receipt"]["particles"][index]["transitions"][step],
                        "Read-only trace replay differs from the original gradient path")
                traces.append(auxiliary["trace"])
                transitions.append(transition)
                for trace in auxiliary["trace"]:
                    rare = trace["rare_log_complement_domain"]
                    active = trace["active"]
                    hits = trace["hit"].bool() & active
                    rare_count += int(rare.sum())
                    hit_count += int(hits.sum())
                    survivor_count += int((active & ~hits).sum())
                    if bool(rare.any()):
                        mass = trace["observed_global_hit_log_mass"][rare & ~hits]
                        require(bool(torch.isfinite(mass).all()) and bool((mass < 0).all()),
                                "Rare survivor lost its finite negative log complement")
            emitted = registered_emission_particle(model.outputs(state), emission_rng)
        expected = result["receipt"]["particles"][index]
        require(tensor_digest(state.tensors()) == expected["terminal_state_sha256"]
                and tensor_digest(core_rng.get_state()) == expected["final_core_rng_sha256"]
                and tensor_digest(emission_rng.get_state()) == expected["final_emission_rng_sha256"]
                and array_identity(emitted["observation"]) == expected["observation_sha256"]
                and array_identity(emitted["observation"]) ==
                    array_identity(result["observations"][index]),
                "Full model replay changed state, streams or canonical output")
        trace_packet = _save_tensor(root / f"TRACE-{index:02d}.pt", traces)
        recovered, hashes = write_observation(result["observations"][index],
                                              root / f"DRAW-{index:02d}")
        require(array_identity(recovered) == expected["observation_sha256"],
                "Actual boundary-regression media readback changed its canonical law")
        deliveries.append({"directory": f"DRAW-{index:02d}", "files": hashes,
                           "observation_sha256": array_identity(recovered)})
        particles.append({"index": index, "trace_packet": trace_packet,
                          "transitions": transitions,
                          "terminal_state_sha256": expected["terminal_state_sha256"],
                          "final_core_rng_sha256": expected["final_core_rng_sha256"],
                          "final_emission_rng_sha256": expected["final_emission_rng_sha256"]})
    require(ancestor != "hepta-17-32" or rare_count > 0,
            "The originally failing whole-model ancestor did not exercise the repair")
    require(validate_model(model) == before,
            "Boundary regression changed the original model/flags/source identity")
    receipt = {
        "schema": PROFILE, "status": "qualified", "ancestor": ancestor,
        "case": case, "case_id": identity(case), "bindings": bindings,
        "kernel_profile": KERNEL_PROFILE,
        "original_failed_train_case_regression": True, "original_train_data_read": True,
        "TEST_opened": False, "optimizer_updates": 0,
        "original_terms_file_sha256": TERMS_SHA256,
        "public_packet": public_packet, "gradient_packet": gradient_packet,
        "objective_receipt_sha256": sha(root / "OBJECTIVE.json"),
        "source_receipt_sha256": sha(root / "SOURCE.json"),
        "target_file_sha256": sha(root / "TARGET.npz"),
        "objective_particle_paths": 4, "additional_trace_replay_particle_paths": 4,
        "objective_core_transitions": 12, "additional_trace_replay_core_transitions": 12,
        "actual_media_files": EXPECTED_MEDIA_FILES,
        "hit_coordinates_in_trace_replay": hit_count,
        "survivor_coordinates_in_trace_replay": survivor_count,
        "rare_log_complement_coordinates_in_trace_replay": rare_count,
        "all_raw_generator_gradients_finite": True,
        "actual_None_gradients_preserved": True,
        "all_parameter_grad_attributes_remained_None": True,
        "model_and_frozen_heads_unchanged": True,
        "full_global_H_path_and_raw_emission_CV_objective_used": True,
        "gradient_with_respect_to_discrete_PRNG_claimed": False,
        "numerical_all_tail_stability_claimed": False,
        "particles": particles, "deliveries": deliveries,
        "cpu_seconds": time.process_time() - started_cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "BOUNDARY.json", receipt)
    return receipt


def verify_boundary(directory, pin, *, ancestor, bindings):
    root = Path(directory)
    value = read_pinned(root / "BOUNDARY.json", pin)
    require(value["schema"] == PROFILE and value["status"] == "qualified"
            and value["ancestor"] == ancestor and value["bindings"] == bindings
            and value["case"] == known_case()
            and value["case_id"] == identity(known_case())
            and value["kernel_profile"] == KERNEL_PROFILE
            and value["original_terms_file_sha256"] == TERMS_SHA256
            and value["original_failed_train_case_regression"] is True
            and value["original_train_data_read"] is True
            and value["TEST_opened"] is False and value["optimizer_updates"] == 0
            and value["all_raw_generator_gradients_finite"] is True
            and value["actual_None_gradients_preserved"] is True
            and value["all_parameter_grad_attributes_remained_None"] is True
            and value["model_and_frozen_heads_unchanged"] is True
            and value["full_global_H_path_and_raw_emission_CV_objective_used"] is True
            and value["objective_particle_paths"] == value["additional_trace_replay_particle_paths"] == 4
            and value["objective_core_transitions"] == value["additional_trace_replay_core_transitions"] == 12
            and value["actual_media_files"] == EXPECTED_MEDIA_FILES
            and len(value["particles"]) == len(value["deliveries"]) == 4,
            "Complete integrated numerical-boundary qualification is missing")
    require(ancestor != "hepta-17-32" or
            value["rare_log_complement_coordinates_in_trace_replay"] > 0,
            "The failing ancestor's rare branch was not exercised")
    require(sha(root / "OBJECTIVE.json") == value["objective_receipt_sha256"]
            and sha(root / "SOURCE.json") == value["source_receipt_sha256"]
            and sha(root / "TARGET.npz") == value["target_file_sha256"]
            and sha(root / "PUBLIC.pt") == value["public_packet"]["file_sha256"]
            and sha(root / "RAW_GENERATOR_GRADIENTS.pt") == value["gradient_packet"]["file_sha256"],
            "Integrated regression scientific bytes changed")
    for index, (particle, delivery) in enumerate(zip(value["particles"], value["deliveries"], strict=True)):
        require(particle["index"] == index and delivery["directory"] == f"DRAW-{index:02d}"
                and sha(root / f"TRACE-{index:02d}.pt") == particle["trace_packet"]["file_sha256"],
                "A whole-model boundary trace is missing or changed")
        readback, hashes = read_observation(root / delivery["directory"])
        require(hashes == delivery["files"]
                and array_identity(readback) == delivery["observation_sha256"],
                "Actual boundary media were not fully retained/read back")
    return value

