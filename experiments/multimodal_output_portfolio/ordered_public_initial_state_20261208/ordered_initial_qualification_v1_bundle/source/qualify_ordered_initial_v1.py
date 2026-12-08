"""A fixed four-path qualification of the ordered public initial-state adapter.

This is a new scientific profile, not an extension of an old episode's
qualification. All base parameters are frozen. One declared weight is assigned
manually; no optimizer or quality selection is performed.
"""

import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

import paired_global_objective_v1 as q
from ordered_initial_trajectory_v1 import compare_zero_pair, fixed_path, numeric_equal
from ordered_public_initial_v1 import OrderedPublicInitialGenerator, PROFILE as MODEL_PROFILE


PROFILE = "hepta.ordered-public-initial-state.recorded-interface-qualification.v1"
STREAM_PROFILE = "hepta.ordered-public-initial-state.fixed-innovation-pairs.v1"
NAMESPACE = "hepta-ordered-initial-qualification-20261208-v1"
SOURCE_ID, SUBSET, TOKEN_LENGTH = 0, 15, 16
ASSIGNED_WEIGHT = 0.25
EXPECTED_COUNTS = {"source_calls": 1, "tensor_task_calls": 1,
    "base_encode_calls": 6, "adapter_evaluations": 4,
    "initial_slots_evaluations": 10, "core_initial_state_evaluations": 10,
    "generator_paths": 4, "core_transitions": 8, "generator_output_calls": 4,
    "emission_particles": 4, "actual_media_files": 16,
    "adapter_context_autograd_calls": 1, "actor_forward_calls": 0,
    "native_core_gradient_representations": 0, "optimizer_updates": 0,
    "manual_declared_parameter_assignments": 1}


def identity(model):
    return {"config": model.config, "state_dict_sha256": q.tensor_digest(model.state_dict()),
        "all_named_buffers_sha256": q.tensor_digest(dict(model.named_buffers())),
        "requires_grad": {n: p.requires_grad for n, p in model.named_parameters()},
        "module_training": {n: m.training for n, m in model.named_modules()},
        "all_accumulated_gradients_are_None": all(p.grad is None for p in model.parameters())}


def declared_streams(study_seed):
    q.require(type(study_seed) is int and 0 <= study_seed < 2**63, "A predeclared study seed is required")
    result = {pair: {role + "_seed": int(q.digest([STREAM_PROFILE, study_seed, pair, role])[:16], 16) % 2**63
                     for role in ("core", "emission")} for pair in ("zero_parity", "ordered_witness")}
    q.require(len({v for pair in result.values() for v in pair.values()}) == 4, "Owned stream identities collided")
    return result


