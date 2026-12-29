"""Frozen scientific campaign; numerical learning runs only in the HIA ELF."""
from __future__ import annotations
import argparse
import hashlib
import json
import platform
import statistics
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from native_runner import NativeLearner

MODE_NAMES = {0: "frozen", 1: "vector", 2: "diagonal_trace", 3: "raw_error_broadcast", 4: "common_direction"}
FIXTURE_SHA256 = "2cb6afb2f2fad5f3ad120f57f922a96d409412f8ab597959665c2f6038691534"
ARTIFACT_SHA256 = "c69dc72430e2b78d3b2eb008f02d49b7e52ba60dd8c51d9fa5d4030fa3ec1fdf"
REPETITIONS = 7

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def execute_arm(native: NativeLearner, mode: int, fixtures: dict) -> dict:
    train = [row for task in fixtures["train"] for row in task["rows"]]
    heldout = [row for task in fixtures["heldout"] for row in task["rows"]]
    weights = list(fixtures["protocol"]["initial_b_q16"])
    eta, epochs = fixtures["protocol"]["eta_q16"], fixtures["protocol"]["epochs"]
    history, calls = [], []
    def invoke(kind, call_mode, rate, rows):
        result, cost = native.call(call_mode, rate, weights, rows)
        if list(result[9:11]) != weights or result[13] != len(rows) or any(abs(w) > 65536 for w in result[11:13]):
            raise RuntimeError("native output violates the selected result contract")
        words = [1, len(rows), call_mode, rate, *weights, *(v for row in rows for v in row)]
        request = struct.pack("<" + "q" * len(words), *words)
        calls.append({"kind": kind, "mode": call_mode, "eta": rate, "input_weights": weights[:],
                      "input_sha256": sha(request), "output_sha256": sha(struct.pack("<14q", *result)),
                      "output_words": list(result), **cost})
        return result
    initial = invoke("heldout_initial", 0, 0, heldout)
    for epoch in range(epochs):
        result = invoke("train", mode, eta, train)
        weights = list(result[11:13])
        history.append({"epoch": epoch + 1, "loss_before_q16": result[8],
                        "gradient_q16": list(result[6:8]), "b_after_q16": weights[:]})
    final = invoke("heldout_final", 0, 0, heldout)
    final_train = invoke("train_final_diagnostic", 0, 0, train)
    training = [row for row in calls if row["kind"] == "train"]
    return {"mode": mode, "final_b_q16": weights, "initial_heldout_loss_q16": initial[8],
            "final_heldout_loss_q16": final[8], "final_train_loss_q16": final_train[8],
            "history": history, "calls": calls, "native_call_count": len(calls),
            "training_cpu_ns": sum(row["cpu_ns"] for row in training),
            "training_wall_ns": sum(row["wall_ns"] for row in training),
            "training_rows": len(train) * epochs}

def campaign(artifact: Path, fixture_path: Path) -> dict:
    fixture_bytes = fixture_path.read_bytes()
    if sha(fixture_bytes) != FIXTURE_SHA256:
        raise ValueError("frozen fixture digest mismatch")
    fixtures = json.loads(fixture_bytes)
    if fixtures["protocol"] != {"n_max": 128, "eta_q16": 16384, "epochs": 64, "initial_b_q16": [0, 0]}:
        raise ValueError("frozen scientific protocol mismatch")
    native = NativeLearner(artifact, ARTIFACT_SHA256)
    started = datetime.now(timezone.utc).isoformat()
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    runs, summaries = [], {}
    try:
        for repetition in range(REPETITIONS):
            order = [(repetition + j) % 5 for j in range(5)]
            arms = {MODE_NAMES[mode]: execute_arm(native, mode, fixtures) for mode in order}
            runs.append({"repetition": repetition, "mode_order": order, "arms": arms})
        for mode, name in MODE_NAMES.items():
            samples = [run["arms"][name] for run in runs]
            first = samples[0]
            if any(sample["history"] != first["history"] or sample["final_b_q16"] != first["final_b_q16"] for sample in samples):
                raise RuntimeError("deterministic native repetitions disagree")
            summaries[name] = {key: first[key] for key in ("mode", "final_b_q16", "initial_heldout_loss_q16", "final_heldout_loss_q16", "final_train_loss_q16", "training_rows")}
            for metric in ("training_cpu_ns", "training_wall_ns"):
                values = [sample[metric] for sample in samples]
                summaries[name][metric] = {"median": statistics.median(values), "min": min(values), "max": max(values), "samples": values}
        return {"schema": "hepta.cell.native-temporal-credit.campaign.v1", "started_at_utc": started,
                "finished_at_utc": datetime.now(timezone.utc).isoformat(), "artifact_sha256": native.sha256,
                "fixture_sha256": FIXTURE_SHA256, "repetitions": REPETITIONS,
                "host": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
                "driver_sha256": sha(Path(__file__).read_bytes()),
                "runner_sha256": sha(Path(__file__).with_name("native_runner.py").read_bytes()),
                "native_call_count": sum(arm["native_call_count"] for run in runs for arm in run["arms"].values()),
                "campaign_cpu_ns": time.process_time_ns() - cpu_start,
                "campaign_wall_ns": time.perf_counter_ns() - wall_start,
                "cost_scope": "Timed native ABI calls include ctypes/timer overhead, exclude host packing and independent oracle. Seven repetitions of the same tasks are timing replicates, not independent task or training samples.",
                "learning_owner": "HIA native forward, eligibility, residual, loss, gradient, projection and parameter update; host copies accepted returned weights to the next request",
                "budget": "same data, calls and update opportunities; trace-free arms have different actual work",
                "summaries": summaries, "runs": runs}
    finally:
        native.close()

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("cell_v9_frozen_tasks.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = campaign(args.artifact, args.fixtures)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"native_call_count": result["native_call_count"], "summaries": result["summaries"]}))

if __name__ == "__main__":
    main()
