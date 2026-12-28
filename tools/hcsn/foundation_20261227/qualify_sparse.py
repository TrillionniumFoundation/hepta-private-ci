"""Independent numeric validation of the three declared sparse design rules.

This is a rule-execution and preservation workload, not a semantic benchmark.
The oracle below does not import the compiler's support or activation function.
"""

from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time

import numpy as np

from .benchmark_reference import indexed_candidate
from .benchmarks import evaluate_invalid_field_inputs
from .compact import CompactProgrammableStem
from .program import FAMILIES
from .sparse import DeclaredRule, SparseResidualStem, example_rules, write_sparse_program


def declared_rule_reference(role, coordinates):
    """Independent closed expressions of R1--R3, with dyadic declared constants."""
    signal, target, uncertainty, budget = map(float, coordinates)
    result = np.zeros(14, dtype=np.float64)
    clip = lambda value: min(1.0, max(0.0, value))
    if role == "ACT":
        caution = clip((uncertainty - 5 / 8) * 8 / 3) * clip(1 - budget * 8 / 3)
        opposition = clip((-1 / 4 - signal) * 4 / 3) * clip((target - 1 / 4) * 4 / 3)
        result[0] = -caution / 8 - opposition / 16
        result[11] = -caution / 4 - opposition / 8
        result[13] = caution / 2 + opposition / 4
    elif role == "VERIFY":
        verification = clip((uncertainty - 3 / 4) * 4) * clip(1 - budget * 2)
        result[9] = verification / 8
        result[12] = verification / 8
        result[13] = verification / 4
    return result


def heldout_inputs():
    rng = np.random.default_rng(941231)
    random = rng.uniform([-1, -1, 0, 0], [1, 1, 1, 1], size=(256, 4))
    corners = np.array(list(itertools.product((-1, 1), (-1, 1), (0, 1), (0, 1))), dtype=float)
    interfaces = np.array([
        [0, 0, .625, 0], [0, 0, np.nextafter(.625, 0), 0],
        [0, 0, np.nextafter(.625, 1), 0], [0, 0, 1, .375],
        [0, 0, 1, np.nextafter(.375, 0)], [0, 0, 1, np.nextafter(.375, 1)],
        [-.25, .8, .2, .8], [np.nextafter(-.25, -1), .8, .2, .8],
        [np.nextafter(-.25, 0), .8, .2, .8], [-.75, .8, .9, .1]], dtype=float)
    return np.concatenate((random, corners, interfaces))


def _rollout(model, inputs):
    state, history = None, []
    for values in inputs:
        result = model.step("ACT", values, state)
        state = result["state"]
        history.append([state[name] for name in ("x", "v", "b")])
    return np.asarray(history), state


