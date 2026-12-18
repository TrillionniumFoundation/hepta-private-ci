#!/usr/bin/env python3
"""Replay a completed frozen experiment under the guarded implementation.

No optimizer is called. Contexts, including held-out contexts, are generated only
after all six stored runs and the enclosing attempt report complete. Original
RESULTS.json and every source file are read-only. Existing differing replay
receipts are retained rather than overwritten.
"""
import hashlib
import json
from pathlib import Path
import platform

import numpy as np

ROOT = Path(__file__).resolve().parent
TOLERANCE = 2e-12
SOURCE_PATHS = (
    "multistep_20261218/PROTOCOL.json",
    "multistep_20261218/train.py",
    "multistep_20261218/joint_control.py",
    "multistep_20261218/verification.py",
    "learned_control.py",
    "LEARNING_PROTOCOL.json",
)
PERMITTED_GUARD_CHANGES = {
    "multistep_20261218/joint_control.py",
    "multistep_20261218/verification.py",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compare(saved, replayed, path="root"):
    """Compare every stored numeric scalar, retaining structure and exact labels."""
    if isinstance(saved, dict):
        if not isinstance(replayed, dict) or saved.keys() != replayed.keys():
            raise AssertionError(f"Different mapping at {path}")
        parts = [compare(saved[key], replayed[key], f"{path}.{key}") for key in saved]
    elif isinstance(saved, list):
        if not isinstance(replayed, list) or len(saved) != len(replayed):
            raise AssertionError(f"Different sequence at {path}")
        parts = [compare(a, b, f"{path}[{i}]") for i, (a, b) in enumerate(zip(saved, replayed, strict=True))]
    elif isinstance(saved, (int, float)) and not isinstance(saved, bool):
        if not isinstance(replayed, (int, float)) or not np.isfinite(saved) or not np.isfinite(replayed):
            raise AssertionError(f"Non-finite or nonnumeric value at {path}")
        error = abs(float(saved) - float(replayed))
        if error > TOLERANCE:
            raise AssertionError(f"Replay difference {error} > {TOLERANCE} at {path}")
        return error, 1
    else:
        if saved != replayed:
            raise AssertionError(f"Different literal at {path}")
        return 0.0, 0
    return max((part[0] for part in parts), default=0.0), sum(part[1] for part in parts)


def main():
    result_path = ROOT / "RESULTS.json"
    result_bytes = result_path.read_bytes()
    archive = json.loads(result_bytes)
    if not archive.get("attempts") or archive["attempts"][-1].get("status") != "complete":
        raise SystemExit("Last attempt is not complete; no contexts or policy evaluations were created")
    attempt = archive["attempts"][-1]
    records = attempt["training"]
    if len(records) != 6 or any(row.get("status") != "complete" for row in records):
        raise AssertionError("All six parameter records must be complete")
    if attempt.get("heldout_started_after_completed_runs") != 6:
        raise AssertionError("Original held-out evaluation was not recorded after all six runs")

    # Importing the implementation and generating contexts happen after the gate.
    import joint_control as jc

    protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    if digest(protocol_bytes) != attempt["protocol_sha256"]:
        raise AssertionError("Frozen protocol does not match the scientific attempt")
    base_bytes = (ROOT.parent / "LEARNING_PROTOCOL.json").read_bytes()
    if digest(base_bytes) != protocol["base_protocol_sha256"]:
        raise AssertionError("Inherited environment protocol changed")
    p = json.loads(base_bytes)
    p["contexts"].update(protocol["contexts"])
    current_sources = {name: digest((ROOT.parent / name).read_bytes()) for name in SOURCE_PATHS}
    scientific_sources = attempt["source_sha256"]
    if scientific_sources.keys() != current_sources.keys():
        raise AssertionError("Scientific source manifest differs in scope")
    changed = [name for name in SOURCE_PATHS if scientific_sources[name] != current_sources[name]]
    if not set(changed) <= PERMITTED_GUARD_CHANGES:
        raise AssertionError(f"A source outside the declared numerical/budget guards changed: {changed}")
    if Path(jc.base.__file__).resolve() != (ROOT.parent / "learned_control.py").resolve():
        raise AssertionError("Wrong inherited environment module imported")

    expected_runs = {(method, seed) for method in protocol["training"]["methods"]
                     for seed in protocol["training"]["policy_seeds"]}
    actual_runs = {(row["method"], row["seed"]) for row in records}
    if actual_runs != expected_runs or len(actual_runs) != 6:
        raise AssertionError("Training methods/seeds do not match the frozen protocol")
    fitted, parameter_manifest = [], []
    parameter_count = sum(int(np.prod(shape)) for shape in jc.base.shapes(p))
    if parameter_count != 581:
        raise AssertionError("Unexpected policy parameter count")
    for row in records:
        theta = np.asarray(row["final_parameters"], dtype=float)
        if theta.shape != (parameter_count,) or not np.all(np.isfinite(theta)):
            raise AssertionError("Invalid stored policy parameters")
        sha = digest(theta.tobytes())
        if sha != row["final_parameter_sha256"]:
            raise AssertionError("Stored parameter values do not match their scientific hash")
        fitted.append((row["method"], row["seed"], theta, row["final_objective"]))
        parameter_manifest.append({"method": row["method"], "seed": row["seed"],
                                   "count": parameter_count, "sha256": sha})

    cp = protocol["contexts"]
    checks, context_manifest, replayed_evaluation = [], {}, {}
    if set(attempt["evaluation"]) != {"train", "heldout"}:
        raise AssertionError("Unexpected scientific evaluation splits")
    for split in ("train", "heldout"):
        env = jc.attach_preferences(jc.base.environment(p, cp[f"{split}_count"], cp[f"{split}_seed"]),
                                    protocol, p["horizon"])
        context_sha = digest(env["context"].tobytes())
        original_key = "training_context_sha256" if split == "train" else "heldout_context_sha256"
        if context_sha != attempt[original_key]:
            raise AssertionError(f"Context regeneration mismatch for {split}")
        context_manifest[split] = {"count": cp[f"{split}_count"], "seed": cp[f"{split}_seed"],
                                   "sha256": context_sha}
        policies = jc.baselines(env, p)
        oracle = jc.evaluate(policies["exact_recursive_bellman"], env)[0][:, -1, p["initial_state"]]
        for method, seed, theta, final_objective in fitted:
            pi, _ = jc.base.forward(theta, env, p)
            policies[f"{method}_seed{seed}_stochastic"] = pi
            policies[f"{method}_seed{seed}_greedy"] = jc.base.one_hot(pi.argmax(-1))
        if policies.keys() != attempt["evaluation"][split].keys():
            raise AssertionError(f"Policy inventory mismatch for {split}")
        replayed_evaluation[split] = {}
        for label, pi in policies.items():
            actual = jc.measure(pi, env, p, oracle)
            error, scalar_count = compare(attempt["evaluation"][split][label], actual, f"{split}.{label}")
            checks.append({"split": split, "policy": label, "contexts": len(env["context"]),
                           "maximum_absolute_error": error, "compared_numeric_scalars": scalar_count})
            replayed_evaluation[split][label] = actual
        if split == "train":
            for method, seed, _, final_objective in fitted:
                value = replayed_evaluation[split][f"{method}_seed{seed}_stochastic"]["means"]["recursive_utility"]
                compare(final_objective, value, f"training.{method}.{seed}.final_objective")

    test = replayed_evaluation["heldout"]
    learned = np.array([test[f"exact_risk_adjoint_seed{seed}_greedy"]["per_context"]["recursive_utility"]
                        for seed in protocol["training"]["policy_seeds"]])
    difference = learned.mean(0) - np.asarray(test["myopic_same_current_preferences"]["per_context"]["recursive_utility"])
    rng = np.random.default_rng(protocol["evaluation"]["bootstrap_seed"])
    samples = difference[rng.integers(len(difference), size=(protocol["evaluation"]["bootstrap_replicates"], len(difference)))].mean(-1)
    comparison = {"mean_greedy_minus_myopic": float(difference.mean()),
                  "paired_context_bootstrap_95_interval": np.quantile(samples, [.025, .975]).tolist(),
                  "fraction_contexts_mean_greedy_worse": float(np.mean(difference < 0)),
                  "per_seed_mean": learned.mean(-1).tolist(), "per_context_difference": difference.tolist()}
    comparison_error, comparison_scalars = compare(attempt["comparison"], comparison, "comparison")
    if result_path.read_bytes() != result_bytes:
        raise AssertionError("Original results changed during replay; do not publish a mixed snapshot")
    if current_sources != {name: digest((ROOT.parent / name).read_bytes()) for name in SOURCE_PATHS}:
        raise AssertionError("Implementation changed during replay")
    receipt = {"schema": "hepta.ndu.guard-compatibility-replay.v1", "status": "PASS",
               "scientific_attempt_index": len(archive["attempts"]) - 1,
               "scientific_results_sha256": digest(result_bytes),
               "scientific_source_sha256": scientific_sources, "current_source_sha256": current_sources,
               "changed_source_paths": changed, "verifier_sha256": digest(Path(__file__).read_bytes()),
               "runtime": {"python": platform.python_version(), "numpy": np.__version__},
               "training_updates": 0, "tolerance": TOLERANCE,
               "parameters": parameter_manifest, "contexts": context_manifest,
               "policy_context_evaluations": sum(row["contexts"] for row in checks),
               "compared_numeric_scalars": sum(row["compared_numeric_scalars"] for row in checks) + comparison_scalars,
               "maximum_absolute_error": max(comparison_error, max(row["maximum_absolute_error"] for row in checks)),
               "policy_checks": checks, "comparison_maximum_absolute_error": comparison_error,
               "scope": "all stored baselines and six stochastic/greedy policies; train and heldout; no retraining"}
    destination = ROOT / "REPLAY_VERIFICATION.json"
    serialized = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    if destination.exists() and destination.read_text() != serialized:
        raise FileExistsError("Retained replay differs; preserve it before an explicitly new verification")
    destination.write_text(serialized)
    print(json.dumps({key: receipt[key] for key in ("status", "training_updates", "policy_context_evaluations",
                                                   "compared_numeric_scalars", "maximum_absolute_error")}))


if __name__ == "__main__":
    main()
