"""Prospective synthetic checks for the explicit restart and its physical evaluator."""
import argparse
import contextlib
import copy
import io
import json
from pathlib import Path
import time
import numpy as np
from frozen_direct import import_legacy, model, sha, source_identity
import restart_core as core
import restart_io as records
from evaluate_restart import physical


def same_state(left, right):
    return left.step == right.step and all(core.same_words(a[name], b[name])
        for a, b in ((left.parameters, right.parameters), (left.first, right.first), (left.second, right.second))
        for name in core.SHAPES)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def run(output):
    records.ensure_threads()
    source, started = source_identity(), time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(202612299)
    images = rng.uniform(0., 1., (3, 64))
    observed = np.where(model.VISIBLE, images, 0.)
    mean, labels = observed.mean(0), np.array([2, 3, 7], dtype=np.int64)
    centered, targets = observed - mean, images[:, model.MISSING]
    comparisons = []
    for seed in (17, 71):
        p = model.initialize("direct", seed, np.zeros(76))
        _, gradients, _ = model.train_step(p, centered, labels, targets, "direct", 4.)
        for name, value in p.items():
            direction = rng.normal(size=value.shape)
            direction /= np.linalg.norm(direction)
            analytic = float(np.sum(gradients[name] * direction))
            for h in (2e-5, 1e-5):
                values = []
                for sign in (-1., 1.):
                    candidate = dict(p)
                    candidate[name] = value + sign * h * direction
                    y = model.forward(candidate, centered, "direct")["outputs"]
                    values.append(model.joint_loss(y, labels, targets, np.array([4.]), 4.)[0])
                central = (values[1] - values[0]) / (2 * h)
                error = abs(central - analytic) / (1 + abs(central) + abs(analytic))
                comparisons.append({"seed": seed, "group": name, "h": h, "analytic": analytic,
                                    "central": central, "scaled_error": error})
    maximum = max(row["scaled_error"] for row in comparisons)
    if len(comparisons) != 24 or maximum > 2e-6:
        raise AssertionError("Frozen six-array full direct gradient qualification")
    initial = model.initialize("direct", 17, np.zeros(76))
    legacy_parameters = {k: v.copy() for k, v in initial.items()}
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        legacy_history, _ = import_legacy("train_qvi_study").fit(
            legacy_parameters, observed, labels, images, mean, "direct", 4.)
    (output / "legacy_fit_stdout.original.txt").write_text(captured.getvalue())
    full = core.initialize(initial)
    full_history = [core.advance(full, centered, labels, targets) for _ in range(240)]
    if any(not core.same_words(legacy_parameters[k], full.parameters[k]) for k in core.SHAPES):
        raise AssertionError("Restart Adam differs from the original 240-step optimizer")
    for old in legacy_history:
        new = full_history[old["update"] - 1]
        common = {k: v for k, v in old.items() if k != "elapsed_seconds"}
        if canonical(common) != canonical({k: new[k] for k in common}):
            raise AssertionError("Original retained objective or gradient history changed")
    part = core.initialize(initial)
    part_history = [core.advance(part, centered, labels, targets) for _ in range(120)]
    synthetic_id = {"profile": "synthetic-direct-restart-qualification.v1", "fixture_seed": 202612299,
                    "source": source, "genuine_original_checkpoint_loaded": False}
    checkpoint = output / "synthetic_step120.npz"
    digest = records.save(checkpoint, part, mean, synthetic_id, part_history, 0., {"synthetic_only": True})
    restored, loaded_mean, metadata = records.load(checkpoint, digest, synthetic_id, numerical_resume=True)
    if not same_state(part, restored) or not core.same_words(mean, loaded_mean):
        raise AssertionError("All parameters, moments, step and mean must round trip exactly")
    resumed_history = list(metadata["history"])
    resumed_history.extend(core.advance(restored, centered, labels, targets) for _ in range(120))
    if not same_state(full, restored) or canonical(full_history) != canonical(resumed_history):
        raise AssertionError("240 steps and 120 + exact save/restore + 120 differ")
    positive_zero, negative_zero = core.initialize(initial), core.initialize(initial)
    negative_zero.first["encoder_b"][0] = -0.
    if same_state(positive_zero, negative_zero) or canonical({"x": 0.}) == canonical({"x": -0.}):
        raise AssertionError("The exact-array and history comparisons must distinguish signed zero")
    reset = core.initialize(part.parameters)
    for _ in range(120):
        core.advance(reset, centered, labels, targets)
    reset_error = max(float(np.max(abs(reset.parameters[k] - full.parameters[k]))) for k in core.SHAPES)
    if reset_error <= 1e-10:
        raise AssertionError("Dropping Adam state must be exposed by the fixed negative control")
    clipped = core.initialize({k: np.zeros(shape) for k, shape in core.SHAPES.items()})
    clipped.parameters["hidden_w"][0, 0] = 1.
    clipped.parameters["head_w"][0, 2] = 1.
    clipped.parameters["head_b"][:10] = 16.
    clipping = core.advance(clipped, np.full((1, 64), 1000., dtype=np.float64),
                            np.array([2], dtype=np.int64), np.zeros((1, 32)))
    if not clipping["gradient_norm"] > 5. or not clipping["projected_coordinates"] >= 1:
        raise AssertionError("The fixed fixture must exercise global clipping and parameter projection")
    refusals = []

    def reject(name, function):
        try:
            function()
        except ValueError:
            refusals.append(name)
        else:
            raise AssertionError("Missing refusal: " + name)

    reject("wrong_checkpoint_digest", lambda: records.load(checkpoint, "0" * 64, synthetic_id))
    reject("wrong_profile", lambda: records.load(checkpoint, digest, {**synthetic_id, "fixture_seed": 1}))
    reject("step_241", lambda: core.advance(full, centered, labels, targets))
    malformed = copy.deepcopy(part)
    malformed.second["hidden_b"][0] = -1.
    reject("negative_second_moment", lambda: core.validate(malformed))
    malformed = copy.deepcopy(part)
    malformed.first["encoder_w"] = malformed.first["encoder_w"].astype(np.float32)
    reject("wrong_moment_dtype", lambda: core.validate(malformed))
    malformed = core.initialize(initial)
    malformed.first["encoder_b"][0] = 1.
    reject("nonzero_initial_moment", lambda: core.validate(malformed))
    reject("missing_update_history", lambda: records.save(output / "rejected.npz", part, mean,
                                                          synthetic_id, part_history[:-1], 0., {}))
    with np.load(checkpoint, allow_pickle=False) as a:
        damaged = {k: a[k].copy() for k in a.files if k != "v__hidden_w"}
    damaged_path = output / "synthetic_missing_moment.npz"
    np.savez_compressed(damaged_path, **damaged)
    reject("missing_moment_array", lambda: records.load(damaged_path, sha(damaged_path), synthetic_id))
    batch = {"indices": np.arange(3), "targets": images, "observed": observed, "centered": centered, "labels": labels}
    uniforms = np.random.default_rng(202612291).random(3)
    payload_metrics = []
    for name, p in (("synthetic_initial", initial), ("synthetic_restarted", full.parameters)):
        arrays, metrics, payloads = physical(p, batch, uniforms, output / (name + ".payload.zip"))
        np.savez_compressed(output / (name + ".law.npz"), **arrays)
        (output / (name + ".payloads.json")).write_text(json.dumps(payloads, indent=2) + "\n")
        payload_metrics.append(metrics)
    if source_identity() != source:
        raise AssertionError("Qualification altered frozen source")
    result = {"passed": True, "schema": "hepta.direct-restart.qualification.v1", "source": source,
        "comparisons": comparisons, "maximum_scaled_error": maximum,
        "legacy240_parameters_bitwise_equal": True, "legacy13_history_points_equal": True,
        "full240_vs_120_resume120_all18_arrays_and_history_equal": True,
        "signed_zero_array_and_canonical_history_difference_detected": True,
        "reset_moments_negative_control_max_parameter_difference": reset_error,
        "clipping_and_projection_fixture": clipping, "refusals": refusals,
        "physical_payload_checks": payload_metrics, "synthetic_optimizer_updates_including_controls": 841,
        "real_data_forward_examples": 0, "genuine_original_checkpoints_loaded": 0,
        "confirmation_forward_examples": 0, "wall_seconds": time.perf_counter() - started,
        "environment": records.environment(), "synthetic_fixture_seed": 202612299}
    (output / "qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({k: v for k, v in result.items() if k != "comparisons"}, allow_nan=False))
