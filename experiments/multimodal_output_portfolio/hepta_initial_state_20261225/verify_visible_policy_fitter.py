"""Synthetic interoperability gate; no benchmark training/validation data."""

import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import fit_visible_policy as fitter
import infer_qvi_policy as inference
import joint_model as model


def exported(parameters, images, labels, mean):
    observed = np.where(model.VISIBLE, images, 0.)
    cache = model.forward(parameters, observed-mean, "conditioned")
    return {"outputs": cache["outputs"], "encoded": cache["encoded"],
            "readout": cache["features"],
            "state": np.stack([cache["trace"].state(d).flat() for d in model.DEPTHS], axis=1),
            "visible_features": model.observable_features(cache),
            "labels": labels, "targets": images, "observed": observed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)
    start = time.perf_counter()
    rng = np.random.default_rng(202612257)
    raw = args.teacher.read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid teacher")
    body = np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy()
    parameters = model.initialize("conditioned", 17, body)
    images = rng.uniform(0, 1, (24, 64))
    labels = rng.integers(0, 10, 24)
    mean = np.where(model.VISIBLE, images, 0.).mean(axis=0)
    train = exported(parameters, images, labels, mean)
    evaluation = exported(parameters, rng.uniform(0, 1, (13, 64)), rng.integers(0, 10, 13), mean)
    train_states, states = fitter.states_from_export(train), fitter.states_from_export(evaluation)
    model_path = args.output/"synthetic_model.npz"
    np.savez_compressed(model_path, **parameters, observed_fit_mean=mean)
    model_sha = fitter.sha(model_path)
    fit_moments = fitter.physical_law(train, fitter.DYNAMIC_WORK)["exp_moment"]
    actual_law = fitter.physical_law(evaluation, fitter.DYNAMIC_WORK)
    results = []
    for ridge, label in zip(fitter.RIDGES, ("0p1", "1", "10")):
        critics, diagnostics = fitter.fit_backward(train_states, fit_moments, ridge, model_sha)
        exits = fitter.route(critics, states)
        path = args.output/f"policy_ridge_{label}.npz"
        policy_sha = fitter.save_policy(path, critics, ridge, model_sha)
        loaded, loaded_sha = inference.load_policy(path, model_path)
        if loaded_sha != policy_sha:
            raise AssertionError("checkpoint hash changed on loading")
        if not np.array_equal(exits, fitter.route(dict(zip(model.DEPTHS, loaded)), states)):
            raise AssertionError("serialized policy changed decisions")
        lazy = inference.infer_dynamic(parameters, mean, evaluation["observed"], loaded)
        rows = np.arange(len(exits))
        expected_outputs = evaluation["outputs"][rows, exits]
        error = float(np.max(np.abs(lazy["outputs"]-expected_outputs)))
        if error > 2e-13:
            raise AssertionError("fitted policy lazy/full output mismatch")
        if (not np.array_equal(lazy["exit_depth"], np.asarray(model.DEPTHS)[exits])
                or not np.array_equal(lazy["charged_work"], fitter.DYNAMIC_WORK[exits])
                or lazy["qvi_tick_examples"] != int(np.sum(np.asarray(model.DEPTHS)[exits]))):
            raise AssertionError("fitted policy lazy/full budget mismatch")
        law = fitter.candidate_law(actual_law, exits, fitter.DYNAMIC_WORK)
        metrics = fitter.metrics(law, evaluation["labels"])
        original_labels = evaluation["labels"].copy()
        evaluation["labels"][:] = 0  # Inference and routing remain target-free.
        if not np.array_equal(exits, fitter.route(critics, states)):
            raise AssertionError("labels entered the routing API")
        evaluation["labels"][:] = original_labels
        results.append({"ridge": ridge, "policy_sha256": policy_sha,
                        "maximum_lazy_output_error": error, "metrics": metrics,
                        "stage_shapes": {str(d): list(c.coefficients.shape) for d, c in critics.items()},
                        "targets_from_frozen_child": all(x["target_policy_id"] for x in diagnostics)})
    source_names = ("fit_visible_policy.py", "verify_visible_policy_fitter.py", "infer_qvi_policy.py",
                    "visible_state.py", "visible_moment_critic.py", "moment_profile.py", "joint_model.py")
    result = {"schema": "hepta.visible-policy.synthetic-interoperability.v1",
              "no_benchmark_rows_read": True, "no_model_updates": True,
              "cases": results, "wall_seconds": time.perf_counter()-start,
              "source_sha256": {name: fitter.sha(Path(__file__).with_name(name)) for name in source_names},
              "teacher_sha256": hashlib.sha256(raw).hexdigest()}
    (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"cases": len(results), "maximum_lazy_output_error": max(
        r["maximum_lazy_output_error"] for r in results), "wall_seconds": result["wall_seconds"],
        "no_benchmark_rows_read": True}, allow_nan=False))


if __name__ == "__main__":
    main()
