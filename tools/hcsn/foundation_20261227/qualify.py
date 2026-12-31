"""Qualify an actual HCSN checkpoint against the frozen independent protocol.

CPU forward evaluation and explicit local weight editing only. Reported results
concern typed numerical rules and HCSN state behavior, not general semantics.
"""

from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

from .benchmark_reference import (AnalyticRuleOracle, analytic_field,
                                  indexed_candidate, indexed_step)
from .benchmarks import (FIELD_CHANNELS, evaluate_fields,
                         evaluate_invalid_field_inputs, evaluate_trajectories,
                         field_probes, trajectory_probes)
from .editor import apply
from .model import StructuredStem


def _write_json(path, payload):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, allow_nan=False,
                  indent=2, sort_keys=True)
        stream.write("\n")


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _rollout(model, coordinates):
    state = None
    states, observations, outputs = [], [], []
    for values in coordinates:
        result = model.step("LEARN", values, state)
        state = result["state"]
        states.append([state[key] for key in ("x", "v", "b")])
        observations.append([result[key] for key in ("margin", "risk", "call")])
        outputs.append(result["outputs"])
    arrays = tuple(np.asarray(value, dtype=np.float64)
                   for value in (states, observations, outputs))
    if not all(np.all(np.isfinite(value)) for value in arrays):
        raise ValueError("nonfinite head-edit trajectory")
    return arrays


def _qualify_edit(model, output_dir):
    """Execute, persist, reload and revert a real LEARN drive modification."""
    started = time.perf_counter()
    original_heads = model.heads.copy()
    original_generation = model.generation
    original_digest = model.model_digest
    snapshot = model.snapshot(model.initial_state())
    rng = np.random.default_rng(81009)
    coordinates = rng.uniform([-1, -1, 0, 0], [1, 1, 1, 1], size=(128, 4))
    before_learn = np.asarray([model.field("LEARN", point) for point in coordinates])
    before_control = np.asarray([model.field("CTRL", point) for point in coordinates])
    t = np.arange(64, dtype=np.float64)
    trajectory_coordinates = np.column_stack((
        .6 * np.sin(.13 * t), .5 * np.cos(.11 * t),
        .35 + .6 * np.sin(.17 * t) ** 2, .25 + .6 * np.cos(.07 * t) ** 2))
    before_trajectory = _rollout(model, trajectory_coordinates)
    basis = np.eye(14)
    key = basis[:, 6:7]
    protected = np.delete(basis, 6, axis=1)
    target = original_heads[6].astype(np.float64) @ key
    target[0, 0] += .0625
    head, receipt = apply(original_heads[6], key, target, protected)
    result = None
    try:
        model.heads[6] = head
        model.generation = original_generation + 1
        edited_digest = model.model_digest
        stale_snapshot_rejected = False
        try:
            model.restore(snapshot)
        except ValueError:
            stale_snapshot_rejected = True
        after_learn = np.asarray([model.field("LEARN", point) for point in coordinates])
        after_control = np.asarray([model.field("CTRL", point) for point in coordinates])
        expected_delta = .0625 * coordinates[:, 2]
        actual_delta = after_learn[:, 0] - before_learn[:, 0]
        drive_error = float(np.max(np.abs(actual_delta - expected_delta)))
        other_channels_equal = bool(np.array_equal(after_learn[:, 1:], before_learn[:, 1:]))
        control_equal = bool(np.array_equal(after_control, before_control))
        after_trajectory = _rollout(model, trajectory_coordinates)
        state_difference = np.abs(after_trajectory[0] - before_trajectory[0])
        state_change = float(np.max(state_difference))
        observable_change = bool(state_change > 1e-8)

        patch_path = output_dir / "edited_heads.json"
        model.save_heads(patch_path)
        reload_started = time.perf_counter()
        cold = StructuredStem(model.directory)
        try:
            cold.load_heads(patch_path)
            reloaded_learn = np.asarray([cold.field("LEARN", point) for point in coordinates])
            reloaded_control = np.asarray([cold.field("CTRL", point) for point in coordinates])
            reload_equal = bool(
                cold.model_digest == edited_digest
                and cold.generation == model.generation
                and np.array_equal(reloaded_learn, after_learn)
                and np.array_equal(reloaded_control, after_control))
        finally:
            cold.reader.close()
        cold_reload_seconds = time.perf_counter() - reload_started

        before_conflict = model.heads.copy()
        conflicting_target = head.astype(np.float64) @ key
        conflicting_target[0, 0] += .25
        full_rank_conflict_rejected = False
        try:
            apply(head, key, conflicting_target, basis)
        except ValueError:
            full_rank_conflict_rejected = True
        conflict_did_not_mutate = bool(np.array_equal(before_conflict, model.heads))

        model.heads = original_heads.copy()
        model.generation = original_generation
        rollback_learn = np.asarray([model.field("LEARN", point) for point in coordinates])
        rollback_control = np.asarray([model.field("CTRL", point) for point in coordinates])
        restored = model.restore(snapshot)
        rollback_equal = bool(
            model.model_digest == original_digest
            and np.array_equal(rollback_learn, before_learn)
            and np.array_equal(rollback_control, before_control)
            and restored.as_tuple() == tuple(snapshot["state"][key] for key in ("x", "v", "b")))

        np.savez_compressed(
            output_dir / "edit_behavior_outputs.npz", coordinates=coordinates,
            before_learn=before_learn, after_learn=after_learn,
            before_control=before_control, after_control=after_control,
            expected_drive_delta=expected_delta, actual_drive_delta=actual_delta,
            trajectory_coordinates=trajectory_coordinates,
            original_states=before_trajectory[0], edited_states=after_trajectory[0],
            original_observations=before_trajectory[1], edited_observations=after_trajectory[1],
            original_outputs=before_trajectory[2], edited_outputs=after_trajectory[2])
        checks = dict(
            exactly_one_coefficient_changed=receipt["changed_coefficients"] == 1,
            drive_delta_matches_declared_rule=drive_error <= 1e-7,
            other_learn_channels_unchanged=other_channels_equal,
            ctrl_role_unchanged=control_equal,
            old_snapshot_rejected=stale_snapshot_rejected,
            cold_reload_same_behavior=reload_equal,
            full_rank_conflict_rejected=full_rank_conflict_rejected,
            conflict_did_not_mutate=conflict_did_not_mutate,
            exact_rollback_restores_behavior_and_snapshot=rollback_equal,
            actual_phase_state_changed=observable_change)
        result = dict(
            scope="one explicit LEARN drive rule; protected linear-port constraints",
            rule="LEARN head W[0,6] += 0.0625; drive receives 0.0625 * uncertainty",
            coordinate_seed=81009, coordinate_count=128, trajectory_steps=64,
            parent_digest=original_digest, edited_digest=edited_digest,
            drive_delta_absolute_error=drive_error,
            drive_delta_absolute_tolerance=1e-7,
            maximum_phase_state_change=state_change,
            terminal_phase_state_change=state_difference[-1].tolist(),
            state_change_detection_threshold=1e-8,
            checks=checks, all_passed=all(checks.values()),
            linear_edit_receipt=receipt, cold_reload_seconds=cold_reload_seconds,
            seconds=time.perf_counter() - started,
            external_actions_executed=False)
        _write_json(output_dir / "edit_qualification.json", result)
    finally:
        model.heads = original_heads.copy()
        model.generation = original_generation
    return result


