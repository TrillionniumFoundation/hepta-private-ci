"""Fresh-process restoration of frozen ordinary memory and selected forecast."""

import argparse
import json
import os
from pathlib import Path
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from experiments.verification_cell_verify1.model_protocol import canonical, file_sha
from experiments.verification_cell_verify1.software_memory_policy import BoundMemory, select


def cold_probes(saved, request, mode):
    rows = saved["memories"][mode]["training_records"]
    group = min(row["source_group"] for row in rows)
    members = sorted([row for row in rows if row["source_group"] == group], key=lambda row: row["task_id"])
    good = [dict(task_id=row["task_id"], public=row["public"]) for row in members if not row["goal_error"]]
    bad = [dict(task_id=row["task_id"], public=row["public"]) for row in members if row["goal_error"]]
    if not good or len(bad) < 2:
        raise ValueError("original TRAIN positive/negative cold probe roster missing")
    return dict(original_development=request, known_training_good_bad=[good[0], bad[0]],
                known_training_bad_bad=bad[:2])


def run(checkpoint, expected_sha, request, mode):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    if file_sha(checkpoint) != expected_sha:
        raise ValueError("cold checkpoint differs from frozen source")
    saved = json.loads(Path(checkpoint).read_text())
    memory = BoundMemory.restore(saved["memories"][mode])
    pair = json.loads(Path(request).read_text())
    prediction = select(memory, pair, saved["calibration"][mode])
    probe_predictions = {name: select(memory, items, saved["calibration"][mode])
                         for name, items in cold_probes(saved, pair, mode).items()}
    return dict(schema="hepta.ordinary-memory-cold-receipt.v1", pid=os.getpid(),
        checkpoint_sha256=expected_sha, mode=mode, prediction=prediction, probe_predictions=probe_predictions,
        wall_ns=time.perf_counter_ns()-began, cpu_ns=time.process_time_ns()-cpu,
        neural_forward_count=0, authority=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("checkpoint", "expected-sha", "request", "mode"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    print(canonical(run(args.checkpoint, args.expected_sha, args.request, args.mode)))
