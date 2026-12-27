"""Qualify actual session isolation and cold state replay; GPU inference only."""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import shutil
import time

import numpy as np

from compile_weights import canonical, digest
from evaluate import fixture
from rules import scalar_reference
from runtime import DirectStemRuntime


def qualify(model_directory, output_directory, device="cuda"):
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    runtime = DirectStemRuntime(model_directory, device)
    x = fixture()[0]
    scope = {"principal": "qualification", "run": "frozen-session-replay-v1", "cell": "A"}
    a = runtime.session(scope, generation=7)
    t0 = time.monotonic()
    first = a.run(x[:8], expected_revision=0)
    saved = a.save(output / "snapshot")
    resumed = runtime.session(scope, generation=7)
    resumed.restore(output / "snapshot")
    remaining = a.run(x[8:], expected_revision=1)
    replay = resumed.run(x[8:], expected_revision=1)
    cold = runtime.session(scope, generation=7)
    full = cold.run(x, expected_revision=0)
    streamed = np.concatenate((first["raw_hidden"], remaining["raw_hidden"]))
    scope_b = dict(scope, cell="B")
    b = runtime.session(scope_b, generation=7)
    private = b.run(x, expected_revision=0)
    errors = {
        "restore_hidden": float(np.max(np.abs(replay["raw_hidden"] - remaining["raw_hidden"]))),
        "restore_rules": float(np.max(np.abs(replay["rules"] - remaining["rules"]))),
        "chunk_hidden": float(np.max(np.abs(streamed - full["raw_hidden"]))),
        "separate_session_initial_hidden": float(np.max(np.abs(private["raw_hidden"] - full["raw_hidden"]))),
        "scalar_rule_reference": float(np.max(np.abs(full["rules"] - scalar_reference(x))))}
    rejected = {}

    def refuses(name, call):
        try:
            call()
        except (ValueError, FileExistsError):
            rejected[name] = True
        else:
            rejected[name] = False

    refuses("stale_revision", lambda: a.run(x[:1], expected_revision=0))
    refuses("wrong_owner_scope", lambda: runtime.session(scope_b, 7).restore(output / "snapshot"))
    refuses("wrong_generation", lambda: runtime.session(scope, 8).restore(output / "snapshot"))
    refuses("restore_over_live_session", lambda: a.restore(output / "snapshot"))
    refuses("overwrite_snapshot", lambda: a.save(output / "snapshot"))
    invalid = x[:1].copy()
    invalid[0, 0] = np.nan
    refuses("nonfinite_input", lambda: a.run(invalid, expected_revision=2))
    mixed_bool = x[:1].tolist()
    mixed_bool[0][0] = True
    refuses("mixed_boolean_input", lambda: a.run(mixed_bool, expected_revision=2))
    bool_generation = output / "boolean_generation_snapshot"
    shutil.copytree(output / "snapshot", bool_generation)
    bool_manifest = json.loads((bool_generation / "manifest.json").read_text())
    bool_manifest.pop("identity")
    bool_manifest["generation"] = False
    bool_manifest["identity"] = hashlib.sha256(canonical(bool_manifest)).hexdigest()
    (bool_generation / "manifest.json").write_bytes(canonical(bool_manifest))
    refuses("boolean_generation", lambda: runtime.session(scope, 0).restore(bool_generation))
    corrupted = output / "corrupted_snapshot"
    shutil.copytree(output / "snapshot", corrupted)
    p = corrupted / "state.npz"
    raw = bytearray(p.read_bytes())
    raw[len(raw) // 2] ^= 1
    p.write_bytes(raw)
    refuses("state_hash_mismatch", lambda: runtime.session(scope, 7).restore(corrupted))
    checks = {"cold_restore_bit_exact": errors["restore_hidden"] == errors["restore_rules"] == 0,
              "streaming_consistent": errors["chunk_hidden"] <= 2e-4,
              "separate_sessions_independent": errors["separate_session_initial_hidden"] == 0,
              "known_rules": errors["scalar_rule_reference"] <= 1e-4,
              "invalid_calls_do_not_advance": a.revision == 2 and a.steps == 16,
              "all_rejections_observed": all(rejected.values()),
              "no_parameter_gradient": all(not p.requires_grad for p in runtime.model.parameters())}
    report = {"schema": "hepta.hcsn.direct-session-qualification.v1", "passed": all(checks.values()),
              "model_identity": runtime.identity, "parameters": runtime.manifest["total_parameters"],
              "preset": runtime.manifest["preset"], "device": device,
              "runtime_sha256": runtime.runtime_sha256, "harness_sha256": digest(Path(__file__)),
              "feature_sha256": hashlib.sha256(x.tobytes()).hexdigest(),
              "snapshot_identity": saved["identity"], "errors": errors, "checks": checks,
              "rejected_cases": rejected, "elapsed_seconds": time.monotonic() - t0,
              "optimizer_steps": 0, "training_examples": 0,
              "execution_scope": "single-caller isolated research sessions",
              "production_cell_owner_integration": False,
              "source_authenticated_semantic_encoder": False, "effect_authority": "none"}
    (output / "QUALIFICATION.json").write_bytes(canonical(report) + b"\n")
    del a, resumed, cold, b, runtime
    gc.collect()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    result = qualify(args.model, args.output, args.device)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
