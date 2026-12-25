"""Fresh-process continuation from saved step 30; no pickle deserialization."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import torch

from selected_state import compare_checkpoints, restore_checkpoint, save_checkpoint
from selected_train import initialization, load_inputs, update


def run(source, training, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data, generator_arrays, actor_arrays = load_inputs(source)
    recorded = json.loads((training / "RESULT.json").read_text())
    if not recorded["completed"]:
        raise ValueError("Cannot compare against an incomplete original run")
    original_rows = [json.loads(line) for line in (training / "updates.jsonl").read_text().splitlines()]
    output.mkdir(exist_ok=False)
    result = dict(schema="hepta.ndu.selected-cold-restore.v1", completed=False,
                  fresh_interpreter=True, replay_is_not_an_independent_fit=True,
                  replayed_model_updates=0, checks=[], input_hashes={})
    started = time.perf_counter_ns()
    with (output / "updates.jsonl").open("x") as journal:
        for seed in recorded["seeds"]:
            model, critic, optimizer, sampling = initialization(generator_arrays, actor_arrays, seed)
            checkpoint = training / f"{seed}_selected_step30.npz"
            result["input_hashes"][checkpoint.name] = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            metadata, batches = restore_checkpoint(checkpoint, model, critic, optimizer, sampling)
            if metadata["step"] != 30 or metadata["seed"] != seed or batches.shape != (60, 32):
                raise ValueError("Unexpected saved schedule")
            if int(batches.max()) >= len(data["x"]):
                raise ValueError("Saved batch schedule outside retained data")
            matching = [row for row in original_rows if row["seed"] == seed and row["arm"] == "selected" and row["step"] > 30]
            same_paths, same_rng = True, True
            for step, (indices, expected) in enumerate(zip(batches[30:], matching), 31):
                row = update(model, critic, optimizer, sampling, data, indices, "selected")
                row.update(seed=seed, arm="selected_replay", step=step)
                same_paths &= row["leaf_sha256"] == expected["leaf_sha256"]
                same_rng &= row["rng_sha256"] == expected["rng_sha256"]
                journal.write(json.dumps(row, sort_keys=True) + "\n")
                journal.flush()
                result["replayed_model_updates"] += 1
            restored = output / f"{seed}_selected_step60.npz"
            save_checkpoint(restored, model, critic, optimizer, sampling, batches, 60, seed)
            check = compare_checkpoints(training / restored.name, restored, tolerance=0.0)
            check.update(seed=seed, all_replayed_paths_equal=same_paths, all_replayed_rng_equal=same_rng)
            result["checks"].append(check)
            if not check["passed"] or not same_paths or not same_rng or len(matching) != 30:
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
                raise AssertionError("Cold checkpoint continuation differed")
    for name, expected in result["input_hashes"].items():
        if hashlib.sha256((training / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Original checkpoint mutated")
    result.update(completed=True, elapsed_ns=time.perf_counter_ns() - started)
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--training", type=Path, default=Path("../training"))
    parser.add_argument("--output", type=Path, default=Path("../cold_restore"))
    arguments = parser.parse_args()
    run(Path(__file__).parent, arguments.training, arguments.output)
