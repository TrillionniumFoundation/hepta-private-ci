#!/usr/bin/env python3
"""Frozen equivalence, domain and descriptive CPU checks; never train or run DP."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback

import numpy as np

from actor import ACTIONS, Actor, CENTER, LOWER, PARAMETER_SHA256, RESULTS_SHA256, ROOT, UPPER


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def rejected(call):
    try:
        call()
    except (ValueError, TypeError, OverflowError):
        return 1
    raise AssertionError("An invalid state or artifact was accepted")


def verify():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    index = json.loads((ROOT / "INDEX.json").read_text())
    science, base_root = ROOT.parent, ROOT.parent.parent
    pins = {"../RESULTS.json": RESULTS_SHA256, "../PROTOCOL.json": protocol["joint_protocol_sha256"],
            "../../LEARNING_PROTOCOL.json": protocol["base_protocol_sha256"],
            "../../learned_control.py": protocol["reference_forward_sha256"], **index["actor_source_sha256"]}
    pins.update({m["file"]: m["sha256"] for m in index["models"]})
    pins["INDEX.json"] = digest(ROOT / "INDEX.json")
    require(all(digest(ROOT / name) == sha for name, sha in pins.items()), "Frozen source identity mismatch")
    require(index["results_sha256"] == protocol["results_sha256"] == RESULTS_SHA256, "Result identity mismatch")
    require({m["model_id"] for m in index["models"]} == set(PARAMETER_SHA256) and len(index["models"]) == 6,
            "The index must contain exactly the six registered models")
    attempt = json.loads((science / "RESULTS.json").read_text())["attempts"][-1]
    require(attempt["status"] == "complete" and len(attempt["training"]) == 6, "Training source is incomplete")
    require(attempt["source_sha256"] == index["scientific_source_sha256"], "Scientific source map mismatch")
    sys.path.insert(0, str(base_root))
    import learned_control as base
    p = json.loads((base_root / "LEARNING_PROTOCOL.json").read_text())
    cfg = protocol["verification"]
    env = base.environment(p, cfg["context_count"], cfg["context_seed"])
    require(hashlib.sha256(env["context"].tobytes()).hexdigest() == cfg["context_sha256"], "Context identity mismatch")
    requests, states = [], []
    for context in env["context"]:
        for h in range(1, 5):
            for s in range(16):
                state = {"context": context.tolist(), "quality_bits": s, "remaining_steps": h, "budget": h + 1}
                states.append(state)
                requests.append(json.dumps(state, allow_nan=False))
    rows, actors, positive, forced, normalization = [], [], 0, 0, 0.0
    for record in attempt["training"]:
        model_id = f"{record['method']}_seed{record['seed']}"
        actor, theta = Actor(model_id), np.asarray(record["final_parameters"], dtype="<f8")
        actors.append(actor)
        require(hashlib.sha256(theta.tobytes()).hexdigest() == PARAMETER_SHA256[model_id], "Source parameter mismatch")
        reference = base.forward(theta, env, p)[0].reshape(-1, 5)
        observed, greedy = [], []
        for request in requests:
            result = actor.infer_json(request)
            observed.append(result["probabilities"])
            greedy.append(result["greedy_action_index"])
            require(result["greedy_action"] == ACTIONS[greedy[-1]] and not result["forced_emit"], "Action metadata mismatch")
        observed = np.asarray(observed)
        error = float(np.max(np.abs(observed - reference)))
        mismatches = int(np.count_nonzero(np.asarray(greedy) != reference.argmax(-1)))
        normalization = max(normalization, float(np.max(np.abs(observed.sum(-1) - 1))))
        require(np.all(np.isfinite(observed)) and np.all(observed >= 0), "Invalid output probabilities")
        require(error <= cfg["absolute_probability_tolerance"] and mismatches == 0, "Actor differs from reference forward")
        positive += len(requests)
        for context in env["context"]:
            for s in range(16):
                result = actor.infer({"context": context.tolist(), "quality_bits": s, "remaining_steps": 0, "budget": 1})
                require(result["probabilities"] == [1, 0, 0, 0, 0] and result["greedy_action_index"] == 0
                        and result["forced_emit"], "Zero-step emission mismatch")
                forced += 1
        rows.append({"model_id": model_id, "states": len(requests), "max_probability_abs_error": error,
                     "greedy_mismatches": mismatches, "parameter_sha256": PARAMETER_SHA256[model_id]})
    valid = {"context": CENTER.tolist(), "quality_bits": 0, "remaining_steps": 4, "budget": 5}
    invalid = [("missing_key", {k: v for k, v in valid.items() if k != "budget"}),
               ("extra_key", {**valid, "future_value": 1}), ("not_object", []),
               ("zero_step_bad_context", {**valid, "remaining_steps": 0, "budget": 1, "context": [float("nan")] * 12})]
    for field, upper in (("quality_bits", 15), ("remaining_steps", 4), ("budget", 5)):
        invalid += [(f"{field}_{i}", {**valid, field: value})
                    for i, value in enumerate((-1, upper + 1, True, 1.5, "1", None, float("nan")))]
    invalid += [(f"budget_mismatch_h{h}", {**valid, "remaining_steps": h, "budget": (h + 1) % 5 + 1}) for h in range(5)]
    bad_contexts = ([], [0.7] * 11, [0.7] * 13, [CENTER.tolist()], None, "numbers",
                    ["0.7"] * 12, [True] + CENTER[1:].tolist(), [float("inf")] * 12, [float("nan")] * 12)
    invalid += [(f"context_type_{i}", {**valid, "context": value}) for i, value in enumerate(bad_contexts)]
    endpoints = []
    for j in range(12):
        for edge, direction in ((LOWER[j], -np.inf), (UPPER[j], np.inf)):
            context = CENTER.copy(); context[j] = edge
            endpoints.append({**valid, "context": context.tolist()})
            context[j] = np.nextafter(edge, direction)
            invalid.append((f"outside_coordinate_{j}_{direction}", {**valid, "context": context.tolist()}))
    invalid_count = endpoint_count = artifact_count = 0
    for actor in actors:
        for state in endpoints:
            actor.infer(state); endpoint_count += 1
        for _, state in invalid:
            invalid_count += rejected(lambda state=state: actor.infer(state))
        original = json.loads((ROOT / f"{actor.model_id}.json").read_text())
        for field, value in (("results_sha256", "0" * 64), ("model_id", "unknown"),
                             ("parameters", original["parameters"][:-1]),
                             ("parameters", [float("nan")] + original["parameters"][1:]),
                             ("parameters", [original["parameters"][0] + .01] + original["parameters"][1:])):
            with tempfile.TemporaryDirectory(dir=ROOT, prefix=".artifact_check_") as folder:
                (Path(folder) / f"{actor.model_id}.json").write_text(json.dumps({**original, field: value}))
                artifact_count += rejected(lambda: Actor(actor.model_id, folder))
    unknown_count = sum(rejected(lambda model_id=model_id: Actor(model_id)) for model_id in (None, "", "best", 11))
    timing = []
    for actor in actors:
        for request in requests[:protocol["timing"]["warmup_per_model"]]:
            actor.infer_json(request)
        count = protocol["timing"]["requests_per_model"]
        wall, cpu = time.perf_counter(), time.process_time()
        for request in requests[:count]:
            actor.infer_json(request)
        timing.append({"model_id": actor.model_id, "requests": count,
                       "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall})
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".standalone_check_") as folder:
        for name in ("actor.py", f"{actors[0].model_id}.json"):
            (Path(folder) / name).write_bytes((ROOT / name).read_bytes())
        command = [sys.executable, str(Path(folder) / "actor.py")]
        cli = subprocess.run(command + ["--model", actors[0].model_id], input=requests[0] + "\n", text=True, capture_output=True)
        require(cli.returncode == 0 and json.loads(cli.stdout) == actors[0].infer_json(requests[0]), "Standalone CLI mismatch")
        require(subprocess.run(command, capture_output=True).returncode == 2, "CLI accepted no explicit model")
    require(positive == cfg["positive_step_points"] and forced == cfg["forced_emit_points"], "Wrong verification coverage")
    require(all(digest(ROOT / name) == sha for name, sha in pins.items()), "Source changed during verification")
    return {"status": "passed", "source_sha256": pins, "scientific_source_sha256": attempt["source_sha256"],
            "training_updates": 0, "bellman_evaluations": 0, "reference_forward_calls": 6,
            "positive_step_points": positive, "probability_scalar_comparisons": positive * 5,
            "forced_emit_points": forced, "max_normalization_error": normalization, "models": rows,
            "invalid_input_cases_per_model": [name for name, _ in invalid], "invalid_input_rejections": invalid_count,
            "valid_endpoint_acceptances": endpoint_count, "altered_artifact_rejections": artifact_count,
            "unregistered_model_rejections": unknown_count, "standalone_cli": "passed; no default model",
            "timing": timing, "timing_scope": protocol["timing"], "speedup_claim": False}


def main():
    destination = ROOT / "VERIFICATION.json"
    if destination.exists():
        raise FileExistsError("Preserve the existing receipt before running a new verification")
    receipt = {"runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "system": platform.system(), "machine": platform.machine(),
                          "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                          "omp_threads": os.environ.get("OMP_NUM_THREADS")}}
    try:
        receipt["execution_commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        receipt.update(verify())
    except Exception:
        receipt.update(status="failed", error=traceback.format_exc())
    with destination.open("x") as handle:
        handle.write(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": receipt["status"], "receipt": destination.name,
                      "positive_step_points": receipt.get("positive_step_points")}))
    if receipt["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
