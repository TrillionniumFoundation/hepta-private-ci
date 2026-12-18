"""Finite interface equivalence: published NumPy actor -> Python ranks -> native HIA gate."""
from pathlib import Path
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode()


def published_bytes(repo, commit, prefix, name):
    return subprocess.check_output(["git", "show", commit + ":" + prefix.rstrip("/") + "/" + name],
                                   cwd=repo, timeout=30)


def verify_published(repo, commit, prefix, directory, files):
    for name, digest in files.items():
        data = (directory / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest, ("input identity mismatch", name)
        assert published_bytes(repo, commit, prefix, name) == data, ("published input mismatch", name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-repo", required=True, type=Path)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--published-prefix", required=True)
    parser.add_argument("--actor-directory", required=True, type=Path)
    parser.add_argument("--reference-directory", required=True, type=Path)
    parser.add_argument("--native-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    freeze = json.loads((ROOT / "FREEZE.json").read_text())
    own_files = {**freeze["files"], "FREEZE.json": sha(ROOT / "FREEZE.json")}
    verify_published(args.published_repo, args.published_commit, args.published_prefix, ROOT, own_files)
    pins = json.loads((ROOT / "INPUTS.json").read_text())
    for key, directory in (("actor", args.actor_directory), ("reference", args.reference_directory),
                           ("native", args.native_directory)):
        spec = pins[key]
        verify_published(args.published_repo, spec["commit"], spec["prefix"], directory, spec["files"])
    native_bytes = bytes.fromhex((args.native_directory / "actor_gate.so.hex").read_text())
    assert hashlib.sha256(native_bytes).hexdigest() == pins["native"]["shared_sha256"]
    native_result = json.loads((args.native_directory / "RESULTS.json").read_text())
    assert native_result["status"] == "passed" and native_result["mismatches"] == []
    assert native_result["shared_sha256"] == pins["native"]["shared_sha256"]
    assert not args.output.exists(), "new output directory required"
    args.output.mkdir()
    shared = args.output / "actor_gate.so"
    shared.write_bytes(native_bytes)
    library = ctypes.CDLL(str(shared.resolve()))
    gate = library.select_action
    gate.argtypes = [ctypes.c_int32, ctypes.c_uint32] + [ctypes.c_int32] * 5
    gate.restype = ctypes.c_uint32
    sys.path.insert(0, str(args.actor_directory.resolve()))
    from actor import ACTIONS, Actor, PARAMETER_SHA256
    sys.path.insert(0, str(args.reference_directory.resolve()))
    import learned_control as base
    import numpy as np
    assert Path(sys.modules["actor"].__file__).resolve() == (args.actor_directory / "actor.py").resolve()
    assert Path(base.__file__).resolve() == (args.reference_directory / "learned_control.py").resolve()
    model_ids = pins["model_ids"]
    assert len(model_ids) == 6 and set(model_ids) == set(PARAMETER_SHA256)
    protocol = json.loads((args.reference_directory / "LEARNING_PROTOCOL.json").read_text())
    contexts = base.environment(protocol, 128, 202612182)["context"]
    assert contexts.shape == (128, 12)
    assert hashlib.sha256(contexts.tobytes()).hexdigest() == pins["context_sha256"]
    started, before = datetime.now(timezone.utc).isoformat(), time.monotonic()
    records, mismatches, count, forced, ranked = [], [], 0, 0, 0
    observation_digest, probability_digest = hashlib.sha256(), hashlib.sha256()
    output = args.output / "observations.jsonl.gz"
    with output.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as stream:
        for model_index, model_id in enumerate(model_ids):
            actor = Actor(model_id, artifact_directory=args.actor_directory)
            actions, model_mismatches, nonunique_probability_vectors = Counter(), 0, 0
            for context_index, context in enumerate(contexts):
                for h in range(5):
                    for state in range(16):
                        request = {"context": context.tolist(), "quality_bits": state,
                                   "remaining_steps": h, "budget": h + 1}
                        answer = actor.infer(request)
                        probabilities = answer["probabilities"]
                        assert len(probabilities) == 5
                        assert all(isinstance(p, float) and math.isfinite(p) and 0 <= p <= 1
                                   for p in probabilities)
                        assert abs(sum(probabilities) - 1) <= 2e-12
                        ranks = [sum(q < p for q in probabilities) for p in probabilities]
                        assert all(type(rank) is int and 0 <= rank <= 4 for rank in ranks)
                        expected = answer["greedy_action_index"]
                        assert type(expected) is int and 0 <= expected <= 4
                        assert answer["greedy_action"] == ACTIONS[expected]
                        assert answer["forced_emit"] == (h == 0)
                        actual = int(gate(h + 1, h, *ranks))
                        row = [model_index, context_index, h, state, *ranks, expected, actual]
                        data = encoded(row)
                        stream.write(data)
                        observation_digest.update(data)
                        probability_digest.update(struct.pack("<5d", *probabilities))
                        if actual != expected:
                            mismatches.append(row)
                            model_mismatches += 1
                        actions[str(expected)] += 1
                        nonunique_probability_vectors += len(set(probabilities)) < 5
                        count += 1
                        forced += h == 0
                        ranked += h > 0
            records.append({"model_id": model_id, "native_calls": 10240,
                            "mismatches": model_mismatches, "action_histogram": dict(actions),
                            "nonunique_probability_vectors": nonunique_probability_vectors})
            print(json.dumps({"model_id": model_id, "completed": count,
                              "mismatches": len(mismatches)}), flush=True)
    assert count == 61440 and forced == 12288 and ranked == 49152
    result = {
        "schema": "hepta.actor-to-native-rank-gate.finite-v1", "status": "passed" if not mismatches else "failed",
        "started_utc": started, "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds_for_reproduction_only": time.monotonic() - before,
        "source_commit": args.published_commit, "source_prefix": args.published_prefix,
        "freeze_sha256": sha(ROOT / "FREEZE.json"), "inputs_sha256": sha(ROOT / "INPUTS.json"),
        "actor_commit": pins["actor"]["commit"], "native_evidence_commit": pins["native"]["commit"],
        "shared_sha256": pins["native"]["shared_sha256"], "context_sha256": pins["context_sha256"],
        "native_calls": count, "forced_emit_calls": forced, "positive_step_calls": ranked,
        "mismatches": mismatches, "models": records, "model_order": model_ids,
        "columns": ["model_index", "context_index", "remaining_steps", "quality_bits",
                    "rank_emit", "rank_text", "rank_audio", "rank_image", "rank_video",
                    "actor_greedy", "native_action"],
        "observations_gzip_sha256": sha(output),
        "observations_uncompressed_sha256": observation_digest.hexdigest(),
        "probabilities_ordered_float64_le_sha256": probability_digest.hexdigest(),
        "probability_stream_bytes": count * 5 * 8, "numpy_version": np.__version__,
        "claims": {"python_computes_actor_and_exact_order_ranks": True,
                   "finite_native_actor_action_agreement": not mismatches,
                   "native_hia_mlp_or_ndu_solver": False, "approximate_numeric_quantization_used": False,
                   "new_training_or_dp_evaluation": False, "new_policy_quality_evidence": False,
                   "performance_improvement_established": False, "real_generator_connected": False},
    }
    with (args.output / "RESULTS.json").open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "native_calls": count,
                      "mismatches": len(mismatches)}), flush=True)
    assert not mismatches


if __name__ == "__main__":
    main()
