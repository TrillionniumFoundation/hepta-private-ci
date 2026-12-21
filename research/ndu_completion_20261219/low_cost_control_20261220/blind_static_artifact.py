"""Bind and execute a precompiled blind schedule without an actor forward."""

import json
from pathlib import Path

from blind_policy_compile import compile_blind_greedy
from frozen_generator import FrozenGenerator, ROUTES
from run_train import SOURCE, read_npz, sha, sources
from single_path import rollout


BOUND_SOURCES = ("blind_policy_compile.py", "blind_static_artifact.py", "frozen_generator.py",
                 "linear_actor.py", "single_path.py", "PROTOCOL.md", "BLIND_COMPILE_PROOF.md")


def source_identity():
    return {name: sha(SOURCE / name) for name in BOUND_SOURCES}


def build_artifact(actor_path, generator_path, training_manifest_path, seed):
    """Perform one offline compilation, including all 864 Linear MACs."""
    actor_path, generator_path = Path(actor_path), Path(generator_path)
    manifest = json.loads(Path(training_manifest_path).read_text())
    if (actor_path.name != f"{seed}_blind.npz" or manifest["source_sha256"] != sources()
            or sha(actor_path) != manifest["files"][actor_path.name]
            or sha(generator_path) != manifest["seeds"][str(seed)]["checkpoint_sha256"]):
        raise ValueError("Training, actor or generator identity mismatch")
    weights = read_npz(actor_path)
    compiled = compile_blind_greedy((weights["weight"], weights["bias"]))
    return dict(schema="hepta.ndu.blind-static-artifact.v2", training_seed=seed,
                actor_family="blind_greedy", actor_archive_sha256=sha(actor_path),
                generator_sha256=sha(generator_path),
                training_manifest_sha256=sha(training_manifest_path),
                source_sha256=source_identity(), compiled=compiled,
                cost_scope="Dense Linear MACs; hashing, IO, feature work and activations excluded",
                compile_macs=compiled["compile_macs"],
                original_per_execution_macs=compiled["original_macs"],
                actual_per_execution_macs=compiled["static_macs"],
                per_execution_saved_macs=compiled["per_execution_saved_macs"],
                deployment_actor_calls=0,
                deployment="single_path.rollout(static_route=compiled.route)",
                generator_inputs_read=False, evaluation_targets_read=False)


def execute_artifact(path, expected_sha256, generator_path, inputs, rng):
    """Load a pinned static artifact and run only its generator/refiner path.

    No weights are rescored and compilation is not repeated. The caller tracks
    the one-time compilation cost separately when amortizing repeated uses.
    """
    path, generator_path = Path(path), Path(generator_path)
    if sha(path) != expected_sha256:
        raise ValueError("Static artifact digest mismatch")
    artifact = json.loads(path.read_text())
    if (artifact["schema"] != "hepta.ndu.blind-static-artifact.v2"
            or artifact["actor_family"] != "blind_greedy"
            or artifact["source_sha256"] != source_identity()
            or artifact["generator_sha256"] != sha(generator_path)):
        raise ValueError("Static artifact source or generator identity mismatch")
    compiled, route = artifact["compiled"], artifact["compiled"]["route"]
    expected_cost = 5792 + 3200 * int("T" in route) + 4928 * int("I" in route)
    saving = 288 * (1 if route == "" else 2)
    if (route not in ROUTES or compiled["compile_macs"] != 864 or artifact["compile_macs"] != 864
            or compiled["static_macs"] != expected_cost or artifact["actual_per_execution_macs"] != expected_cost
            or artifact["original_per_execution_macs"] != expected_cost + saving
            or artifact["per_execution_saved_macs"] != saving or artifact["deployment_actor_calls"] != 0):
        raise ValueError("Static artifact cost model is inconsistent")
    result = rollout(FrozenGenerator(generator_path), inputs, None, "blind", rng, static_route=route)
    if (result["spent"] != expected_cost or result["measured_macs"] != expected_cost
            or any("actor" in call["layer"] for call in result["linear_calls"])):
        raise RuntimeError("Static artifact performed unexpected work")
    result.update(static_artifact_sha256=expected_sha256, compilation_repeated=False,
                  compile_macs_offline=864, original_per_execution_macs=expected_cost + saving,
                  per_execution_saved_macs=saving)
    return result
