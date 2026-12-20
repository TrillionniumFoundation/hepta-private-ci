"""Fixed derivative fixture. Execution requires a published external source pin."""

import argparse
import hashlib
import importlib.util
import itertools
import json
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

SOURCE_NAMES = {
    "reference_jacobian.py",
    "verify_jacobian.py",
    "protocol.json",
    "MATH_CONTRACT_ZH.md",
    "README.md",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_step(reference, np, protocol, counters):
    spec, fd = protocol["single_step"], protocol["finite_difference"]
    rows, failures = [], 0
    for index, (state, parameter, delta) in enumerate(
        itertools.product(spec["states"], spec["parameters"], spec["deltas"])
    ):
        state, parameter = np.asarray(state), np.asarray(parameter)
        value, state_jac, parameter_jac = reference.linearize(
            state, parameter, delta, counters
        )
        exact = np.column_stack((state_jac, parameter_jac))
        squared_gain = 1 / (
            (1 + delta * parameter[0]) ** 2 + (delta * parameter[1]) ** 2
        )
        tolerance = fd["exact_structure_absolute_tolerance"]
        assert (
            np.max(np.abs(state_jac.T @ state_jac - squared_gain * np.eye(2)))
            <= tolerance
        )
        assert abs(float(parameter_jac[:, 0] @ parameter_jac[:, 1])) <= tolerance
        assert np.max(np.abs(parameter_jac[:, 2:] - delta * state_jac)) <= tolerance
        assert np.linalg.norm(value) <= 8 + tolerance
        if delta == 0:
            assert np.array_equal(value, state) and np.array_equal(state_jac, np.eye(2))
            assert np.array_equal(parameter_jac, np.zeros((2, 4)))
        vector = np.r_[state, parameter]
        for relative in fd["relative_steps"]:
            numerical = np.empty((2, 6))
            for coordinate in range(6):
                step = relative * max(1.0, abs(float(vector[coordinate])))
                plus, minus = vector.copy(), vector.copy()
                plus[coordinate] += step
                minus[coordinate] -= step
                numerical[:, coordinate] = (
                    reference.be_step(plus[:2], plus[2:], delta, counters)
                    - reference.be_step(minus[:2], minus[2:], delta, counters)
                ) / (2 * step)
            assert np.isfinite(numerical).all()
            absolute = np.abs(exact - numerical)
            allowed = fd["primary_absolute_tolerance"] + fd[
                "primary_relative_tolerance"
            ] * np.abs(exact)
            primary = relative == fd["primary_relative_step"]
            accepted = bool(np.all(absolute <= allowed))
            failures += int(primary and not accepted)
            rows.append(
                {
                    "point": index,
                    "state": state.tolist(),
                    "parameters": parameter.tolist(),
                    "delta": delta,
                    "relative_step": relative,
                    "primary": primary,
                    "analytic": exact.tolist(),
                    "finite_difference": numerical.tolist(),
                    "maximum_absolute_error": float(np.max(absolute)),
                    "maximum_tolerance_ratio": float(np.max(absolute / allowed)),
                    "accepted_at_this_step": accepted,
                }
            )
    assert index + 1 == spec["cartesian_product_points"]
    return rows, failures


def trajectory(reference, np, protocol, counters, profile):
    spec, fd = protocol["trajectory"], protocol["finite_difference"]
    deltas = np.asarray(spec["ticks"], dtype=float) / spec["tick_denominator"]
    count = len(deltas)
    centers = np.asarray(spec["loss_centers"], dtype=float)
    assert centers.shape == (count + 1, 2)
    if profile == "untied":
        parameters = np.array(
            [
                [
                    0.75 + 0.125 * (i % 3),
                    0.25 if i % 2 == 0 else -0.25,
                    0.125 * ((i % 5) - 2),
                    0.125 * (((3 * i) % 5) - 2),
                ]
                for i in range(count)
            ]
        )
        vector = np.r_[spec["initial_state"], parameters.ravel()]
        assert len(vector) == spec["untied_differentiated_dimensions"]
    elif profile == "shared_mapped":
        vector = np.r_[spec["initial_state"], spec["shared_raw_parameters"]]
        assert len(vector) == spec["shared_differentiated_dimensions_including_h0"]
    else:
        raise ValueError("undeclared fixture profile")

    def objective(v):
        if profile == "untied":
            current, diagonal = v[2:].reshape(count, 4), None
        else:
            shared, diagonal = reference.bounded_parameters(v[2:], counters)
            current = np.repeat(shared[None, :], count, axis=0)
        states = reference.rollout(v[:2], current, deltas, counters)
        difference = states - centers
        loss = float(np.sum(difference * difference)) / (2 * (count + 1))
        counters["objective_evaluations"] = counters.get("objective_evaluations", 0) + 1
        return loss, states, current, diagonal

    loss, states, parameters, diagonal = objective(vector)
    loss_gradients = (states - centers) / (count + 1)
    counters["state_loss_gradient_evaluations"] = (
        counters.get("state_loss_gradient_evaluations", 0) + 1
    )
    initial_gradient, step_gradients = reference.discrete_adjoint(
        states, parameters, deltas, loss_gradients, counters
    )
    exact = np.r_[
        initial_gradient,
        step_gradients.ravel()
        if profile == "untied"
        else diagonal * step_gradients.sum(axis=0),
    ]
    rows, failures = [], 0
    for relative in fd["relative_steps"]:
        numerical = np.empty_like(vector)
        for coordinate in range(len(vector)):
            step = relative * max(1.0, abs(float(vector[coordinate])))
            plus, minus = vector.copy(), vector.copy()
            plus[coordinate] += step
            minus[coordinate] -= step
            numerical[coordinate] = (objective(plus)[0] - objective(minus)[0]) / (
                2 * step
            )
        assert np.isfinite(numerical).all()
        absolute = np.abs(exact - numerical)
        allowed = fd["primary_absolute_tolerance"] + fd[
            "primary_relative_tolerance"
        ] * np.abs(exact)
        primary = relative == fd["primary_relative_step"]
        accepted = bool(np.all(absolute <= allowed))
        failures += int(primary and not accepted)
        rows.append(
            {
                "profile": profile,
                "relative_step": relative,
                "primary": primary,
                "analytic": exact.tolist(),
                "finite_difference": numerical.tolist(),
                "maximum_absolute_error": float(np.max(absolute)),
                "maximum_tolerance_ratio": float(np.max(absolute / allowed)),
                "accepted_at_this_step": accepted,
            }
        )
    return {
        "profile": profile,
        "initial_vector": vector.tolist(),
        "loss": loss,
        "deltas": deltas.tolist(),
        "parameters": parameters.tolist(),
        "states": states.tolist(),
        "state_loss_gradients": loss_gradients.tolist(),
        "initial_adjoint": initial_gradient.tolist(),
        "per_step_parameter_gradients": step_gradients.tolist(),
        "checks": rows,
    }, failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    output = args.output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError(
            "fixture outputs must be outside the published source directory"
        )
    output.mkdir(parents=True, exist_ok=False)
    counters = {}
    start, cpu = time.perf_counter(), time.process_time()
    started = datetime.now(UTC).isoformat()

    def save(name, value):
        with (output / name).open("x") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")

    try:
        if digest(args.manifest) != args.source_pin:
            raise ValueError("external published source-manifest pin differs")
        manifest = json.loads(args.manifest.read_text())
        commit = manifest["publication_commit"]
        if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
            raise ValueError("a published source commit reference is required")
        if set(manifest["files"]) != SOURCE_NAMES:
            raise ValueError("all five declared source files must be indexed")
        for name, row in manifest["files"].items():
            if (
                digest(source / name) != row["sha256"]
                or (source / name).stat().st_size != row["bytes"]
            ):
                raise ValueError("published fixture source bytes differ: " + name)
        protocol = json.loads((source / "protocol.json").read_text())
        snapshot = output / "SOURCE_SNAPSHOT"
        snapshot.mkdir()
        for name in sorted(SOURCE_NAMES):
            shutil.copyfile(source / name, snapshot / name)
        shutil.copyfile(args.manifest, output / "SOURCE_MANIFEST.json")
        save(
            "RUN_INPUT.json",
            {
                "source_pin": args.source_pin,
                "protocol_sha256": digest(source / "protocol.json"),
                "publication_commit": commit,
                "argv": sys.argv,
                "utc_start": started,
                "python": sys.version,
                "execution_scope": "fixed derivative fixture only; no training or HIA kernel calls",
            },
        )
        name = "hepta_temporal_learning_reference_pinned"
        if name in sys.modules:
            raise ValueError("reference must not be preloaded in this process")
        spec = importlib.util.spec_from_file_location(
            name, source / "reference_jacobian.py"
        )
        if spec is None or spec.loader is None:
            raise ValueError("cannot resolve the pinned reference module")
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        import numpy as np

        single, failures = one_step(reference, np, protocol, counters)
        save("ONE_STEP.json", single)
        temporal = []
        for profile in ("untied", "shared_mapped"):
            result, failed = trajectory(reference, np, protocol, counters, profile)
            temporal.append(result)
            failures += failed
        save("TRAJECTORIES.json", temporal)
        if counters != protocol["expected_function_call_counts_if_completed"]:
            raise AssertionError(
                "measured successful reference call counts differ from the fixed plan"
            )
        if failures:
            raise AssertionError(f"{failures} fixed primary derivative checks failed")
        for name, row in manifest["files"].items():
            if digest(source / name) != row["sha256"]:
                raise ValueError("source changed during the fixture")
        primary = [row for row in single if row["primary"]]
        primary += [
            row for value in temporal for row in value["checks"] if row["primary"]
        ]
        outcome = {
            "status": "PASS",
            "source_pin": args.source_pin,
            "protocol_sha256": digest(source / "protocol.json"),
            "publication_commit": commit,
            "measured_function_call_counts": counters,
            "primary_blocks": len(primary),
            "primary_scalar_derivative_entries": 45 * 2 * 6 + 50 + 6,
            "maximum_primary_absolute_error": max(
                row["maximum_absolute_error"] for row in primary
            ),
            "maximum_primary_tolerance_ratio": max(
                row["maximum_tolerance_ratio"] for row in primary
            ),
            "hia_native_kernel_calls": 0,
            "optimizer_updates": 0,
            "formal_training_or_confirmation_samples": 0,
            "all_finite_difference_steps_retained": True,
            "limits": protocol["limits"],
            "numpy": np.__version__,
            "python": sys.version,
            "utc_start": started,
            "utc_end": datetime.now(UTC).isoformat(),
            "wall_seconds": time.perf_counter() - start,
            "process_cpu_seconds": time.process_time() - cpu,
        }
        save("RESULT.json", outcome)
        inventory = {
            str(path.relative_to(output)): {
                "sha256": digest(path),
                "bytes": path.stat().st_size,
            }
            for path in sorted(output.rglob("*"))
            if path.is_file()
        }
        save(
            "ARTIFACT_MANIFEST.json",
            {
                "files": inventory,
                "bytes_excluding_this_manifest": sum(
                    row["bytes"] for row in inventory.values()
                ),
            },
        )
        print(json.dumps(outcome, sort_keys=True))
    except Exception as error:
        save(
            "FAILURE.json",
            {
                "error": repr(error),
                "measured_function_call_counts": counters,
                "hia_native_kernel_calls": 0,
                "optimizer_updates": 0,
                "formal_training_or_confirmation_samples": 0,
                "source_pin": args.source_pin,
                "argv": sys.argv,
                "utc_start": started,
                "utc_end": datetime.now(UTC).isoformat(),
                "wall_seconds": time.perf_counter() - start,
                "process_cpu_seconds": time.process_time() - cpu,
                "automatic_restart": False,
            },
        )
        raise


if __name__ == "__main__":
    main()
