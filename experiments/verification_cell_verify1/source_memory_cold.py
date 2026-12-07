"""Independent process restoring original credit and alpha projection witnesses."""

import argparse
import json
import os
from pathlib import Path
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from experiments.verification_cell_verify1.model_protocol import canonical, digest, file_sha
from experiments.verification_cell_verify1.software_memory_cold import cold_probes
from experiments.verification_cell_verify1.software_memory_policy import select
from experiments.verification_cell_verify1.software_mixed_cases import alpha_rename
from experiments.verification_cell_verify1.source_key_memory import REPRESENTATIONS, SourceKeyMemory


def load_checkpoint(path, expected):
    if file_sha(path) != expected:
        raise ValueError("complete frozen source-memory checkpoint SHA required")
    saved = json.loads(Path(path).read_text())
    if (saved.get("schema") != "hepta.alpha-memory-development-checkpoint.v1"
            or set(saved["memories"]) != set(REPRESENTATIONS)
            or saved["authority"] is not False or saved["adoption_status"] != "NO_ADOPTION"
            or saved["calibration_reused_without_refit"] is not True):
        raise ValueError("original ordinary research checkpoint contract required")
    memories = {mode: SourceKeyMemory.restore(value) for mode, value in saved["memories"].items()}
    for memory in memories.values():
        if (len(memory.records) != saved["actual_original_train_programs"]
                or digest(memory.records) != saved["original_training_sha256"]):
            raise ValueError("original source credit differs from the frozen learner")
    return saved, memories


def probes(saved, request, mode):
    result = cold_probes(saved, request, mode)
    renamed = []
    for case in result["known_training_good_bad"]:
        public = dict(case["public"], source=alpha_rename(case["public"]["source"], 0))
        renamed.append(dict(public=public, task_id=digest(public)))
    result["renamed_training_good_bad"] = renamed
    return result


def run(checkpoint, expected_sha, request, mode):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    saved, memories = load_checkpoint(checkpoint, expected_sha)
    pair = json.loads(Path(request).read_text())
    forecasts = {name: select(memories[mode], items, saved["calibration"])
                 for name, items in probes(saved, pair, mode).items()}
    return dict(schema="hepta.alpha-memory-cold-receipt.v1", mode=mode, pid=os.getpid(),
        checkpoint_sha256=expected_sha, restored_snapshot_sha256=digest(memories[mode].snapshot()),
        probe_predictions=forecasts, wall_ns=time.perf_counter_ns()-started,
        cpu_ns=time.process_time_ns()-cpu, model_forwards=0, actual_program_executions=0,
        restored_original_programs=len(memories[mode].records), adoption_status="NO_ADOPTION", authority=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("checkpoint", "expected-sha", "request", "mode"):
        parser.add_argument("--"+name, required=True)
    arguments = parser.parse_args()
    print(canonical(run(arguments.checkpoint, arguments.expected_sha, arguments.request, arguments.mode)))