def qualify(base, *, study_seed, output):
    """Use one exact imported ancestor; failures remain original failed runs."""
    started, cpu = time.perf_counter(), time.process_time()
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    global_rng = torch.get_rng_state().clone()
    original = identity(base)
    q.require(type(base) is q.sampled_model_v3.SampledJointGeneratorV3,
              "Only an explicit immutable sampled-base import is supported")
    q.require(original["all_accumulated_gradients_are_None"], "Preexisting gradients are not admitted")
    base.eval()
    for parameter in base.parameters():
        parameter.requires_grad_(False)
    frozen = identity(base)
    model = OrderedPublicInitialGenerator(base)
    model.eval()
    q.require(model.config["execution_profile"] == MODEL_PROFILE and model.width == 32
              and base.token_limit == TOKEN_LENGTH and base.public_width == 11777,
              "This first qualification has one predeclared finite architecture")
    streams = declared_streams(study_seed)
    q.write_json(root / "STARTED.json", {"profile": PROFILE, "model_profile": MODEL_PROFILE,
        "study_seed": study_seed, "streams": streams, "base_before_freeze": original,
        "base_frozen": frozen, "expected_counts": EXPECTED_COUNTS,
        "global_rng_sha256": q.tensor_digest(global_rng), "parameter_assignment": ASSIGNED_WEIGHT,
        "same_innovation_pairs_not_independent_observations": True})
    counts = {name: 0 for name in EXPECTED_COUNTS}
    calls = []
    def observe(name):
        def completed(module, inputs, result):
            counts[name] += 1
            calls.append({"sequence": len(calls), "completed_module": name,
                          "grad_enabled": torch.is_grad_enabled()})
        return completed
    observers = [base.initial_slots.register_forward_hook(observe("initial_slots_evaluations")),
        model.public_residual.register_forward_hook(observe("adapter_evaluations")),
        base.actor.register_forward_hook(observe("actor_forward_calls"))]
    def initialize(generator, value):
        state = generator.encode(value)
        counts["base_encode_calls"] += 1
        counts["core_initial_state_evaluations"] += 2 if generator is model else 1
        calls.append({"sequence": len(calls), "completed_encode": "ordered" if generator is model else "base",
                      "core_initial_state_fanout_from_verified_source": 2 if generator is model else 1})
        return state
    completed_phase = "constructed_zero_adapter"
    try:
        zero_model = identity(model)
        checkpoint = q.save_packet(root / "MODEL_ZERO.pt", {"state_dict": model.state_dict(),
            "all_named_buffers": dict(model.named_buffers()), "identity": zero_model,
            "global_torch_rng": global_rng})
        target, source_receipt = q.source(SOURCE_ID, NAMESPACE)
        counts["source_calls"] += 1
        public, tensor_target = q.tensor_task(target, SUBSET)
        counts["tensor_task_calls"] += 1
        q.write_json(root / "SOURCE.json", source_receipt)
        q.save_packet(root / "ORIGINAL_PUBLIC_AND_CONSTRUCTOR_TARGET.pt",
                      {"public": public, "tensor_target": tensor_target})
        with (root / "ORIGINAL_TARGET.npz").open("xb") as stream:
            np.savez_compressed(stream, **target)
        variants = {label: {k: v.detach().clone() for k, v in public.items()} for label in ("A", "B")}
        for label, first in (("A", [1, 2]), ("B", [2, 1])):
            variants[label]["tokens"] = torch.tensor([first + [0] * (TOKEN_LENGTH - 2)], dtype=torch.long, device="cpu")
            q.save_packet(root / f"PUBLIC_{label}.pt", variants[label])
        q.require(all(torch.equal(variants["A"][k], variants["B"][k]) for k in public if k != "tokens"),
                  "The witness may change only the predeclared token order")
        public_pins = {label: q.tensor_digest(value) for label, value in variants.items()}
        with torch.no_grad():
            base_states = {label: initialize(base, value) for label, value in variants.items()}
            zero_state = initialize(model, variants["A"])
        for label, state in base_states.items():
            q.save_packet(root / f"BASE_INITIAL_{label}.pt", state.tensors())
        q.save_packet(root / "ZERO_INITIAL_A.pt", zero_state.tensors())
        q.require(numeric_equal(base_states["A"].tensors(), zero_state.base_state.tensors()),
                  "The zero adapter changed the observed initial tensor values")
        completed_phase = "three_original_initializations_complete"
        zero_base = fixed_path(base, base_states["A"], variants["A"],
                              **streams["zero_parity"], output=root / "PATH_BASE_A")
        zero_wrapped = fixed_path(model, zero_state, variants["A"],
                                 **streams["zero_parity"], output=root / "PATH_ZERO_A")
        parity = compare_zero_pair(zero_base, zero_wrapped)
        q.write_json(root / "ZERO_PARITY.json", parity)
        completed_phase = "zero_pair_complete"

        offset = base.public_width - 128 * TOKEN_LENGTH - 1
        q.require(offset == 9728, "The complete ordered public feature layout changed")
        with torch.no_grad():
            model.public_residual.weight[0, offset + 1] = ASSIGNED_WEIGHT
        counts["manual_declared_parameter_assignments"] += 1
        assigned = identity(model)
        patch = q.save_packet(root / "WITNESS_ADAPTER.pt", {
            "state_dict": model.public_residual.state_dict(), "full_model_identity": assigned,
            "base_frozen_identity": frozen, "complete_zero_model_packet": checkpoint,
            "manual_assignment": {"row": 0, "column": offset + 1, "value": ASSIGNED_WEIGHT}})
        with torch.no_grad():
            witness = {label: initialize(model, value) for label, value in variants.items()}
        expected_delta = 0.25 * math.tanh(ASSIGNED_WEIGHT)
        max_base = max(float(state.context.abs().max()) for state in base_states.values())
        tolerance = 64 * torch.finfo(torch.float64).eps * (1 + max_base + expected_delta)
        expected_a = base_states["A"].context.clone(); expected_a[0, 0] += expected_delta
        q.require(torch.allclose(witness["A"].base_state.context, expected_a, atol=tolerance, rtol=0)
                  and torch.allclose(witness["B"].base_state.context, base_states["B"].context,
                                     atol=tolerance, rtol=0), "The positioned-token context witness failed")
        actual_delta = ((witness["A"].base_state.context - witness["B"].base_state.context)
                        - (base_states["A"].context - base_states["B"].context))
        expected_vector = torch.zeros_like(actual_delta); expected_vector[0, 0] = expected_delta
        q.require(torch.allclose(actual_delta, expected_vector, atol=tolerance, rtol=0),
                  "The order witness did not survive initial-state reconstruction")
        q.save_packet(root / "ORDER_WITNESS.pt", {"initial_A": witness["A"].tensors(),
            "initial_B": witness["B"].tensors(), "base_context_A": base_states["A"].context,
            "base_context_B": base_states["B"].context, "observed_adapter_difference": actual_delta,
            "expected_adapter_difference": expected_vector, "absolute_tolerance": tolerance})
        witness_paths = [fixed_path(model, witness[label], variants[label],
            **streams["ordered_witness"], output=root / f"PATH_WITNESS_{label}") for label in ("A", "B")]
        completed_phase = "all_four_original_paths_complete"

        with torch.enable_grad():
            probe = initialize(model, variants["A"])
            derivatives = torch.autograd.grad(probe.base_state.context[0, 0],
                tuple(model.public_residual.parameters()), allow_unused=False)
            counts["adapter_context_autograd_calls"] += 1
        feature = model.public_features(variants["A"]).detach()
        slope = 0.25 * (1 - math.tanh(ASSIGNED_WEIGHT) ** 2)
        expected_weight = torch.zeros_like(model.public_residual.weight)
        expected_weight[0] = slope * feature[0]
        expected_bias = torch.zeros_like(model.public_residual.bias); expected_bias[0] = slope
        grad_tolerance = 512 * torch.finfo(torch.float64).eps * max(1.0, float(feature.abs().max()))
        errors = []
        for actual, expected in zip(derivatives, (expected_weight, expected_bias), strict=True):
            q.require(bool(torch.isfinite(actual).all()) and torch.allclose(actual, expected, atol=grad_tolerance, rtol=0),
                      "The full adapter context-gradient interface differs from its analytic derivative")
            errors.append(float((actual - expected).abs().max()))
        gradient = q.save_packet(root / "CONTEXT_GRADIENT_PROBE.pt", {"initial_state": probe.tensors(),
            "public_features": feature, "actual": tuple(g.detach() for g in derivatives),
            "analytic": (expected_weight, expected_bias), "absolute_tolerance": grad_tolerance,
            "scalar": "initial_context[0,0]", "not_a_complete_training_objective_gradient": True})
        completed_phase = "context_gradient_probe_complete"

        bad = zero_state.tensors()
        bad["base_state"] = dict(bad["base_state"])
        bad["base_state"]["public_input"] = {k: v.clone() for k, v in variants["A"].items()}
        bad["base_state"]["public_input"]["tokens"][0, 0] = 3
        guards = {
            "old_state_type": lambda: model.validate_state(base_states["A"]),
            "old_state_dictionary": lambda: model.state_from_tensors(base_states["A"].tensors()),
            "private_public_field": lambda: model.public_features({**variants["A"], "target": None}),
            "mutated_public_snapshot": lambda: model.state_from_tensors(bad)}
        rejected = {}
        for name, operation in guards.items():
            try:
                operation()
            except ValueError as error:
                rejected[name] = {"exception": type(error).__name__, "message": str(error)}
            else:
                raise ValueError("A declared invalid interface was accepted: " + name)
        q.write_json(root / "SCHEMA_REJECTIONS.json", rejected)
        q.require(identity(base) == frozen and identity(model) == assigned
                  and all(q.tensor_digest(value) == public_pins[label] for label, value in variants.items())
                  and torch.equal(torch.get_rng_state(), global_rng),
                  "Read-only work changed frozen base, assigned adapter, public input or global RNG")
        paths = [zero_base, zero_wrapped, *witness_paths]
        counts["generator_paths"] = len(paths)
        for name, field in (("core_transitions", "actual_core_transitions"),
                            ("generator_output_calls", "actual_generator_output_calls"),
                            ("emission_particles", "actual_emission_particles"),
                            ("actual_media_files", "actual_media_files")):
            counts[name] = sum(path["receipt"][field] for path in paths)
        q.require(counts == EXPECTED_COUNTS, "Observed invocation and complete-path counts differ from the sealed scope")
        q.write_json(root / "MODEL_CALL_LEDGER.json", {"completed_calls": calls, "counts": counts,
            "core_initial_state_count_uses_completed_encode_and_verified_source_fanout": True,
            "module_observers_return_None_and_do_not_change_outputs": True})
        result = {"profile": PROFILE, "status": "qualified_recorded_interfaces",
            "model_profile": MODEL_PROFILE, "study_seed": study_seed, "streams": streams,
            "model_zero": zero_model, "model_assigned": assigned, "base_frozen": frozen,
            "model_zero_packet": checkpoint, "witness_adapter_packet": patch,
            "context_gradient_packet": gradient, "context_gradient_max_errors": errors,
            "context_gradient_absolute_tolerance": grad_tolerance, "zero_pair": parity,
            "witness_expected_context_residual_difference": expected_delta,
            "witness_absolute_tolerance": tolerance, "schema_rejections": rejected,
            "counts": counts, "adapter_accounting": model.conditioning_accounting(),
            "paths": [path["receipt"] for path in paths],
            "additional_public_feature_constructions_for_gradient_reference": 1,
            "global_rng_unchanged": True, "accumulated_gradients_remain_None": True,
            "quality_or_full_training_gradient_qualified": False, "TRAIN_DEV_TEST_opened": False,
            "all_sequence_sufficiency_or_long_context_claimed": False,
            "witness_path_media_difference": paths[2]["receipt"]["observation_sha256"]
                != paths[3]["receipt"]["observation_sha256"],
            "media_difference_is_observed_not_required_or_quality_gain": True,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_receipt": time.perf_counter() - started,
            "files": {p.relative_to(root).as_posix(): {"sha256": q.sha(p), "bytes": p.stat().st_size}
                      for p in sorted(root.rglob("*")) if p.is_file()}}
        q.write_json(root / "QUALIFICATION.json", result)
        return result
    except BaseException as error:
        q.write_json(root / "PARTIAL_MODEL_CALL_LEDGER.json", {"completed_calls": calls,
            "partial_counts": counts, "not_a_complete_actual_cost_certificate": True})
        q.write_json(root / "FAILED.json", {"profile": PROFILE, "completed_phase": completed_phase,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "original_partial_files_retained": True, "automatic_retry_or_resample": False,
            "partial_population_admissible": False, "optimizer_updates": 0})
        raise
    finally:
        for observer in observers:
            observer.remove()