def qualify(base_directory, output_directory):
    output = Path(output_directory).resolve()
    base_path = Path(base_directory).resolve()
    if output == base_path or base_path in output.parents:
        raise ValueError("qualification output must be outside the immutable base")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    base = CompactProgrammableStem(base_path)
    model = cold = None
    try:
        program = output / "sparse_program"
        manifest = write_sparse_program(program, base, example_rules())
        model = SparseResidualStem(base_path)
        before_digest = model.model_digest
        snapshot = model.snapshot(model.initial_state())
        activation = model.activate_program(program)
        active_digest = model.model_digest
        try:
            model.restore(snapshot)
        except ValueError:
            stale_snapshot_rejected = True
        else:
            stale_snapshot_rejected = False
        inputs = heldout_inputs()
        roles, coordinates, base_outputs, actual, expected_delta = [], [], [], [], []
        outside_count, outside_preserved = 0, True
        maximum_error = 0.0
        for role in FAMILIES:
            for values in inputs:
                original = base.field(role, values)
                got = model.field(role, values)
                delta = declared_rule_reference(role, values)
                error = np.max(np.abs(got - (original + delta)))
                maximum_error = max(maximum_error, float(error))
                if not np.any(delta):
                    outside_count += 1
                    outside_preserved &= bool(np.array_equal(got, original))
                roles.append(role)
                coordinates.append(values.copy())
                base_outputs.append(original)
                actual.append(got)
                expected_delta.append(delta)
        actual = np.asarray(actual)
        base_outputs = np.asarray(base_outputs)
        invalid = evaluate_invalid_field_inputs(indexed_candidate(model))
        overlap_point = np.array([-.75, .8, .9, .1])
        overlapping = model.rule_activations("ACT", overlap_point)
        overlap_delta = model.field("ACT", overlap_point) - base.field("ACT", overlap_point)
        overlap_expected = declared_rule_reference("ACT", overlap_point)
        overlap_passed = len(overlapping) == 2 and np.allclose(overlap_delta, overlap_expected, rtol=0, atol=1e-14)
        contradiction = np.zeros(14)
        contradiction[13] = -.25
        conflicting_rule = DeclaredRule(
            "contradiction", "ACT", (2, 3), ((.625, 1, 1), (0, 0, .375)),
            tuple(contradiction), "programmer:independent-conflict-probe",
            "Conflict probe: request an opposing abstention residual in the same region.")
        rejected_path = output / "rejected_conflict"
        try:
            write_sparse_program(rejected_path, base, [*example_rules(), conflicting_rule])
        except ValueError:
            conflict_rejected = not rejected_path.exists()
        else:
            conflict_rejected = False
        cold = SparseResidualStem(base_path, program)
        cold_exact = cold.model_digest == active_digest
        for role, values, expected in zip(roles, coordinates, actual):
            cold_exact &= bool(np.array_equal(cold.field(role, values), expected))
        ticks = np.arange(64)
        history_inputs = np.column_stack((-.65 + .1 * np.sin(.17 * ticks),
                                         .7 + .1 * np.cos(.13 * ticks),
                                         .85 + .1 * np.sin(.23 * ticks) ** 2,
                                         .1 + .075 * np.cos(.11 * ticks) ** 2))
        baseline_states, _ = _rollout(base, history_inputs)
        residual_states, residual_last = _rollout(model, history_inputs)
        maximum_state_change = float(np.max(np.abs(residual_states - baseline_states)))
        edited_snapshot = model.snapshot(residual_last)
        cold_snapshot_exact = (cold.restore(edited_snapshot).as_tuple()
                               == tuple(residual_last[name] for name in ("x", "v", "b")))
        rollback = model.deactivate_program()
        rollback_exact = model.model_digest == before_digest
        for role, values, original in zip(roles, coordinates, base_outputs):
            rollback_exact &= bool(np.array_equal(model.field(role, values), original))
        rollback_exact &= model.restore(snapshot).as_tuple() == base.initial_state().as_tuple()
        np.savez_compressed(output / "sparse_outputs.npz", roles=roles, coordinates=coordinates,
                            base_outputs=base_outputs, sparse_outputs=actual,
                            expected_residual=expected_delta, trajectory_inputs=history_inputs,
                            baseline_states=baseline_states, sparse_states=residual_states)
        source = Path(__file__).resolve().parent
        report = dict(
            schema="hepta.hcsn.sparse-rule-qualification.v1", client_date="2026-12-27",
            execution_utc=datetime.now(timezone.utc).isoformat(),
            input_seed=941231, input_sha256=hashlib.sha256(inputs.astype("<f8").tobytes()).hexdigest(),
            sample_count=len(actual), per_role_inputs=len(inputs), expected_rules=3,
            absolute_tolerance=1e-14, maximum_absolute_error=maximum_error,
            outside_support_or_unrelated_role_cases=outside_count,
            exact_base_preservation=bool(outside_preserved),
            overlap=dict(point=overlap_point.tolist(), rules=[rule.identifier for rule, _ in overlapping],
                         activations=[weight for _, weight in overlapping],
                         actual_residual=overlap_delta.tolist(), expected_residual=overlap_expected.tolist(),
                         passed=bool(overlap_passed)),
            opposite_overlap_conflict_rejected=conflict_rejected,
            cold_reload_exact=bool(cold_exact), cold_snapshot_exact=bool(cold_snapshot_exact),
            stale_base_snapshot_rejected=stale_snapshot_rejected,
            trajectory_steps=64, maximum_actual_state_change=maximum_state_change,
            exact_rollback=bool(rollback_exact), invalid_inputs=invalid,
            base_parameters=base.reader.manifest["counts"]["parameter_scalars"],
            residual_counts=manifest["counts"],
            combined_parameters=base.reader.manifest["counts"]["parameter_scalars"] + manifest["counts"]["parameter_scalars"],
            activation=activation, rollback=rollback,
            source_sha256={name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                           for name in ("sparse.py", "qualify_sparse.py", "compact.py", "model.py", "hcsn_adapter.py")},
            versions=dict(python=platform.python_version(), numpy=np.__version__),
            elapsed_seconds=time.perf_counter() - start,
            gradient_steps=0, optimizer_steps=0, fitted_examples=0,
            semantic_generalization_measured=False,
            interpretation="explicit programmer-rule execution, locality, overlap, persistence and phase-effect validation")
        report["all_passed"] = bool(
            maximum_error <= 1e-14 and outside_preserved and overlap_passed and conflict_rejected
            and cold_exact and cold_snapshot_exact and stale_snapshot_rejected
            and maximum_state_change > 1e-6 and rollback_exact and invalid["all_passed"])
        with (output / "qualification.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        return report
    finally:
        if cold is not None:
            cold.close()
        if model is not None:
            model.close()
        base.reader.close()


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = qualify(args.base, args.output)
    print(json.dumps({key: report[key] for key in (
        "all_passed", "sample_count", "combined_parameters", "maximum_absolute_error",
        "maximum_actual_state_change", "elapsed_seconds")}, sort_keys=True))
    raise SystemExit(0 if report["all_passed"] else 2)


if __name__ == "__main__":
    main()