def qualify(model_dir, output_dir):
    """Create a fresh evidence directory and return the completed qualification."""
    model_path = Path(model_dir).resolve()
    output_path = Path(output_dir).resolve()
    if output_path == model_path or model_path in output_path.parents:
        raise ValueError("qualification output must be outside the immutable checkpoint")
    output_path.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    model = None
    stage = "load_and_verify_checkpoint"
    try:
        model = StructuredStem(model_path)
        load_seconds = time.perf_counter() - started
        source_dir = Path(__file__).resolve().parent
        protocol_path = (source_dir.parents[2] / "research" / "hcsn_foundation_20261227"
                         / "independent_benchmark_protocol.json")
        protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
        probes = field_probes()
        trajectory_cases = trajectory_probes()
        actual_values, reference_values = {}, {}

        def recorded(function, storage):
            def call(role, coordinates):
                output = np.asarray(function(role, coordinates), dtype=np.float64)
                storage[(int(role), *map(float, coordinates))] = output.copy()
                return output
            return call

        stage = "frozen_parameter_field_evaluation"
        fields = evaluate_fields(
            recorded(indexed_candidate(model), actual_values),
            recorded(analytic_field, reference_values), probes=probes,
            absolute_tolerance=protocol["field_absolute_tolerance"],
            relative_tolerance=protocol["field_relative_tolerance"])
        raw_actual = np.full((len(probes), 14), np.nan)
        raw_reference = raw_actual.copy()
        for index, case in enumerate(probes):
            key = (case.role, *case.coordinates)
            for storage, target_array in ((actual_values, raw_actual),
                                           (reference_values, raw_reference)):
                if key in storage and storage[key].shape == (14,):
                    target_array[index] = storage[key]
        np.savez_compressed(
            output_path / "field_outputs.npz",
            identifiers=np.asarray([case.identifier for case in probes]),
            families=np.asarray([case.family for case in probes]),
            roles=np.asarray([case.role for case in probes], dtype=np.int32),
            coordinates=np.asarray([case.coordinates for case in probes]),
            channels=np.asarray(FIELD_CHANNELS), actual=raw_actual, reference=raw_reference)

        stage = "frozen_composed_trajectory_evaluation"
        oracle = AnalyticRuleOracle()
        trajectories = evaluate_trajectories(
            indexed_step(model), oracle.step, probes=trajectory_cases,
            absolute_tolerance=protocol["trajectory_absolute_tolerance"],
            relative_tolerance=protocol["trajectory_relative_tolerance"])
        stage = "invalid_input_rejection"
        invalid = evaluate_invalid_field_inputs(indexed_candidate(model))
        stage = "actual_weight_edit_reload_and_rollback"
        editing = _qualify_edit(model, output_path)

        counts = dict(model.reader.manifest["counts"])
        parameter_recount = sum(tensor["numel"] for tensor in model.reader.manifest["tensors"]
                                if tensor["category"] == "parameter")
        frozen_inputs_match = bool(
            fields["input_sha256"] == protocol["field_input_sha256"]
            and trajectories["input_sha256"] == protocol["trajectory_input_sha256"]
            and fields["total"] == protocol["field_cases"]
            and trajectories["scheduled_steps"] == protocol["trajectory_steps"])
        compiler_source_matches_current = (
            model.metadata.get("compiler_source_sha256") == _sha256(source_dir / "program.py"))
        gates = dict(
            actual_parameter_inventory_consistent=parameter_recount == counts["parameter_scalars"],
            compiler_provenance=compiler_source_matches_current,
            frozen_inputs_match=frozen_inputs_match,
            fields=fields["all_passed"], trajectories=trajectories["all_passed"],
            invalid_inputs=invalid["all_passed"], real_edit_lifecycle=editing["all_passed"])
        artifact_paths = ("field_outputs.npz", "edited_heads.json",
                          "edit_behavior_outputs.npz", "edit_qualification.json")
        report = dict(
            schema="hepta.hcsn.independent-qualification.v1",
            execution_utc=datetime.now(timezone.utc).isoformat(), client_date="2026-12-27",
            checkpoint_label=model.metadata["label"], checkpoint_directory=str(model_path),
            checkpoint_manifest_sha256=_sha256(model_path / "manifest.json"),
            original_model_digest=model.model_digest,
            actual_manifest_counts=counts, actual_parameter_recount=parameter_recount,
            tensor_inventory=[dict(name=tensor["name"], shape=tensor["shape"],
                                   category=tensor["category"], numel=tensor["numel"],
                                   nonzero=tensor["nonzero"])
                              for tensor in model.reader.manifest["tensors"]],
            benchmark_protocol=protocol,
            field_evaluation=fields, trajectory_evaluation=trajectories,
            invalid_input_evaluation=invalid, actual_weight_edit=editing,
            gates=gates, all_passed=all(gates.values()),
            runtime=dict(python=platform.python_version(), numpy=np.__version__,
                         scipy=importlib.metadata.version("scipy"), platform=sys.platform,
                         machine=platform.machine(), evaluation_device="CPU",
                         gradient_steps=0, optimizer_steps=0, training_gpu_used=False),
            load_and_integrity_scan_seconds=load_seconds,
            total_seconds=time.perf_counter() - started,
            source_sha256={name: _sha256(source_dir / name) for name in
                           ("qualify.py", "benchmarks.py", "benchmark_reference.py",
                            "program.py", "model.py", "editor.py", "hcsn_adapter.py")},
            compiler_source_sha256_in_checkpoint=model.metadata.get("compiler_source_sha256"),
            compiler_source_matches_current=compiler_source_matches_current,
            artifacts={name: dict(bytes=(output_path / name).stat().st_size,
                                  sha256=_sha256(output_path / name)) for name in artifact_paths},
            semantic_generalization_measured=False,
            foundation_model_capability_established=False,
            production_cell_owner_integration_tested=False,
            interpretation="typed rule approximation, composed HCSN state behavior, and one actual local edit",
            physical_solver_note="trajectory reference shares the original physical solver; separate solver validation required")
        _write_json(output_path / "qualification.json", report)
        return report
    except Exception as error:
        _write_json(output_path / "qualification_error.json",
                    dict(stage=stage, exception=type(error).__name__, message=str(error),
                         elapsed_seconds=time.perf_counter() - started,
                         partial_results_not_qualified=True))
        raise
    finally:
        if model is not None:
            model.reader.close()


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.model, args.output)
    print(json.dumps(dict(
        report=str(Path(args.output).resolve() / "qualification.json"),
        label=result["checkpoint_label"], all_passed=result["all_passed"],
        parameters=result["actual_parameter_recount"],
        field_max_absolute_error=result["field_evaluation"]["absolute_error"]["maximum"],
        trajectory_max_state_error=result["trajectory_evaluation"]["state_absolute_error"]["maximum"],
        edited_phase_change=result["actual_weight_edit"]["maximum_phase_state_change"],
        total_seconds=result["total_seconds"]), sort_keys=True))
    return 0 if result["all_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
